
#!/usr/bin/env bash
set -euo pipefail

cd ~/heat-project
mkdir -p results

for N in 10 11; do
    for CASE in 1 2 V; do

        REF="results/blocks_ref_${CASE}_N${N}.bin"

        ./heat --case "$CASE" --N "$N" \
          --r 0.2 --steps 20 --out "$REF"

        for P in 1 2 3 4; do

            OUT="results/blocks_${CASE}_N${N}_P${P}.bin"

            echo "Testing Case=$CASE N=$N P=$P"

            mpirun --oversubscribe -np "$P" \
              ./heat_blocks \
              --decomp blocks \
              --case "$CASE" --N "$N" \
              --r 0.2 --steps 20 \
              --out "$OUT"

            cmp "$REF" "$OUT"

            echo "PASS: Case=$CASE N=$N P=$P"
        done
    done
done

echo "ALL 24 LOCAL BLOCK TESTS PASSED"

