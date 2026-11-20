
#!/usr/bin/env bash
set -u

cd ~/heat-project || exit 1
DIR="results/part4/strong_scaling"
mkdir -p "$DIR"

for METHOD in strips blocks; do
  for PLACEMENT in local slot node; do

    if [ "$PLACEMENT" = "local" ]; then
      P=1
      MAP=slot
      HOSTS="192.168.20.107:2"
    elif [ "$PLACEMENT" = "slot" ]; then
      P=2
      MAP=slot
      HOSTS="192.168.20.107:2"
    else
      P=2
      MAP=node
      HOSTS="192.168.20.107:2,192.168.20.143:2"
    fi

    for trial in 1 2 3; do
      LOG="$DIR/n8192_p${P}_${METHOD}_${PLACEMENT}_trial${trial}.log"
      STATUS="${LOG}.exit"

      if [ -f "$STATUS" ] &&
         [ "$(cat "$STATUS")" = "0" ] &&
         grep -q "^decomp=${METHOD} .*P=${P} .*N=8192 .*steps=500 " "$LOG"; then
        echo "SKIP: $METHOD $PLACEMENT trial $trial"
        continue
      fi

      echo "RUN: N=8192 P=$P $METHOD $PLACEMENT trial=$trial"

      timeout --kill-after=10s 900s mpirun \
        --host "$HOSTS" \
        -np "$P" --map-by "$MAP" \
        --mca pml ob1 \
        --mca oob_tcp_if_include enp0s8 \
        --mca btl_tcp_if_include enp0s8 \
        --mca btl vader,tcp,self \
        "/home/mpi/heat-project/heat_${METHOD}" \
        --decomp "$METHOD" \
        --case 2 --N 8192 --r 0.2 --steps 500 \
        > "$LOG" 2>&1

      rc=$?
      echo "$rc" > "$STATUS"
      cat "$LOG"
      echo "Exit code: $rc"

      if [ "$rc" -ne 0 ]; then
        echo "FAILED: $LOG"
        exit "$rc"
      fi

      if ! grep -q "^decomp=${METHOD} .*P=${P} .*N=8192 .*steps=500 " "$LOG"; then
        echo "FAILED: Missing expected timing summary"
        exit 1
      fi

      echo "PASS: $METHOD $PLACEMENT trial $trial"
    done
  done
done

echo "ALL N8192 STAGE 1 BENCHMARKS COMPLETED"

