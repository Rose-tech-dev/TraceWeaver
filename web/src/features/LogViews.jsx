import { useState } from "react";
import { Search, Download, Check } from "lucide-react";
import { timeLabel } from "../lib/api.js";
import { Empty } from "../components/ui.jsx";

export function Events({ data, onRaw }) {
  const [q, setQ] = useState("");
  const records = data.events.filter((e) =>
    (e.id + " " + e.principal + " " + e.kind + " " + e.tenant + " " + e.service)
      .toLowerCase()
      .includes(q.toLowerCase()),
  );
  return (
    <section className="table-panel" data-enter>
      <div className="table-toolbar">
        <h2>Indexed events</h2>
        <label className="search-field">
          <Search size={16} />
          <input
            aria-label="Search events"
            placeholder="Find an identity, event or service"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </label>
        <span>{records.length} records</span>
      </div>
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th>Time (UTC)</th>
              <th>Identity</th>
              <th>Event</th>
              <th>Source</th>
              <th>Service</th>
              <th>Evidence</th>
            </tr>
          </thead>
          <tbody>
            {records.map((e) => (
              <tr key={e.tenant + "/" + e.id}>
                <td className="mono nowrap">{timeLabel(e.time)}</td>
                <td>{e.principal}</td>
                <td>{e.kind.replaceAll("_", " ")}</td>
                <td>{e.source}</td>
                <td>{e.service}</td>
                <td>
                  <button className="text-button" onClick={() => onRaw(e)}>
                    Inspect record
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
export function Quarantine({ data }) {
  return (
    <section className="table-panel" data-enter>
      <div className="panel-heading">
        <h2>Quarantined evidence</h2>
        <span className="muted">Preserved outside the replay window</span>
      </div>
      {data.quarantine.length ? (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Tenant</th>
                <th>Event ID</th>
                <th>Reason</th>
              </tr>
            </thead>
            <tbody>
              {data.quarantine.map((e) => (
                <tr key={e.tenant + e.event_id}>
                  <td>{e.tenant}</td>
                  <td className="mono">{e.event_id}</td>
                  <td>{e.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <Empty title="No quarantined records">
          All imported records were accepted under the selected ordering policy.
        </Empty>
      )}
      <p className="table-explainer">
        A late record can change an investigation. It remains visible here
        rather than being silently discarded.
      </p>
    </section>
  );
}
export function Tuning({ data, busy, onSave }) {
  const [min, setMin] = useState(data.config.min_bytes),
    [window, setWindow] = useState(data.config.window_seconds),
    [mode, setMode] = useState(data.config.mode);
  const evaluation = data.evaluation;
  return (
    <div className="tuning-layout" data-enter>
      <section className="table-panel tuning-form">
        <h2>Detection settings</h2>
        <p className="muted">
          Recalculate alerts from the indexed source events.
        </p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            onSave({
              min_bytes: Number(min),
              window_seconds: Number(window),
              mode,
            });
          }}
        >
          <div className="form-grid">
            <label className="field">
              Rule mode
              <select value={mode} onChange={(e) => setMode(e.target.value)}>
                <option value="correlated">
                  Identity + privilege + bulk read
                </option>
                <option value="volume">Volume baseline</option>
              </select>
            </label>
            <label className="field">
              Read threshold (bytes)
              <input
                type="number"
                min="1"
                value={min}
                onChange={(e) => setMin(e.target.value)}
                required
              />
            </label>
            <label className="field">
              Correlation window (seconds)
              <input
                type="number"
                min="1"
                max="86400"
                value={window}
                onChange={(e) => setWindow(e.target.value)}
                required
              />
            </label>
          </div>
          <button className="button full" disabled={busy}>
            {busy ? "Replaying evidence…" : "Apply and replay"}
          </button>
        </form>
        <p className="setting-note">
          The country baseline is LU, BE, FR and DE. A login outside this set
          with MFA explicitly absent is one signal, not proof of malicious
          activity.
        </p>
      </section>
      <section className="table-panel evaluation-panel">
        <h2>
          {evaluation
            ? "Labeled case evaluation"
            : "Evaluation needs independent labels"}
        </h2>
        {evaluation ? (
          <>
            <p className="muted">
              Measured against the separate sample label manifest.
            </p>
            <div className="evaluation-metrics">
              <div>
                <strong>
                  {Math.round((evaluation.precision ?? 0) * 100)}%
                </strong>
                <span>Precision</span>
              </div>
              <div>
                <strong>{Math.round((evaluation.recall ?? 0) * 100)}%</strong>
                <span>Recall</span>
              </div>
            </div>
            <div className="evaluation-counts">
              <span>{evaluation.true_positives} detected cases</span>
              <span>{evaluation.false_positives} false alarms</span>
              <span>{evaluation.false_negatives} missed cases</span>
            </div>
            <h3>Missed cases</h3>
            {evaluation.missed_cases.length ? (
              <ul>
                {evaluation.missed_cases.map((id) => (
                  <li key={id}>{id}</li>
                ))}
              </ul>
            ) : (
              <p className="muted">No labeled malicious cases were missed.</p>
            )}
            <p className="setting-note">
              These are sample-case measurements. Uploaded logs without an
              independent label manifest do not receive an accuracy score.
            </p>
          </>
        ) : (
          <Empty title="No ground-truth labels attached">
            You can inspect events and alerts. Precision and recall are
            unavailable for this imported dataset.
          </Empty>
        )}
      </section>
    </div>
  );
}
