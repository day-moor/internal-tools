# internal-tools

Day-to-day scripts for platform engineering and the integrations team. Not a product: no support, no
compatibility promises.

| Path | What |
| --- | --- |
| `scripts/reconcile/reconcile_manifest.py` | Compare a day's carrier manifests with carrier-sync and flag mismatches |
| `edi/replay_batch.sh` | Re-run a failed EDI batch through the gateway |
| `tms/` | Notes on the McLeod LoadMaster TMS and how it feeds carrier-sync |
| `Dockerfile` | Container image for the reconcile job: `registry.int.daymoor.dev/ops/reconcile` |

- Runbooks: https://runbooks.daymoor.dev
- Dashboards: Grafana at https://grafana.ops.daymoor.dev (VPN)
- On-call: Slack #platform-oncall

## Setup

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp config/settings.example.toml config/settings.toml
export DM_OPS_TOKEN=...   # Vault: secret/ops/carrier-sync
```

`config/settings.toml` is gitignored. Never commit tokens: carrier-sync and the EDI gateway accept the ops token
from the `DM_OPS_TOKEN` environment variable only.

## Running a reconcile

```sh
scripts/reconcile/reconcile_manifest.py --date 2026-03-02 --dry-run
scripts/reconcile/reconcile_manifest.py --date 2026-03-02 --notify
```

Exit code 1 means there are blocking mismatches; the runbook for those is "Manifest reconcile mismatches" on the
runbooks site.

## Container image

The reconcile job runs as a Kubernetes CronJob from `registry.int.daymoor.dev/ops/reconcile`. Build it
on the VPN (base images and Python packages come from the internal mirrors):

```sh
docker build -t registry.int.daymoor.dev/ops/reconcile:dev .
```
