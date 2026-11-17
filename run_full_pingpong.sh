
#!/bin/bash
set -euo pipefail

cd ~/heat-project
mkdir -p results

PAIR=${1:-node1-node1}
MAX_BYTES=${MAX_BYTES:-16777216}
TRIALS=${TRIALS:-3}

case "$PAIR" in
  node1-node1) HOSTS="local" ;;
  node1-node2) HOSTS="100.122.121.3,100.78.83.28" ;;
  node1-node3) HOSTS="100.122.121.3,100.79.211.28" ;;
  node2-node3) HOSTS="100.78.83.28,100.79.211.28" ;;
  *) echo "Unknown pair"; exit 1 ;;
esac

OUT="results/pingpong_${PAIR}_full.csv"

if [[ ! -f "$OUT" ]]; then
    echo "pair,bytes,repeats,trial,roundtrip_ms,oneway_ms" > "$OUT"
fi

if [[ "$PAIR" == "node1-node1" ]]; then
    MPI=(mpirun -np 2 --mca pml ob1
         --mca btl vader,self)
else
    MPI=(mpirun --host "$HOSTS" -np 2 --map-by node
         --mca pml ob1
         --mca oob_tcp_if_include tailscale0
         --mca btl_tcp_if_include tailscale0
         --mca btl vader,tcp,self)
fi

for ((size=8; size<=MAX_BYTES; size*=2)); do

    if ((size <= 4096)); then
        repeats=100
    elif ((size <= 65536)); then
        repeats=20
    elif ((size <= 1048576)); then
        repeats=3
    else
        repeats=1
    fi

    for ((trial=1; trial<=TRIALS; trial++)); do

        if awk -F, -v s="$size" -v t="$trial" \
          'NR>1 && $2==s && $4==t {found=1}
           END {exit !found}' "$OUT"; then
            echo "Skipping completed: $size bytes, trial $trial"
            continue
        fi

        success=0

        for attempt in 1 2 3; do
            echo "Testing $PAIR: $size bytes, trial $trial, attempt $attempt"

            if output=$("${MPI[@]}" \
                /home/mpi/heat-project/pingpong \
                "$size" "$repeats" 2>&1); then
                success=1
                break
            fi

            echo "MPI attempt failed:"
            echo "$output" | tail -n 8
            sleep 3
        done

        if ((success == 0)); then
            echo "Stopping after 3 failed attempts."
            echo "Completed results are preserved in $OUT"
            exit 1
        fi

        rtt=$(echo "$output" | awk '/^Round-trip time:/ {print $3}')
        one=$(echo "$output" | awk '/^One-way time:/ {print $3}')

        if [[ -z "$rtt" || -z "$one" ]]; then
            echo "Missing timing result."
            exit 1
        fi

        echo "$PAIR,$size,$repeats,$trial,$rtt,$one" >> "$OUT"
        echo "Saved: RTT=$rtt ms"
    done
done

echo "Benchmark completed: $OUT"

