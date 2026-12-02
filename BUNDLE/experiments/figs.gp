set terminal svg size 620,380 font "Inter,12" background rgb "white"
set logscale xy 2; set grid ytics lc rgb "#dddddd"; set key top right box opaque
set style line 1 lw 2 pt 7 ps 0.8 lc rgb "#257de0"
set style line 2 lw 2 pt 5 ps 0.8 lc rgb "#f47230"
set style line 3 lw 2 pt 9 ps 0.9 lc rgb "#00b894"
set style line 4 lw 2 pt 13 ps 0.9 lc rgb "#6a4ce2"
set output "fig1_cycles_vs_warps.svg"; set title "Cycles vs resident warps (threads per warp = 4, fixed total work)"
set xlabel "warps per core"; set ylabel "cycles (log scale)"; set format y "%.0s%c"
plot "vecadd_t4.dat" u 1:2 w lp ls 1 t "vecadd", "sgemm_t4.dat" u 1:2 w lp ls 2 t "sgemm", "sgemv_t4.dat" u 1:2 w lp ls 3 t "sgemv", "diverge_t4.dat" u 1:2 w lp ls 4 t "diverge"
set output "fig2_cycles_vs_threads.svg"; set title "Cycles vs threads per warp (warps = 4, fixed total work)"
set xlabel "threads per warp"
plot "vecadd_w4.dat" u 1:2 w lp ls 1 t "vecadd", "sgemm_w4.dat" u 1:2 w lp ls 2 t "sgemm", "sgemv_w4.dat" u 1:2 w lp ls 3 t "sgemv", "diverge_w4.dat" u 1:2 w lp ls 4 t "diverge"
unset logscale y; set format y "%g"
set output "fig3_idle_vs_warps.svg"; set title "Scheduler idle cycles vs resident warps (threads = 4)"
set xlabel "warps per core"; set ylabel "scheduler idle (% of cycles)"; set yrange [0:100]
plot "vecadd_t4.dat" u 1:3 w lp ls 1 t "vecadd", "sgemm_t4.dat" u 1:3 w lp ls 2 t "sgemm", "sgemv_t4.dat" u 1:3 w lp ls 3 t "sgemv", "diverge_t4.dat" u 1:3 w lp ls 4 t "diverge"
set output "fig4_sgemv_threads.svg"; set title "sgemv at 4 warps: load latency and idle vs threads per warp"
set xlabel "threads per warp"; set ylabel "cycles / percent"; set yrange [0:*]
plot "sgemv_w4.dat" u 1:5 w lp ls 3 t "avg load latency (cycles)", "sgemv_w4.dat" u 1:3 w lp ls 4 t "scheduler idle (%)"
