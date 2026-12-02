#!/bin/bash
# How Vortex 3fb83fda + SimX was set up on node04 (Rocky 8.10, glibc 2.28, no sudo, no containers),
# 3 Dec 2026. This is a record of the steps that worked; run it top to bottom on a fresh node.
# Nothing under Vortex hw/ sim/ sw/ tests/ or VX_config.toml is modified.
set -euo pipefail
S=/scratch/sricharan.v
MM=/home/sricharan.v/kanscale/bin/micromamba
export MAMBA_ROOT_PREFIX=$S/mamba

# 1. Host build deps (instead of apt). conda-forge names: libhwloc, libboost-devel.
#    cmake must be < 4 (yaml-cpp 0.7 inside ramulator needs old cmake policies).
#    mpfr/gmp/mpc: the prebuilt riscv32 gcc's cc1 needs libmpfr.so.6 (Rocky 8 has .so.4).
$MM create -y -p $S/mamba/envs/vx -c conda-forge gxx_linux-64=12 gcc_linux-64=12 "cmake=3.31" make ccache \
    zlib libpng libhwloc libboost-devel libuuid ncurses ocl-icd opencl-headers bzip2 wget python=3.11 mpfr gmp mpc isl zstd
# glibc 2.34 runtime + patchelf for the prebuilt LLVM/pocl (they need GLIBC_2.34 / GLIBCXX_3.4.29).
CONDA_OVERRIDE_GLIBC=2.34 $MM create -y -p $S/mamba/envs/g234 -c conda-forge sysroot_linux-64=2.34 patchelf
G=$S/mamba/envs/g234/x86_64-conda-linux-gnu/sysroot/lib64
V=$S/mamba/envs/vx

# 2. Vortex at the pinned commit (shallow; a full clone is ~1 GB over a slow link).
mkdir -p $S/vortex && cd $S/vortex && git init -q && git remote add origin https://github.com/vortexgpgpu/vortex.git
git fetch -q --depth 1 origin 3fb83fda5a75ab3dc61a117939f999861b12ceac && git checkout -q FETCH_HEAD

# 3. Submodules needed by SimX, from Software Heritage (non-GitHub), pinned by SHA.
#    Verified byte-identical to GitHub codeload tarballs of the same SHAs.
#    softfloat b51ef8f3 -> swh:1:dir:8d9d47a6d74670d25bbbcc956a04de4c2605253b
#    ramulator e62c84a6 -> swh:1:dir:01dce703c539f6bf5ca1ac73e759067f0dd2717b
#    cocogfx   b1befdb3 -> swh:1:dir:27fd35e030c6b64ead32c6e756b478a3e182800c
swh_get() { # <swh dir id> <dest>
  local u=https://archive.softwareheritage.org/api/1/vault/flat/swh:1:dir:$1/
  curl -s -X POST $u >/dev/null
  until curl -s $u | grep -q '"status":"done"'; do sleep 10; done
  mkdir -p $2 && curl -sfL $u/raw/ | tar -xz -C $2 --strip-components=1
}
cd $S/vortex/third_party
swh_get 8d9d47a6d74670d25bbbcc956a04de4c2605253b softfloat
swh_get 01dce703c539f6bf5ca1ac73e759067f0dd2717b ramulator
swh_get 27fd35e030c6b64ead32c6e756b478a3e182800c cocogfx
#    Ramulator's cmake FetchContent deps, pre-placed so the build is offline.
swh_get da4b4bb886f2521f326dc3aacf8304aede1044c1 ramulator/ext/argparse            # v2.9
mkdir -p ramulator/ext/yaml-cpp ramulator/ext/spdlog                               # not resolvable on SWH by tag: codeload
curl -sfL https://codeload.github.com/jbeder/yaml-cpp/tar.gz/refs/tags/yaml-cpp-0.7.0 | tar -xz -C ramulator/ext/yaml-cpp --strip-components=1
curl -sfL https://codeload.github.com/gabime/spdlog/tar.gz/refs/tags/v1.11.0 | tar -xz -C ramulator/ext/spdlog --strip-components=1

# 4. Prebuilt toolchain v3.0.3 (ubuntu/focal). Only GitHub hosts the 50 MB parts (jsDelivr refuses
#    files over its size limit). Parts fetched in parallel, sizes checked against the GitHub API, bzip2 -t'd.
R=https://raw.githubusercontent.com/vortexgpgpu/vortex-toolchain-prebuilt/v3.0.3
T=$S/tools; mkdir -p $T $S/dl && cd $S/dl
for p in aa ab ac ad ae af ag ah ai aj ak; do echo "$R/riscv32-gnu-toolchain/ubuntu/focal/riscv32-gnu-toolchain.tar.bz2.part$p"; done > urls
for p in aa ab ac; do echo "$R/llvm-vortex/ubuntu/focal/llvm-vortex.tar.bz2.part$p"; done >> urls
echo "$R/pocl/ubuntu/focal/pocl.tar.bz2" >> urls; echo "$R/libcrt32/libcrt32.tar.bz2" >> urls; echo "$R/libc32/libc32.tar.bz2" >> urls
xargs -P 16 -n 1 curl -sfLO --retry 5 < urls
cat riscv32-gnu-toolchain.tar.bz2.part* > riscv32-gnu-toolchain.tar.bz2; cat llvm-vortex.tar.bz2.part* > llvm-vortex.tar.bz2
for f in riscv32-gnu-toolchain llvm-vortex pocl libc32 libcrt32; do bzip2 -t $f.tar.bz2; tar -xjf $f.tar.bz2 -C $T; done
echo "$(ls $T/pocl/lib/libpocl.so.*.* | head -1)" > $T/pocl/etc/OpenCL/vendors/pocl.icd   # as ci/toolchain_install.sh does

# 5. Point every LLVM/pocl ELF at glibc 2.34. DT_RPATH (not RUNPATH) so transitive deps (libdl, libpthread)
#    also come from the 2.34 sysroot. The riscv32 gcc runs on glibc 2.28 as is.
for f in $(find $T/llvm-vortex $T/pocl -type f); do
  file -b "$f" | grep -q '^ELF 64-bit.*x86-64' || continue
  old=$($V/../g234/bin/patchelf --print-rpath "$f" 2>/dev/null || true)
  $S/mamba/envs/g234/bin/patchelf --remove-rpath "$f"
  $S/mamba/envs/g234/bin/patchelf --force-rpath --set-rpath "$G:$V/lib${old:+:$old}" "$f"
  file -b "$f" | grep -q interpreter && $S/mamba/envs/g234/bin/patchelf --set-interpreter $G/ld-linux-x86-64.so.2 "$f"
done

# 6. Compiler wrappers (env "vx" gcc 12): add -pthread (conda's glibc 2.17 sysroot keeps pthread out of
#    libc; SimX's link otherwise fails with "DSO missing"), and give OpenCL host links (-lOpenCL) the
#    glibc 2.34 loader so they can load libpocl. See /scratch/sricharan.v/vxbin/g++.
mkdir -p $S/vxbin && cd $S/vxbin
for p in g++ c++; do cat > $p <<EOF
#!/bin/sh
case " \$* " in
  *" -lOpenCL "*) exec $V/bin/x86_64-conda-linux-gnu-g++ "\$@" -pthread -Wl,--disable-new-dtags -Wl,--dynamic-linker=$G/ld-linux-x86-64.so.2 -Wl,-rpath,$G ;;
esac
exec $V/bin/x86_64-conda-linux-gnu-g++ "\$@" -pthread
EOF
chmod +x $p; done
for p in gcc cc; do printf '#!/bin/sh\nexec %s "$@" -pthread\n' $V/bin/x86_64-conda-linux-gnu-gcc > $p; chmod +x $p; done
for p in cpp ar nm ranlib ld strip objcopy objdump readelf; do ln -sf $V/bin/x86_64-conda-linux-gnu-$p $p; done

# 6b. SimX debug builds (for time-resolved traces, exp X7): conda's glibc 2.17 <assert.h> re-declares __assert on
#     every include and clashes with the __assert macro in vortex sw/common/util.h. A copy of that header with the
#     modern _ASSERT_H_DECLS guard goes in an overlay dir, used (and pre-included) only for -DVX_DBG_DEBUG_LEVEL
#     compiles; see the 'dbg_overlay' line in $S/vxbin/g++. A debug build gives the same cycles as a normal build.
mkdir -p $S/dbg_overlay/include
python3 - $V/x86_64-conda-linux-gnu/sysroot/usr/include/assert.h $S/dbg_overlay/include/assert.h <<'PY'
import sys
s=open(sys.argv[1]).read()
a="__BEGIN_DECLS\n\n/* This prints an \"Assertion failed\" message and aborts.  */"
i=s.index(a); j=s.index("__END_DECLS\n\n/* When possible, define assert")+len("__END_DECLS")
open(sys.argv[2],"w").write(s[:i]+"#ifndef _ASSERT_H_DECLS\n#define _ASSERT_H_DECLS\n"+s[i:j]+"\n#endif"+s[j:])
PY
for p in g++ c++; do sed -i '/^case " \$\* " in$/i case " $* " in *" -DVX_DBG_DEBUG_LEVEL="*) set -- -isystem '"$S"'/dbg_overlay/include -include '"$S"'/dbg_overlay/include/assert.h "$@" ;; esac' $S/vxbin/$p; done

# 7. Build. `make` (all) stops in hw/ ("cannot resolve the AFU memory port count"), RTL only; SimX needs
#    third_party + software + sim/simx. Ramulator is pre-built offline first.
source /home/sricharan.v/warpscope/BUNDLE/experiments/env_node04.sh
(cd $VORTEX_HOME/third_party/ramulator && mkdir -p build && cd build && cmake .. -DFETCHCONTENT_FULLY_DISCONNECTED=ON && make -j32)
mkdir -p $VORTEX_HOME/build && cd $VORTEX_HOME/build && ../configure --xlen=32 --tooldir=$TOOLDIR
make -s -j48 third_party software && make -s -j48 -C sim/simx

# 8. Gates (all passed on 3 Dec 2026):
./ci/blackbox.sh --driver=simx --app=vecadd --warps=4 --threads=4 --perf=1          # PASSED + PERF lines
#  reproducibility: bundle driver, plan "E1 4 4 0 1 vecadd,sgemm,sgemv,diverge" -> cycles 350980, 787621,
#  185813, 11340968 and every other counter identical to experiments/results.csv
./ci/blackbox.sh --driver=simx --app=opencl/psum --warps=4 --threads=4 --perf=1     # PASSED + PERF lines
