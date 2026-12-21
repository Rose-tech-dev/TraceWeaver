# Browser interface and API

## Data contract

The UI uses same-origin HTTP JSON. Every POST includes `Content-Type: application/json` and `X-Workspace: TraceWeaver`. A workspace header is a CSRF boundary, not an authentication credential. ContainmentLab additionally requires its authenticated session cookie for case data and actions.

```text
GET /api/health -> {ok:true,project:"TraceWeaver"}
GET /api/workspace?dataset=id · GET /api/export?dataset=id
POST /api/import {name,content,format,service,preserve_order}
POST /api/config {dataset,config:{mode,min_bytes,window_seconds}}
POST /api/disposition {dataset,alert_id,status,note,expected_version}
```

Requests are bounded to 8 MiB at the transport. ContainmentLab evidence files are bounded to 4 MiB before base64 encoding. TraceWeaver imports are bounded to 20,000 records. Revisions in mutation requests prevent a stale browser from silently overwriting a newer edit. Where no revision is exposed, the workspace serializes the operation. Errors are surfaced in the interface.

## Persistence and startup

The launcher starts this project's backend in its visible terminal and opens the browser only after its health identity matches. It does not install packages, configure a scheduler, or start another project. Built assets run offline.

A catalog SQLite database keeps datasets and analyst decisions. Each imported log set has its own event store. Sample truth labels belong only to the labeled sample; a new imported dataset is evaluated without ground-truth accuracy metrics.

## Motion, responsive layout and accessibility

GSAP entrance motion is scoped and cleaned up when components unmount. Reduced-motion preferences disable decorative entrance animation. Timeline replay is user-triggered and traverses actual event timestamps. Navigation, native forms and dialogs use keyboard-operable controls and visible focus. Wide data surfaces scroll inside their panel at narrow viewport sizes; the page itself remains within the viewport.

## Review and production extension

CloudTrail intake intentionally supports ConsoleLogin, StopLogging, PutRolePolicy and AttachRolePolicy. Object byte volumes require canonical access events. The sample evaluation exposes false alarms and blind spots; it is not a production detection benchmark. Start a production integration by implementing an authorized, typed input or action adapter, organizational identity, deployment isolation, backups and observability appropriate to that environment. Keep the existing model and approval constraints as the test boundary.
