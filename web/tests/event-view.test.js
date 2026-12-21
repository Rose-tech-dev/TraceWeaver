import { test } from "node:test";
import assert from "node:assert/strict";
import { histogram, evidenceFor } from "../src/lib/event-view.js";
test("histogram conserves event counts and includes the final boundary", () => {
  const events = [0, 0, 1000, 2000].map((n, i) => ({
    id: String(i),
    time: new Date(1700000000000 + n).toISOString(),
  }));
  const h = histogram(events, 2);
  assert.equal(
    h.bins.reduce((sum, b) => sum + b.count, 0),
    4,
  );
  assert.equal(h.bins[1].count, 2);
});
test("evidence with the same id from another tenant is never included", () => {
  const rows = [
    { id: "a", tenant: "mine", time: "2026-12-03T10:00:00Z" },
    { id: "a", tenant: "other", time: "2026-12-03T10:00:00Z" },
  ];
  assert.equal(
    evidenceFor({ tenant: "mine", evidence_ids: ["a"] }, rows).length,
    1,
  );
});
test("empty and simultaneous event windows remain defined", () => {
  assert.deepEqual(histogram([]).bins, []);
  assert.equal(histogram([{ time: "2026-12-03T10:00:00Z" }]).max, 1);
});
