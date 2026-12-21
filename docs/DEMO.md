# Demonstration and analyst narrative

1. Run `python -m traceweaver demo`.
2. Show the exact duplicate and late-event quarantine counts.
3. Open one alert and trace its evidence IDs back into the NDJSON.
4. Compare the two case-level evaluation tables. Discuss the precision/recall tradeoff rather than calling the correlated detector universally better.
5. Explain the authorized maintenance false alarm: the current data cannot distinguish it from a compromised remote session.
6. Show the missing permission log and late audit event in the missed-case list.
7. Point out the missing heartbeat source in source visibility. Explain that absence of an alert is weaker evidence when telemetry is missing.
8. Run the tests, especially tenant separation and atomic ingest rollback.

Software engineering discussion: event-time versus arrival-time ordering, transactions, durable deduplication, deterministic fingerprints, bounded state, and the boundary between source adapters and detection rules.
