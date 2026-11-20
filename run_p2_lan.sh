
#!/usr/bin/env bash
set -u

cd ~/heat-project || exit 1
mkdir -p results/part4/strong_scaling

HOSTS="192.168.20.107:2,192.168.20.143:2,192.168.20.155:2"

for METHOD in strips blocks; do
    for trial in 1 2 3; do
        echo "Running LAN P=2 $METHOD trial $trial"

        LOG="results/part4/strong_scaling/p2_${METHOD}_LAN_trial${trial}.log"

        timeout --kill-after=10s 300s mpirun \
          --host "$HOSTS" \
          -np 2 --map-by node \
          --mca pml ob1 \
          --mca oob_tcp_if_include enp0s8 \
          --mca btl_tcp_if_include enp0s8 \
          --mca btl vader,tcp,self \
          "/home/mpi/heat-project/heat_${METHOD}" \
          --decomp "$METHOD" \
          --case 2 --N 512 --r 0.2 --steps 500 \
          > "$LOG" 2>&1

        rc=$?
        cat "$LOG"
        echo "Exit code: $rc"

        if [ "$rc" -ne 0 ]; then
            echo "FAILED: $METHOD trial $trial"
            exit "$rc"
        fi

        if ! grep -q "^decomp=${METHOD} .*P=2 .*N=512 " "$LOG"; then
            echo "FAILED: Missing timing summary"
            exit 1
        fi

        echo "PASS: $METHOD trial $trial"
    done
done

echo "ALL P=2 LAN BENCHMARKS PASSED"

