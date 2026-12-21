#!/bin/bash
# Uso: sample_cluster.sh <ficheiro.csv> <duração (s)> <intervalo (s)> <namespace>
# Guarda, a cada intervalo, o CPU/memória de cada pod (kubectl top, metrics-server)
# e o número de réplicas prontas do Warracker.
OUT=$1; DURATION=$2; INTERVAL=$3; NS=${4:-default}
echo "elapsed_s,pod,cpu_millicores,memory_mib,warracker_ready" > "$OUT"
START=$(date +%s)
while [ $(( $(date +%s) - START )) -lt "$DURATION" ]; do
  T=$(( $(date +%s) - START ))
  READY=$(kubectl -n "$NS" get deploy warracker-deployment -o jsonpath='{.status.readyReplicas}' 2>/dev/null)
  kubectl -n "$NS" top pods --no-headers 2>/dev/null | \
    awk -v t="$T" -v r="${READY:-0}" '{gsub("m","",$2); gsub("Mi","",$3); print t","$1","$2","$3","r}' >> "$OUT"
  sleep "$INTERVAL"
done
