# TraceWeaver application design

The selected reference is `concept.png`, at 1536 by 1024. Source styles were reviewed in the GSAP showcase: Autopilot's dark product typography and data surfaces, and Butter's clean light product framing. The application is an independent tool.

Palette: #111714, #18201C, #F0F2EC, #B3E68F, #EC877C. The background tone is locked to the first color. Typography uses a locally bundled sans-serif family with deliberate control sizes. Monospace is reserved for evidence identifiers and raw data. Panel corners are 6–10px, with thin separators and no decorative glow. Icons use a consistent 2px outline style. Motion is limited to view entry, graph path changes, timeline playback and state transitions; reduced-motion preferences disable nonessential movement.

The shell, tables, graph/timeline, inspector, import dialog, error state and empty state are separate components. Navigation selects real work areas. Uploaded files stay in the local application workspace and are parsed by the backend. All controls have keyboard focus styles and real results.

Required semantic corrections to the image: graph topology, complete node sets, record attributes, source dates, file counts, hashes, and computed metrics are taken from the actual data. EvidenceAtlas's supplier relationships refer to the payments service, rather than claiming a logging assertion is itself a supplier. Added authentication/import/edit dialogs are required product workflows. The comparison ledger is completed after browser verification.
