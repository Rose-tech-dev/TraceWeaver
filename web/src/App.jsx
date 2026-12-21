import { useEffect, useRef, useState } from "react";
import { Database, Upload, Download, ChevronDown } from "lucide-react";
import { api, post } from "./lib/api.js";
import {
  Modal,
  FilePicker,
  JsonView,
  ErrorBanner,
  Loading,
  useEntrance,
  downloadJson,
} from "./components/ui.jsx";
import ReplayTimeline from "./features/ReplayTimeline.jsx";
import Investigation from "./features/Investigation.jsx";
import { Events, Quarantine, Tuning } from "./features/LogViews.jsx";

export default function App() {
  const root = useRef();
  const [data, setData] = useState(null),
    [error, setError] = useState(null),
    [busy, setBusy] = useState(false),
    [tab, setTab] = useState("Investigations"),
    [selected, setSelected] = useState(null),
    [cutoff, setCutoff] = useState(null),
    [raw, setRaw] = useState(null);
  const [importOpen, setImportOpen] = useState(false),
    [format, setFormat] = useState("canonical"),
    [service, setService] = useState("customer-vault"),
    [preserve, setPreserve] = useState(false),
    [verdict, setVerdict] = useState(null),
    [note, setNote] = useState(""),
    [notice, setNotice] = useState("");
  useEffect(() => {
    let live = true;
    api("/api/workspace")
      .then((v) => {
        if (live) setData(v);
      })
      .catch((e) => {
        if (live) setError(e);
      });
    return () => {
      live = false;
    };
  }, []);
  useEntrance(root, [!!data]);
  useEffect(() => {
    if (notice) {
      const id = setTimeout(() => setNotice(""), 3500);
      return () => clearTimeout(id);
    }
  }, [notice]);
  async function run(fn, message) {
    setBusy(true);
    setError(null);
    try {
      const result = await fn();
      setData(result);
      setCutoff(null);
      if (message) setNotice(message);
      return true;
    } catch (e) {
      setError(e);
      return false;
    } finally {
      setBusy(false);
    }
  }
  if (!data)
    return (
      <>
        <ErrorBanner error={error} />
        <Loading name="TraceWeaver" />
      </>
    );
  const tabs = ["Investigations", "Events", "Detection tuning", "Quarantine"];
  async function importFile(file) {
    if (
      await run(
        async () =>
          post("/api/import", {
            name: file.name,
            content: await file.text(),
            format,
            service,
            preserve_order: preserve,
          }),
        "A separate investigation was created from your log file.",
      )
    ) {
      setImportOpen(false);
      setSelected(null);
      setTab("Investigations");
    }
  }
  function classify(alert, status) {
    setVerdict({ alert, status });
    setNote(data.dispositions[alert.id]?.note || "");
  }
  return (
    <div className="trace-app" ref={root}>
      <header className="trace-header">
        <a className="trace-brand" href="/">
          <svg
            width="44"
            height="25"
            viewBox="0 0 44 25"
            fill="none"
            aria-hidden="true"
          >
            <path
              d="M2 17C9 5 16 5 23 12S35 20 42 10"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
            />
          </svg>
          <strong>TraceWeaver</strong>
        </a>
        <nav aria-label="Investigation sections">
          {tabs.map((t) => (
            <button
              key={t}
              className={tab === t ? "active" : ""}
              onClick={() => setTab(t)}
            >
              {t}
              {t === "Quarantine" && data.quarantine.length > 0 && (
                <span className="nav-count">{data.quarantine.length}</span>
              )}
            </button>
          ))}
        </nav>
        <button className="button" onClick={() => setImportOpen(true)}>
          <Upload size={16} />
          Import logs
        </button>
      </header>
      <main className="trace-main">
        <section className="intro" data-enter>
          <h1>Follow the signal.</h1>
          <p className="subheading">
            Reconstruct identity misuse across your logs.
          </p>
        </section>
        <ErrorBanner error={error} onDismiss={() => setError(null)} />
        <section
          className="trace-stats"
          aria-label="Current investigation statistics"
          data-enter
        >
          <label className="dataset-picker">
            <Database size={19} />
            <select
              aria-label="Investigation dataset"
              value={data.dataset.id}
              disabled={busy}
              onChange={(e) =>
                run(() => api("/api/workspace?dataset=" + e.target.value))
              }
            >
              {data.datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
            <ChevronDown size={13} />
          </label>
          <span>
            <strong>{data.health.accepted}</strong> indexed events
          </span>
          <span>
            <strong className="alert-number">{data.alerts.length}</strong>{" "}
            alerts
          </span>
          <span>
            <strong className="quarantine-number">
              {data.health.quarantined}
            </strong>{" "}
            quarantined
          </span>
          <span>
            <strong>{data.health.latest_by_source.length}</strong> sources
          </span>
          <a
            href={"/api/export?dataset=" + data.dataset.id}
            download
            className="stats-export"
            aria-label="Export investigation"
          >
            <Download size={17} />
          </a>
        </section>
        {tab === "Investigations" && (
          <>
            <ReplayTimeline events={data.events} onCutoff={setCutoff} />
            <Investigation
              data={data}
              selected={selected}
              onSelect={setSelected}
              cutoff={cutoff}
              onVerdict={classify}
              onRaw={setRaw}
            />
          </>
        )}
        {tab === "Events" && <Events data={data} onRaw={setRaw} />}
        {tab === "Quarantine" && <Quarantine data={data} />}{" "}
        {tab === "Detection tuning" && (
          <Tuning
            key={data.dataset.id}
            data={data}
            busy={busy}
            onSave={(config) =>
              run(
                () => post("/api/config", { dataset: data.dataset.id, config }),
                "Detection settings applied to the source events.",
              )
            }
          />
        )}
        <footer className="trace-footer">
          <span>Local investigation · {data.dataset.name}</span>
          <span>Event times shown in UTC</span>
          <span>
            {data.evaluation
              ? "Independent sample labels available"
              : "Accuracy metrics unavailable without labels"}
          </span>
        </footer>
      </main>
      <Modal
        open={importOpen}
        title="Import a log investigation"
        onClose={() => setImportOpen(false)}
      >
        <p>
          Each file opens a separate saved investigation. Your other
          investigations and triage decisions remain available.
        </p>
        <div className="form-grid" style={{ marginTop: 22 }}>
          <label className="field">
            Input format
            <select value={format} onChange={(e) => setFormat(e.target.value)}>
              <option value="canonical">Canonical JSON / NDJSON events</option>
              <option value="cloudtrail">CloudTrail management records</option>
            </select>
          </label>
          {format === "cloudtrail" && (
            <label className="field">
              Service context
              <input
                value={service}
                onChange={(e) => setService(e.target.value)}
              />
            </label>
          )}
          <label className="check-field">
            <input
              type="checkbox"
              checked={preserve}
              onChange={(e) => setPreserve(e.target.checked)}
            />
            Preserve arrival order and quarantine excessively late events
          </label>
          <FilePicker
            label={busy ? "Importing…" : "Choose log file"}
            onFile={importFile}
            accept=".json,.jsonl,.ndjson,.log,.txt"
            disabled={busy}
            className="button full"
          />
          <p className="import-detail">
            Up to 20,000 records / 8 MiB. CloudTrail supports ConsoleLogin,
            StopLogging, PutRolePolicy and AttachRolePolicy; storage byte counts
            require canonical access events.
          </p>
          <button
            className="text-button"
            onClick={() =>
              downloadJson("traceweaver-current-events.json", data.events)
            }
          >
            Download current events as an input example
          </button>
          <ErrorBanner error={error} />
        </div>
      </Modal>
      <Modal
        open={!!verdict}
        title={
          verdict?.status === "benign"
            ? "Record a benign verdict"
            : "Confirm an incident for investigation"
        }
        onClose={() => setVerdict(null)}
      >
        <p>{verdict?.alert.principal}</p>
        <label className="field" style={{ marginTop: 18 }}>
          Analyst reasoning
          <textarea
            aria-label="Analyst reasoning"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            maxLength="2000"
            placeholder="Explain the evidence behind this decision."
          />
        </label>
        <div className="form-actions">
          <button className="button secondary" onClick={() => setVerdict(null)}>
            Cancel
          </button>
          <button
            className="button"
            disabled={busy || !note.trim()}
            onClick={async () => {
              const v = verdict;
              if (
                await run(
                  () =>
                    post("/api/disposition", {
                      dataset: data.dataset.id,
                      alert_id: v.alert.id,
                      status: v.status,
                      note,
                      expected_version:
                        data.dispositions[v.alert.id]?.version || 0,
                    }),
                  "Analyst verdict saved.",
                )
              )
                setVerdict(null);
            }}
          >
            Save verdict
          </button>
        </div>
      </Modal>
      <Modal
        open={raw !== null}
        title="Original evidence"
        onClose={() => setRaw(null)}
        wide
      >
        <JsonView value={raw} />
      </Modal>
      {notice && (
        <div className="toast" role="status">
          {notice}
        </div>
      )}
    </div>
  );
}
