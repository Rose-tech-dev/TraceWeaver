export function histogram(events, count = 30) {
  if (!events.length) return { bins: [], start: 0, end: 0, max: 0 };
  const times = events.map((e) => Date.parse(e.time));
  const start = Math.min(...times),
    end = Math.max(...times);
  const span = Math.max(1, end - start);
  const bins = Array.from({ length: count }, (_, i) => ({
    start: start + (i * span) / count,
    end: start + ((i + 1) * span) / count,
    count: 0,
  }));
  for (const at of times)
    bins[Math.min(count - 1, Math.floor(((at - start) / span) * count))]
      .count++;
  return { bins, start, end, max: Math.max(...bins.map((b) => b.count)) };
}
export function evidenceFor(alert, events) {
  const ids = new Set(alert?.evidence_ids || []);
  return events
    .filter((e) => ids.has(e.id) && e.tenant === alert.tenant)
    .sort((a, b) => Date.parse(a.time) - Date.parse(b.time));
}
export const ruleName = (rule) =>
  rule === "audit_logging_disabled"
    ? "Audit shutdown"
    : rule === "volume_baseline"
      ? "Volume threshold"
      : "Identity misuse";
export function byteLabel(bytes) {
  if (bytes >= 1_000_000) return (bytes / 1_000_000).toFixed(1) + " MB";
  if (bytes >= 1000) return Math.round(bytes / 1000) + " KB";
  return bytes + " B";
}
