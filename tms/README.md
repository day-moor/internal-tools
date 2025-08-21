# TMS notes

Daymoor runs **McLeod LoadMaster** as its transportation management system: orders, dispatch, driver pay and
freight billing all live there.

- Web client: https://tms.corp.daymoor.com (corporate network or VPN only)
- Desktop client: installed by IT on dispatch workstations; it connects to the same host.
- Owners: Integrations (Mateo Alvarez) for interfaces, Platform (Lucas Moreau) for the servers.

## How data flows

1. Orders entered in LoadMaster, or tendered over EDI 204, get a PRO number and a Connect shipment id
   (`DMF-YYYY-NNNNNN`).
2. carrier-sync polls LoadMaster every five minutes for dispatch and status changes and publishes them to the
   tracking API, which feeds Daymoor Track, the Connect API and webhooks.
3. The nightly export writes manifests to `s3://daymoor-backups/exports/`; `scripts/reconcile/` compares them
   with what carrier-sync has.

## Gotchas

- LoadMaster stores times in terminal local time without an offset. carrier-sync converts using the terminal's
  time zone (HAM and TOR: America/Toronto, CMH: America/New_York, LRD: America/Chicago).
- Accessorial codes differ between LoadMaster and the Connect API; the mapping lives in carrier-sync, not here.
- Month-end billing runs lock orders for about 40 minutes on the first business day. Don't replay EDI 210s
  during that window.
