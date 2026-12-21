# Threat model and analytical limits

The assets are event integrity, tenant isolation, reliable replay, and honest evaluation. Inputs can be malformed, duplicated, reordered, misleading, or incomplete.

The normalization boundary rejects unknown event kinds, empty identifiers, invalid timestamps, bad types, and oversized records. SQL is parameterized. Atomic batches prevent half-ingested evidence after a validation error. Tenant-scoped keys prevent one customer's watermark or event ID from interfering with another customer's data.

A source may lie about identity, country, MFA, or time. This local tool does not authenticate log producers or verify provider signatures. Stored SHA-256 identifies content; it does not authenticate its origin. Country heuristics do not establish malicious intent. The sequence rule can miss attacks with local origins, missing logs, MFA-present sessions, or low-volume reads. Source silence is reported as visibility uncertainty.

Excessively late events require an analyst decision and an explicit reprocessing strategy. The tool retains them but does not quietly rewrite prior alert history. Files and SQLite databases inherit the local user's permissions; there is no hosted service or multi-user access-control layer.

All demo data and account IDs are synthetic. No phishing messages, credential collection, malware, exploit delivery, or remote scanning are included.
