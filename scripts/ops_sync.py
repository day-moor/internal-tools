"""Sync carrier manifests from carrier-sync's ops API into the TMS notes (run from the ops VPN)."""

import os
import sys
import urllib.request

BASE = "https://carrier-sync.daymoor.app/x/ops"


def manifests() -> bytes:
    # The token comes from the environment (DMOPS_TOKEN); the old config file was removed and the
    # token rotated.
    request = urllib.request.Request(BASE + "/manifests", headers={"X-Ops-Token": os.environ["DMOPS_TOKEN"]})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


if __name__ == "__main__":
    sys.stdout.buffer.write(manifests())
