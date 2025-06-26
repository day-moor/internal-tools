#!/usr/bin/env bash
# Replay one EDI batch (204 load tenders, 214 status, 210 invoices) through the EDI gateway.
#
#   1. fetch the original interchange from the archive: sftp edi-ops@sftp.edi.daymoor.com
#   2. resubmit it:  POST https://edi-gw.int.daymoor.dev/internal/edi/replay/{batchId}
#
# Usage:  edi/replay_batch.sh <batchId> [--fetch-only]
#         batch ids look like EDI-20260302-0417 (see the gateway's failed-batches dashboard)
#
# Needs: DM_OPS_TOKEN in the environment, your SSH key on the edi-ops account, and the VPN
# (edi-gw.int is internal only).
set -euo pipefail

SFTP_TARGET="edi-ops@sftp.edi.daymoor.com"
GATEWAY="https://edi-gw.int.daymoor.dev"

batch_id="${1:?usage: $0 <batchId> [--fetch-only]}"
fetch_only="${2:-}"

if [[ ! "$batch_id" =~ ^EDI-[0-9]{8}-[0-9]{4}$ ]]; then
  echo "batch id should look like EDI-20260302-0417, got: $batch_id" >&2
  exit 2
fi

workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT

day="${batch_id:4:8}"
remote="/archive/${day:0:4}/${day:4:2}/${day:6:2}/${batch_id}.x12"

echo "fetching ${remote} from ${SFTP_TARGET}"
sftp -q -b - "$SFTP_TARGET" <<SFTP
get ${remote} ${workdir}/${batch_id}.x12
SFTP

segments="$(tr '~' '\n' <"${workdir}/${batch_id}.x12" | grep -c '^ST\*' || true)"
echo "${batch_id}: ${segments} transaction sets"

if [[ "$fetch_only" == "--fetch-only" ]]; then
  cp "${workdir}/${batch_id}.x12" "./${batch_id}.x12"
  echo "saved ./${batch_id}.x12"
  exit 0
fi

: "${DM_OPS_TOKEN:?export DM_OPS_TOKEN first (Vault: secret/ops/carrier-sync)}"

curl --fail-with-body -sS -X POST "${GATEWAY}/internal/edi/replay/${batch_id}" \
  -H "X-Ops-Token: ${DM_OPS_TOKEN}" \
  -H "Content-Type: application/edi-x12" \
  -H "User-Agent: daymoor-internal-tools/edi-replay" \
  --data-binary "@${workdir}/${batch_id}.x12"
echo
echo "replayed ${batch_id}; watch the gateway dashboard in Grafana for the 997 acknowledgements"
