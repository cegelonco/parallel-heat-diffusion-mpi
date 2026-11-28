#!/usr/bin/env bash
# Run on EACH Ubuntu VM. No MPI, internet access or sudo required.
set -euo pipefail
export LC_ALL=C
printf '=== NODE HARDWARE ===\n'
hostname
lscpu | grep -E '^CPU\(s\):|^Model name:|^Thread\(s\) per core:|^Core\(s\) per socket:|^Socket\(s\):' || true
free -h
printf '\n=== GPU visible inside VM (host GPU may differ) ===\n'
if command -v lspci >/dev/null; then
  lspci | grep -Ei 'vga|3d controller|display controller' || true
else
  echo 'lspci unavailable; host GPU not verified.'
fi
printf '\n=== STREAM-like sustained memory bandwidth ===\n'
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cat > "$work/bw.cpp" <<'CPP'
#include <algorithm>
#include <chrono>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <vector>
#include <omp.h>
int main() {
    const size_t n=16ULL*1024*1024;
    std::vector<double> a(n,1), b(n,2), c(n,3);
    omp_set_dynamic(0);
    const int max_threads=std::min(2,omp_get_max_threads());
    for(int threads=1; threads<=max_threads; ++threads) {
        omp_set_num_threads(threads);
        std::vector<double> rates;
        for(int trial=-2; trial<7; ++trial) {
            const double scalar=1.01+0.01*(trial+2);
            auto start=std::chrono::steady_clock::now();
            #pragma omp parallel for schedule(static)
            for(size_t i=0; i<n; ++i) a[i]=b[i]+scalar*c[i];
            const double seconds=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
            if(trial>=0) rates.push_back(24.0*n/seconds/1e9);
            // Observe the output on each iteration, outside the timed region.
            if(!std::isfinite(a[(trial+2)%n])) return 1;
        }
        std::sort(rates.begin(),rates.end());
        const double median=rates[rates.size()/2], best=rates.back();
        const double traffic_gb=16.0*8191*8191/1e9;
        std::cout << std::fixed << std::setprecision(3)
          << "threads="<<threads<<" median_GBps="<<median<<" best_GBps="<<best
          <<" optimistic_N8192_step_ms="<<1000*traffic_gb/best<<'\n';
    }
}
CPP
g++ -O3 -std=c++17 -fopenmp "$work/bw.cpp" -o "$work/bw"
"$work/bw"
printf '\nNominal triad bandwidth = 24 bytes/element / elapsed time (GB/s).\n'
printf 'The N=8192 floor assumes 16 bytes/interior update and ideal cache reuse.\n'
printf 'This measures effective VM memory throughput, not vendor peak or LAN bandwidth.\n'

