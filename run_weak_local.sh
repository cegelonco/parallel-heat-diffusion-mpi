
#!/usr/bin/env bash
set -u

cd ~/heat-project || exit 1
DIR="results/part4/weak_scaling"
mkdir -p "$DIR"

for METHOD in strips blocks; do
  for SPEC in "1 1024" "2 1448"; do
    read -r P N <<< "$SPEC"

    for trial in 1 2 3; do
      LOG="$DIR/local_p${P}_${METHOD}_trial${trial}.log"
      STATUS="${LOG}.exit"

      if [ -f "$LOG" ] && [ -f "$STATUS" ] &&
         [ "$(cat "$STATUS")" = "0" ] &&
         grep -Eq "^decomp=${METHOD} .*P=${P} .*N=${N} .*steps=500 .*t_total=" "$LOG"; then
        echo "SKIP: P=$P $METHOD trial=$trial"
        continue
      fi

      echo "RUN: Weak scaling P=$P N=$N $METHOD trial=$trial"

      timeout --kill-after=5s 180s mpirun \
        --host localhost:2 \
        -np "$P" --map-by slot \
        --mca pml ob1 \
        --mca btl vader,tcp,self \
        "/home/mpi/heat-project/heat_${METHOD}" \
        --decomp "$METHOD" \
        --case 2 --N "$N" --r 0.2 --steps 500 \
        > "$LOG" 2>&1

      rc=$?
      echo "$rc" > "$STATUS"
      cat "$LOG"
      echo "Exit code: $rc"

      if [ "$rc" -ne 0 ]; then
        echo "FAILED: $METHOD P=$P trial=$trial"
        exit "$rc"
      fi

      if ! grep -Eq "^decomp=${METHOD} .*P=${P} .*N=${N} .*steps=500 .*t_total=" "$LOG"; then
        echo "FAILED: Missing timing summary"
        exit 1
      fi

      echo "PASS: $METHOD P=$P trial=$trial"
    done
  done
done

echo "LOCAL WEAK SCALING COMPLETED"

