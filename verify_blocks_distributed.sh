
#!/usr/bin/env bash
set -euo pipefail

cd /home/mpi/heat-project
mkdir -p results

MPI_OPTS=(
    --map-by slot
    --mca pml ob1
    --mca oob_tcp_if_include tailscale0
    --mca btl_tcp_if_include tailscale0
    --mca btl tcp,self
)

check() {
    P=$1
    N=$2
    CASE=$3
    HOSTS=$4

    REF="results/blocks_ref_${CASE}_N${N}.bin"
    OUT="results/blocks_dist_${CASE}_N${N}_P${P}.bin"

    echo "Testing distributed blocks: P=$P N=$N Case=$CASE"

    ./heat --case "$CASE" --N "$N" \
        --r 0.2 --steps 5 --out "$REF"

    timeout 180 mpirun \
        --host "$HOSTS" \
        -np "$P" \
        "${MPI_OPTS[@]}" \
        /home/mpi/heat-project/heat_blocks \
        --decomp blocks \
        --case "$CASE" --N "$N" \
        --r 0.2 --steps 5 \
        --out "/home/mpi/heat-project/$OUT"

    cmp "$REF" "$OUT"

    echo "PASS: P=$P N=$N Case=$CASE"
}

check 3 11 V \
"100.122.121.3:1,100.78.83.28:1,100.79.211.28:1"

check 4 10 2 \
"100.122.121.3:2,100.78.83.28:2"

echo "ALL DISTRIBUTED BLOCK TESTS PASSED"

