#!/usr/bin/env python3
"""Reconcile a day's carrier manifest export against carrier-sync.

The nightly export job writes one gzipped JSON manifest per carrier under
s3://daymoor-backups/exports/manifests/YYYY/MM/DD/. This script reads it, sends it to
carrier-sync's ops endpoint (https://carrier-sync.daymoor.app/x/ops/reconcile-manifest) and
prints the shipments whose status or charges disagree. With --notify it posts the summary to
Slack and opens a PagerDuty incident when there are blocking mismatches.

Usage:
    reconcile_manifest.py --date 2026-03-02 [--carrier ABCD] [--dry-run] [--notify]

Environment:
    DM_OPS_TOKEN    carrier-sync ops token, sent as X-Ops-Token
                    (Vault: secret/ops/carrier-sync; ask in #platform-oncall)
    AWS_PROFILE     a profile that can read the exports prefix
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import os
import sys
import tomllib
from pathlib import Path

import boto3
import requests

RECONCILE_URL = "https://carrier-sync.daymoor.app/x/ops/reconcile-manifest"
EXPORTS_URI = "s3://daymoor-backups/exports/"
SETTINGS_PATH = Path(__file__).resolve().parents[2] / "config" / "settings.toml"
USER_AGENT = "daymoor-internal-tools/reconcile"


def load_settings() -> dict:
    if not SETTINGS_PATH.exists():
        return {}
    with SETTINGS_PATH.open("rb") as fh:
        return tomllib.load(fh)


def split_s3_uri(uri: str) -> tuple[str, str]:
    bucket, _, prefix = uri.removeprefix("s3://").partition("/")
    return bucket, prefix


def manifest_keys(s3, day: dt.date, carrier: str | None) -> list[tuple[str, str]]:
    bucket, prefix = split_s3_uri(EXPORTS_URI)
    day_prefix = f"{prefix}manifests/{day:%Y/%m/%d}/"
    paginator = s3.get_paginator("list_objects_v2")
    keys = []
    for page in paginator.paginate(Bucket=bucket, Prefix=day_prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if carrier and f"manifest-{carrier.upper()}" not in key:
                continue
            keys.append((bucket, key))
    return keys


def read_manifest(s3, bucket: str, key: str) -> list[dict]:
    body = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
    return json.loads(gzip.decompress(body))


def reconcile(rows: list[dict], day: dt.date, token: str, dry_run: bool, timeout: int) -> dict:
    response = requests.post(
        RECONCILE_URL,
        headers={"X-Ops-Token": token, "User-Agent": USER_AGENT},
        json={"date": day.isoformat(), "dryRun": dry_run, "rows": rows},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()


def notify_slack(webhook_url: str, channel: str, text: str) -> None:
    requests.post(webhook_url, json={"channel": channel, "text": text}, timeout=10).raise_for_status()


def page_oncall(routing_key: str, summary: str, details: dict) -> None:
    requests.post(
        "https://events.pagerduty.com/v2/enqueue",
        json={
            "routing_key": routing_key,
            "event_action": "trigger",
            "payload": {
                "summary": summary,
                "source": "reconcile_manifest",
                "severity": "error",
                "custom_details": details,
            },
        },
        timeout=10,
    ).raise_for_status()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--date", type=dt.date.fromisoformat, default=dt.date.today() - dt.timedelta(days=1))
    parser.add_argument("--carrier", help="only this SCAC")
    parser.add_argument("--dry-run", action="store_true", help="ask carrier-sync to compare without fixing")
    parser.add_argument("--notify", action="store_true", help="post to Slack and page on blocking mismatches")
    args = parser.parse_args()

    token = os.environ.get("DM_OPS_TOKEN")
    if not token:
        print("DM_OPS_TOKEN is not set (Vault: secret/ops/carrier-sync)", file=sys.stderr)
        return 2

    settings = load_settings()
    timeout = settings.get("carrier_sync", {}).get("timeout_seconds", 60)
    notify = settings.get("notify", {})

    s3 = boto3.client("s3")
    keys = manifest_keys(s3, args.date, args.carrier)
    if not keys:
        print(f"no manifests under {EXPORTS_URI}manifests/{args.date:%Y/%m/%d}/", file=sys.stderr)
        return 1

    rows = [row for bucket, key in keys for row in read_manifest(s3, bucket, key)]
    result = reconcile(rows, args.date, token, args.dry_run, timeout)

    mismatches = result.get("mismatches", [])
    blocking = [m for m in mismatches if m.get("blocking")]
    summary = (
        f"reconcile {args.date}: {len(rows)} rows, {len(mismatches)} mismatches, "
        f"{len(blocking)} blocking{' (dry run)' if args.dry_run else ''}"
    )
    print(summary)
    for m in mismatches:
        print(f"  {m['shipmentId']}  {m['field']}: manifest={m['manifest']!r} tms={m['tms']!r}")

    if args.notify and notify:
        notify_slack(notify["slack_webhook_url"], notify.get("slack_channel", "#platform-oncall"), summary)
        if blocking:
            page_oncall(notify["pagerduty_routing_key"], summary, {"blocking": blocking[:20]})

    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
