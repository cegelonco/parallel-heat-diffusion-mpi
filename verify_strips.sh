
#!/usr/bin/env bash
set -euo pipefail

cd /home/mpi/heat-project
mkdir -p results

MPI_OPTS=(
  --map-by slot
  --mca pml ob1
  --mca oob_tcp_if_include tailscale0
  --mca btl_tcp_if_include tailscale0
  --mca btl vader,tcp,self
)

check() {
  P=$1
  N=$2
  CASE=$3
  STEPS=$4
  HOSTS=$5

  REF="results/c2_ref_${CASE}_N${N}.bin"
  OUT="results/c2_strips_${CASE}_N${N}_P${P}.bin"

  echo "Testing Case=$CASE N=$N P=$P Steps=$STEPS"

  ./heat --case "$CASE" --N "$N" --r 0.2 \
    --steps "$STEPS" --out "$REF"

  mpirun --host "$HOSTS" -np "$P" \
    "${MPI_OPTS[@]}" \
    /home/mpi/heat-project/heat_strips \
    --decomp strips --case "$CASE" \
    --N "$N" --r 0.2 --steps "$STEPS" \
    --out "/home/mpi/heat-project/$OUT"

  cmp "$REF" "$OUT"
  echo "PASS: Case=$CASE N=$N P=$P"
}

check 1 16 1 20 "100.122.121.3:1"
check 2 8 2 1 "100.122.121.3:1,100.78.83.28:1"
check 3 11 V 5 "100.122.121.3:1,100.78.83.28:1,100.79.211.28:1"
check 4 10 2 5 "100.122.121.3:2,100.78.83.28:1,100.79.211.28:1"

echo "ALL PART 2 CORRECTNESS TESTS PASSED"

