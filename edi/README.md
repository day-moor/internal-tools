# EDI replay

Carriers and shippers send us X12 over SFTP (204 load tenders, 214 shipment status, 210 invoices). The EDI
gateway (`edi-gw.int.daymoor.dev`, internal) parses each interchange into a batch. When a batch fails, for
example because a SCAC was unknown at the time or a partner sent a bad segment, fix the cause and replay it:

```sh
edi/replay_batch.sh EDI-20260302-0417               # fetch from the archive and resubmit
edi/replay_batch.sh EDI-20260302-0417 --fetch-only  # just download the .x12 for a look
```

- Archive: `sftp edi-ops@sftp.edi.daymoor.com`, under `/archive/YYYY/MM/DD/`. Access is by SSH key; ask
  platform engineering to add yours.
- Replay endpoint: `POST https://edi-gw.int.daymoor.dev/internal/edi/replay/{batchId}` with `X-Ops-Token`.
- The UAT gateway for partner onboarding is `edi-uat.daymoor.dev`. Never replay production batches there.

Replays are idempotent per transaction set control number, so replaying twice does not double-tender a load.
