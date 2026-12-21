# TraceWeaver

**Reconstruct identity misuse from weak signals spread across identity and object-access logs, while retaining late evidence and analyst reasoning.**

An independent security analysis / detection engineering application. React JavaScript, GSAP, Python, SQLite. The interface is real React **JavaScript (JSX)**; its controls call the project's own backend.

![Running application](docs/screenshots/desktop.jpg)

## Open the app on Windows

1. Extract the complete project folder.
2. Double-click **Run-App.cmd**.
3. Keep the terminal open. The browser opens after the local server is ready. Press Ctrl+C in that terminal to stop it.

Python 3.12 or newer. The Windows launcher also detects an existing uv-managed Python installation. No Python packages need installing. Built web assets and local fonts are included. Node.js is needed for frontend development and rebuilds, but the Python and Go apps do not need Node.js to run the delivered interface.

The independent app runs at http://127.0.0.1:8412/. Data stays in this folder's **.workspace** directory. Each project can run by itself; it has no imports, server calls or account connection to the other projects.

Manual startup from this project folder:

```sh
python -m traceweaver.web --port 8412 --data .workspace
```

## Try the complete workflow

1. Import canonical JSON/NDJSON events or the supported CloudTrail management records. Every file opens an independent saved investigation.
2. Replay the source timeline, select an alert, and inspect the exact events that triggered it.
3. Save an analyst verdict with reasoning; reload to confirm it persists.
4. Change detection settings and replay. On the labeled sample, volume-only mode produces nine alerts; correlated mode produces four.
5. Inspect quarantined evidence and export the investigation. Uploaded, unlabeled logs display no invented accuracy scores.

## Engineering decisions

- Tenant-scoped event identity, transactional ingestion, deduplication and watermark handling protect replay correctness.
- A real GSAP playback moves through source event times; alerts appear when the required evidence exists.
- Separate SQLite datasets, revision-checked analyst decisions and independently supplied sample truth labels make tuning reproducible.

## Source and rebuilding

- JavaScript entry: [web/src/App.jsx](web/src/App.jsx).
- Feature modules: [web/src/features](web/src/features).
- Backend and model: [traceweaver/workspace.py](traceweaver/workspace.py), [traceweaver/engine.py](traceweaver/engine.py).
- Source schemas, examples, tests and the original CLI remain included.

```sh
npm ci
npm run build:web
python -m unittest discover -s tests -v
npm run test:web
```

For a Go backend rebuild, use `go build -trimpath -o bin/permitgraph.exe ./cmd/permitgraph` with Go 1.24 or newer. On macOS or Linux, rebuild PermitGraph for that OS and use the manual server command. The other manual startup commands are portable.

## Scope and deployment boundary

CloudTrail intake intentionally supports ConsoleLogin, StopLogging, PutRolePolicy and AttachRolePolicy. Object byte volumes require canonical access events. The sample evaluation exposes false alarms and blind spots; it is not a production detection benchmark.

The local servers bind to loopback and enforce same-origin writes, bounded request bodies, explicit JSON intake and a workspace header. PermitGraph, TraceWeaver and EvidenceAtlas are single-user tools for a trusted local machine; they do not authenticate other local OS users. This delivery is a working local application, not a public multi-user hosting configuration.

All supplied organizations, events, identities and services are synthetic. Existing evidence dates are deliberately visible. The default review time is pinned to the sample date; choose a current review time when assessing current records.

## Design and verification

Product-site references were selected from [GSAP Showcase](https://gsap.com/showcase/): [Autopilot](https://launch.joinautopilot.com/) and [Butter](https://www.butter.video/). The theme is implemented as a functional tool, with an original app design and reduced-motion support.

See [design/spec.json](design/spec.json), [DESIGN.md](DESIGN.md), [docs/INTERFACE.md](docs/INTERFACE.md), [docs/QA.md](docs/QA.md), [docs/CLI_REFERENCE.md](docs/CLI_REFERENCE.md) and [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).
