#!/usr/bin/env python3
"""Reconcile a day's carrier manifest export against carrier-sync.

The nightly export job writes one gzipped JSON manifest per carrier under
s3://daymoor-backups/exports/manifests/YYYY/MM/DD/. This script reads it, sends it to
carrier-sync's ops endpoint (https://carrier-sync.daymoor.app/x/ops/reconcile-manifest) and
prints the shipments whose status or charges disagree.

Usage:
    reconcile_manifest.py --date 2025-06-16 [--carrier ABCD] [--dry-run]

Settings (URL, ops token, timeout) are read from config/settings.toml.
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import sys
import tomllib
from pathlib import Path

import boto3
import requests

RECONCILE_PATH = "/x/ops/reconcile-manifest"
EXPORTS_URI = "s3://daymoor-backups/exports/"
SETTINGS_PATH = Path(__file__).resolve().parents[2] / "config" / "settings.toml"


def load_settings() -> dict:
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--date", type=dt.date.fromisoformat, default=dt.date.today() - dt.timedelta(days=1))
    parser.add_argument("--carrier", help="only this SCAC")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    settings = load_settings()["carrier_sync"]

    s3 = boto3.client("s3")
    keys = manifest_keys(s3, args.date, args.carrier)
    if not keys:
        print(f"no manifests under {EXPORTS_URI}manifests/{args.date:%Y/%m/%d}/", file=sys.stderr)
        return 1

    rows = [row for bucket, key in keys for row in read_manifest(s3, bucket, key)]
    response = requests.post(
        settings["base_url"] + RECONCILE_PATH,
        headers={"X-Ops-Token": settings["ops_token"]},
        json={"date": args.date.isoformat(), "dryRun": args.dry_run, "rows": rows},
        timeout=settings.get("timeout_seconds", 60),
    )
    response.raise_for_status()
    mismatches = response.json().get("mismatches", [])

    print(f"reconcile {args.date}: {len(rows)} rows, {len(mismatches)} mismatches")
    for m in mismatches:
        print(f"  {m['shipmentId']}  {m['field']}: manifest={m['manifest']!r} tms={m['tms']!r}")
    return 1 if any(m.get("blocking") for m in mismatches) else 0


if __name__ == "__main__":
    sys.exit(main())
