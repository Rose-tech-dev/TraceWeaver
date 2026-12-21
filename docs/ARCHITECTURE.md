# Architecture and engineering decisions

```mermaid
flowchart LR
  A[Canonical events or narrow adapter] --> B[Validated atomic inbox]
  B --> C[(SQLite events and quarantine)]
  C --> D[Indexed event-time replay]
  D --> E[Bounded temporal correlation]
  E --> F[Explainable alerts]
  F --> G[Independent case labels]
  G --> H[Precision, recall and missed cases]
```

## Module responsibilities

- `model.py`: typed event value, canonicalization, timestamps, strict normalization, explicit CloudTrail adapter.
- `store.py`: schema, atomic batches, deduplication, watermarks, quarantine, event ordering, source visibility.
- `engine.py`: temporal detection with no database dependency; independent case-level evaluation.
- `cli.py`: bounded NDJSON reads and command-line I/O.
- `demo.py`: fixed synthetic example orchestration.

## Why Python and SQL

Python makes the stateful detection rules and evaluation logic easy to inspect and adapt. SQLite provides transactions, durable uniqueness constraints, and indexed replay without an external service. Parameterized SQL treats identifiers from logs as data. The design makes its evidence processing visible rather than hiding it in an opaque model.

## Event-time guarantees

Watermarks are scoped to each tenant. Incoming records older than `latest_seen - allowed_lateness` are quarantined rather than incorporated into an incomplete history. The inbox stores an exact content digest with each event ID. An exact duplicate is harmless; the same ID with different content aborts the batch.

Detection expects nondecreasing event time. SQLite replay provides that order. Events at exactly the same time are ordered by ID and tenant; that deterministic ordering is not proof of real-world causality. Revisit source sequencing when an environment needs subsecond causal ordering.

The detector keeps episode state per tenant/principal/service. A new login resets the correlation episode. Inactivity expires it. Permission changes reset the read window for the sequence; repeated reads within an alerted episode do not generate repeated pages. A fresh login or a fresh episode can alert again.

## Complexity

Store replay is indexed and streamed. Detector state is proportional to active keys and events retained in the configured window. Byte aggregation is incremental rather than recomputed from the entire window for every read. Heap-based expiry adds logarithmic maintenance per relevant event. Very high event rates inside one window can still use substantial memory; this is not a distributed SIEM.

Evaluation is intentionally strict and case-based. Duplicate alerts cannot multiply true positives. Overlapping labels and unlabeled alerts are errors. The small reference evaluator prioritizes correctness and inspectability over large-scale label joining.

## Extension points

Add provider-specific adapters at the normalization boundary, with explicit mappings and failure-event tests. Add rules over the typed event iterator rather than embedding provider details in the store. Add approved-change context as another authenticated data source; suppressing by an untrusted `approved=true` field in an incoming log would be unsafe.
