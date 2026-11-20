
#!/usr/bin/env bash
set -u

cd ~/heat-project || exit 1

DIR="results/part4/strong_scaling"
mkdir -p "$DIR"

HOSTS="192.168.20.107:2,192.168.20.143:2,192.168.20.155:2"

P="${1:-5}"

if [[ "$P" != "5" && "$P" != "6" ]]; then
    echo "Usage: $0 5|6"
    exit 1
fi

for MAP in node slot; do
    for METHOD in strips blocks; do
        for trial in 1 2 3; do

            LOG="$DIR/n2048_p${P}_${METHOD}_${MAP}_trial${trial}.log"
            STATUS="${LOG}.exit"

            if [ -f "$LOG" ] && [ -f "$STATUS" ] &&
               [ "$(cat "$STATUS")" = "0" ] &&
               grep -Eq "^decomp=${METHOD} .*P=${P} .*N=2048 .*steps=500 .*t_total=" "$LOG"; then
                echo "SKIP: P=$P $METHOD $MAP trial=$trial"
                continue
            fi

            echo "RUN: N=2048 P=$P $METHOD $MAP trial=$trial"

            timeout --kill-after=10s 360s mpirun \
              --host "$HOSTS" \
              -np "$P" --map-by "$MAP" \
              --mca pml ob1 \
              --mca oob_tcp_if_include enp0s8 \
              --mca btl_tcp_if_include enp0s8 \
              --mca btl vader,tcp,self \
              "/home/mpi/heat-project/heat_${METHOD}" \
              --decomp "$METHOD" \
              --case 2 --N 2048 --r 0.2 --steps 500 \
              > "$LOG" 2>&1

            rc=$?
            echo "$rc" > "$STATUS"

            cat "$LOG"
            echo "Exit code: $rc"

            if [ "$rc" -ne 0 ]; then
                echo "FAILED: $LOG"
                exit "$rc"
            fi

            if ! grep -Eq "^decomp=${METHOD} .*P=${P} .*N=2048 .*steps=500 .*t_total=" "$LOG"; then
                echo "99" > "$STATUS"
                echo "FAILED: Missing timing summary"
                exit 1
            fi

            echo "PASS: P=$P $METHOD $MAP trial=$trial"

        done
    done
done

echo "ALL N2048 P=$P BENCHMARKS COMPLETED"

