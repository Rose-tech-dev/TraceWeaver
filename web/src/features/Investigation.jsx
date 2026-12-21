import { useMemo } from "react";
import { TriangleAlert, Check, FileText } from "lucide-react";
import { evidenceFor, ruleName, byteLabel } from "../lib/event-view.js";
import { timeLabel } from "../lib/api.js";
import { Empty } from "../components/ui.jsx";

export default function Investigation({
  data,
  selected,
  onSelect,
  cutoff,
  onVerdict,
  onRaw,
}) {
  const alerts = data.alerts.filter(
    (a) => cutoff === null || Date.parse(a.time) <= cutoff,
  );
  const active = alerts.find((a) => a.id === selected) || alerts[0];
  const evidence = useMemo(
    () => evidenceFor(active, data.events),
    [active, data.events],
  );
  const disposition = active ? data.dispositions[active.id] : null;
  return (
    <div className="investigation-layout" data-enter>
      <section className="queue-panel">
        <div className="queue-heading">
          <h2>Investigation queue</h2>
          <span>{alerts.length}</span>
        </div>
        {alerts.map((alert) => {
          const status = data.dispositions[alert.id]?.status;
          return (
            <button
              key={alert.id}
              className={
                "alert-row " + (active?.id === alert.id ? "selected" : "")
              }
              onClick={() => onSelect(alert.id)}
            >
              <span
                className={
                  "alert-icon " + (status === "benign" ? "reviewed" : "")
                }
              >
                {status === "benign" ? (
                  <Check size={19} />
                ) : (
                  <TriangleAlert size={19} />
                )}
              </span>
              <span className="alert-label">
                <strong>{alert.principal}</strong>
                <small>
                  {ruleName(alert.rule)}
                  {status ? " · " + status : ""}
                </small>
              </span>
              <time className="mono">{timeLabel(alert.time)}</time>
            </button>
          );
        })}
        {!alerts.length && (
          <Empty
            title={
              cutoff !== null
                ? "Replaying source events"
                : "No alerts at this threshold"
            }
          >
            {cutoff !== null
              ? "Alerts appear when their evidence sequence is complete."
              : "Review source coverage and detection settings before drawing a conclusion."}
          </Empty>
        )}
      </section>
      <section className="evidence-panel">
        {active ? (
          <>
            <div className="evidence-heading">
              <h2>{active.principal}</h2>
              <div>
                <span>Rule: {ruleName(active.rule)}</span>
                <span>{evidence.length} evidence events</span>
                <span>{active.service}</span>
              </div>
            </div>
            <div className="evidence-sequence">
              {evidence.map((event) => (
                <div key={event.id} className="evidence-event">
                  <span className="event-dot" />
                  <time className="mono">{timeLabel(event.time)}</time>
                  <span className="event-kind">
                    {event.kind.replaceAll("_", " ")}
                  </span>
                  <div className="event-details mono">
                    {Object.entries(event.attrs).length ? (
                      Object.entries(event.attrs).map(([key, value]) => (
                        <span key={key}>
                          {key}={JSON.stringify(value)}{" "}
                          {key === "bytes" && (
                            <small>({byteLabel(value)})</small>
                          )}
                        </span>
                      ))
                    ) : (
                      <span>
                        {event.principal} · {event.service}
                      </span>
                    )}
                    <button
                      className="text-button"
                      aria-label={`Inspect raw event ${event.id}`}
                      onClick={() => onRaw(event)}
                    >
                      <FileText size={12} />
                      {event.id}
                    </button>
                  </div>
                </div>
              ))}
            </div>
            {disposition?.note && (
              <div className="analyst-note">
                <strong>Analyst note</strong>
                <p>{disposition.note}</p>
              </div>
            )}
            <footer className="evidence-actions">
              <button
                className="text-button"
                onClick={() => onRaw({ alert: active, evidence })}
              >
                View raw event
              </button>
              <div className="actions-inline">
                <button
                  className="button secondary"
                  onClick={() => onVerdict(active, "benign")}
                >
                  Mark benign
                </button>
                <button
                  className="button"
                  onClick={() => onVerdict(active, "incident")}
                >
                  Confirm incident
                </button>
              </div>
            </footer>
          </>
        ) : (
          <Empty title="Select an alert">
            The evidence sequence will appear here.
          </Empty>
        )}
      </section>
    </div>
  );
}
