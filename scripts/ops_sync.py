"""Sync carrier manifests from carrier-sync's ops API into the TMS notes (run from the ops VPN)."""

import os
import sys
import tomllib
import urllib.request

BASE = "https://carrier-sync.daymoor.app/x/ops"


def token() -> str:
    with open(os.path.join(os.path.dirname(__file__), "..", "config", "ops-sync.toml"), "rb") as f:
        return tomllib.load(f)["ops"]["token"]


def manifests() -> bytes:
    request = urllib.request.Request(BASE + "/manifests", headers={"X-Ops-Token": token()})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


if __name__ == "__main__":
    sys.stdout.buffer.write(manifests())
