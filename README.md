# internal-tools

Ops scripts for the integrations team.

## reconcile_manifest.py

Compares a day's carrier manifests (nightly export in s3://daymoor-backups/exports/) with carrier-sync.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
scripts/reconcile/reconcile_manifest.py --date 2025-06-16 --dry-run
```

Reads the carrier-sync URL and ops token from `config/settings.toml`.
