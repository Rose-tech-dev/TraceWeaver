# TraceWeaver

On Windows, **double-click `Run-Demo.cmd`** to run the local example. The source commands and runtime requirements are below.
**Reconstruct security activity across log sources, retain late evidence, and measure the tradeoff between fewer false alarms and missed attacks.**

TraceWeaver is an independent security analyst and detection engineering project. Python handles event processing and analysis; SQLite supplies a durable inbox, deduplication, event-time replay, tenant watermarks, and inspectable quarantine. Runtime dependencies: Python 3.12+ with its standard library.

## Run immediately

Run these commands from this project's directory:

```sh
python -m traceweaver demo
python -m unittest discover -s tests -v
```

The demo creates a temporary database, uses the included hand-labeled synthetic cases, reports its mistakes, and removes its temporary data on exit. It does not contact any log provider.

For a persistent investigation:

```sh
python -m traceweaver --db investigation.sqlite ingest examples/events.ndjson
python -m traceweaver --db investigation.sqlite replay
python -m traceweaver --db investigation.sqlite evaluate examples/truth.json
python -m traceweaver --db investigation.sqlite quarantine
python -m traceweaver --db investigation.sqlite coverage --at 2026-11-10T10:23:00Z --expected lu-fintech-lab/idp lu-fintech-lab/cloud lu-fintech-lab/storage-heartbeats
```

On Windows with the Python launcher installed, `py -3.12` can replace `python`. Set a working Python executable first if Windows resolves `python` to the Microsoft Store alias.

## Detection logic

The correlated rule looks for all of the following inside one configured time window, for the **same tenant, identity, and service**:

1. A successful login outside an operator-configured country baseline, with `mfa` explicitly false.
2. A later permission change.
3. Aggregated measured object-read bytes crossing a threshold.

Audit logging shutdown has a separate alert and does not require that sequence. A volume-only baseline is available for comparison. Alerts carry the exact evidence IDs, rule, explanation, event time, and deterministic fingerprint.

Country baseline defaults are LU, BE, FR, and DE. This is a scenario configuration, not a national risk ranking. Change it through the Python `detect(..., trusted_countries=...)` interface for your environment. Geography is an imperfect signal: legitimate travel can trigger it, while a compromised local identity can evade it.

## The demo reports real tradeoffs

The independent label file contains 12 cases: five malicious and seven benign. Labels are not fields in the detector input and the evaluator never invents them from alerts.

| Mode | True positive cases | False alarms | Missed malicious cases |
|---|---:|---:|---:|
| Volume baseline | 4 | 5 | 1 |
| Correlated | 3 | 1 | 2 |

The correlated rule has higher precision and lower recall on this deliberately small dataset. An authorized remote maintenance sequence remains a false positive. A missing permission-change event and an excessively late audit event remain misses. These results are synthetic regression evidence, not estimates of production effectiveness.

`examples/scenario-notes.json` explains every label. Supplying an alert outside labeled cases makes evaluation fail rather than silently improving a score.

## Data engineering features

- Atomic ingest batches: invalid input or conflicting reused IDs roll back the whole batch.
- `(tenant, event_id)` deduplication persists after restart.
- Tenant-specific watermarks tolerate a configurable out-of-order budget, default 120 seconds.
- Late records are retained in a separate quarantine table with a reason.
- Replay uses an indexed event-time order, with event ID and tenant as deterministic tie-breakers.
- Per-identity sliding windows use incremental byte totals and expire inactive state.
- Source silence and missing sources remain visible; silence alone is not proof of an outage.

## Input and adapter

The canonical NDJSON contract is visible in `examples/events.ndjson`: `id`, `time`, `tenant`, `source`, `principal`, `service`, `kind`, `attrs`. Timestamps require a timezone. Byte counts must be nonnegative safe integers. Unknown event kinds and malformed records are rejected.

```sh
python -m traceweaver normalize-cloudtrail examples/cloudtrail-stop-logging.json --service customer-vault
```

The narrow CloudTrail adapter supports ConsoleLogin, StopLogging, PutRolePolicy, and AttachRolePolicy. Failed management calls are not treated as successful changes. CloudTrail management events do not supply the object byte counts required by the bulk-read rule. Country/MFA enrichment and storage-access adapters would be separate integrations.

See [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md), [docs/THREAT_MODEL.md](../docs/THREAT_MODEL.md), and [docs/DEMO.md](../docs/DEMO.md). The regional problem context is documented by [Luxembourg's phishing guidance](https://guichet.public.lu/fr/citoyens/actualites/2025/fevrier/12-govcert.html) and [CERT-EU's 2025 threat review](https://cert.europa.eu/blog/threat-landscape-report-2025).
