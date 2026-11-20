
#!/usr/bin/env bash
set -u

cd ~/heat-project || exit 1

DIR="results/part4/strong_scaling"
mkdir -p "$DIR"

HOSTS="192.168.20.107:2,192.168.20.143:2,192.168.20.155:2"

for P in 2 3 4 5 6; do

  if [ "$P" -le 2 ]; then
    HOSTS="192.168.20.107:2"
  elif [ "$P" -le 4 ]; then
    HOSTS="192.168.20.107:2,192.168.20.143:2"
  else
    HOSTS="192.168.20.107:2,192.168.20.143:2,192.168.20.155:2"
  fi

  for METHOD in strips blocks; do
    for trial in 1 2 3; do

      LOG="$DIR/p${P}_${METHOD}_LAN_slot_trial${trial}.log"
      STATUS="${LOG}.exit"

      # Skip previously verified successful trials.
      if [ -f "$STATUS" ] && \
         [ "$(cat "$STATUS")" = "0" ] && \
         grep -q "^decomp=${METHOD} .*P=${P} .*N=512 .*steps=500 " "$LOG"; then
        echo "SKIP: P=$P $METHOD trial=$trial"
        continue
      fi

      echo "RUN: P=$P $METHOD slot trial=$trial"

      timeout --kill-after=10s 360s mpirun \
        --host "$HOSTS" \
        -np "$P" --map-by slot \
        --mca pml ob1 \
        --mca oob_tcp_if_include enp0s8 \
        --mca btl_tcp_if_include enp0s8 \
        --mca btl vader,tcp,self \
        "/home/mpi/heat-project/heat_${METHOD}" \
        --decomp "$METHOD" \
        --case 2 --N 512 --r 0.2 --steps 500 \
        > "$LOG" 2>&1

      rc=$?
      echo "$rc" > "$STATUS"
      cat "$LOG"

      if [ "$rc" -ne 0 ]; then
        echo "FAILED: P=$P $METHOD trial=$trial exit=$rc"
        exit "$rc"
      fi

      if ! grep -q "^decomp=${METHOD} .*P=${P} .*N=512 .*steps=500 " "$LOG"; then
        echo "FAILED: Missing expected timing summary"
        exit 1
      fi

      echo "PASS: P=$P $METHOD trial=$trial"
    done
  done
done

echo "ALL N512 SLOT BENCHMARKS COMPLETED"

