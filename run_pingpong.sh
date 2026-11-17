
#!/bin/bash
set -e

mkdir -p results

OUT="results/pingpong_node2_node3.csv"

echo "bytes,repeats,roundtrip_ms,oneway_ms" > "$OUT"

for size in 8 64 512 4096 65536 1048576
do
    if [ "$size" -le 4096 ]; then
        repeats=100
    elif [ "$size" -le 65536 ]; then
        repeats=20
    else
        repeats=3
    fi

    echo "Testing $size bytes..."

    result=$(mpirun \
        --host 100.78.83.28,100.79.211.28 \
        -np 2 --map-by node \
        --mca pml ob1 \
        --mca oob_tcp_if_include tailscale0 \
        --mca btl_tcp_if_include tailscale0 \
        --mca btl vader,tcp,self \
        /home/mpi/heat-project/pingpong \
        "$size" "$repeats")

    rtt=$(echo "$result" | awk '/^Round-trip time:/ {print $3}')
    oneway=$(echo "$result" | awk '/^One-way time:/ {print $3}')

    echo "$size,$repeats,$rtt,$oneway" >> "$OUT"

    echo "$result"
done

echo "Results saved to $OUT"

