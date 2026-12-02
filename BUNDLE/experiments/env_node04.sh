# Source this before building or running Vortex on node04 (Rocky 8, no sudo).
# Build deps come from micromamba env "vx"; prebuilt LLVM/pocl were patchelf'd to a glibc 2.34 sysroot (env "g234").
export VX_ENV=/scratch/sricharan.v/mamba/envs/vx
export TOOLDIR=/scratch/sricharan.v/tools
export VORTEX_HOME=/scratch/sricharan.v/vortex
# python3 must be >= 3.7: with the system 3.6, ci/gen_config.py fails and common.mk silently drops all -DVX_CFG_* CONFIGS.
export PATH=/scratch/sricharan.v/vxbin:$VX_ENV/bin:/usr/bin:/bin
export CPATH=$VX_ENV/include
export LIBRARY_PATH=$VX_ENV/lib
export LD_LIBRARY_PATH=$VX_ENV/lib
export CCACHE_DIR=/scratch/sricharan.v/ccache
unset PYTHONPATH PYTHONHOME
export OCL_ICD_LIB_DIR=$VX_ENV/lib
