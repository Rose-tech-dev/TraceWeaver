# Validation and design comparison

Verified 3 December 2026. This record concerns the delivered local application. Remote GitHub Actions execution and production deployment were not performed.

## Functional checks

Save and reload a verdict, change correlated/volume modes (4 to 9 alerts), replay actual events, export an input example and import it into a distinct saved dataset. The unlabeled import has no accuracy metrics.

30 Python tests; 3 JavaScript tests. Production JavaScript build passed. Clean startup, built asset serving, workspace availability, private-file blocking, invalid Host rejection and cross-origin write rejection passed in isolated local workspaces. Browser error/warning logs were empty during the exercised primary workflows.

## Visual method

The built-in browser was driven through CUA and its supported Playwright surface. Screenshots were captured with tab.screenshot({fullPage:true}) at a 1536 × 1024 viewport and a 390 × 844 mobile viewport; the initial 1280 × 720 layout was also inspected. Full-page images may be taller than the viewport, and scrollbar space can reduce the captured content width by 15 px. Temporary viewport overrides were reset.

The accepted [concept](../design/concept.png) and latest [desktop render](screenshots/desktop.jpg) were directly inspected with view_image in the same final QA pass. The [mobile render](screenshots/mobile.jpg) and measured document widths were checked as well.

## Fidelity ledger

| Comparison | Concept evidence | Implementation / fix or intentional difference |
|---|---|---|
| Copy and hierarchy | Follow the signal; Investigations, Events, Detection tuning, Quarantine; Import logs. | Matched; retained operational navigation and the event-volume / queue / evidence sequence. |
| Layout and spacing | One full-width histogram sits above a narrow investigation queue and wide event inspector. | Matched. The native-size capture retains the real, taller evidence inspector and its working verdict controls. |
| Typography and icons | Large regular-weight heading, monospaced evidence, pale green waveform mark. | Raised nav and evidence text sizes, replaced the generic multi-wave icon with the concept's single waveform motif. |
| Palette and assets | Near-black green background, low-contrast panel borders, green playback and selected-state accents. | Locked tokens and self-hosted fonts. Histogram bars and event rows come from the loaded dataset. |
| Functional data deviation | The image contains invented IPs, object names, byte values and alert timestamps. | Removed invented attributes. Actual source records supply timestamps and values, with raw-record inspection; the selected second alert and recorded verdict are real local state. |
| Responsive and motion | Phone navigation must expose every work area; replay must follow evidence time. | Fixed the nav flex basis so all four buttons occupy a second row. Replay moves through actual source timestamps and gates alert visibility. 390 px viewport has no page overflow. |

## Above-the-fold copy diff

The primary headline, supporting sentence and work-area labels match the design spec. Dynamic counts, source names, original control titles, event fields, timestamps, actor names, incident states and integrity results come from the backend. Extra import, inspection, authentication and edit controls are functional necessities recorded in design/spec.json. The ledger above identifies the data corrections and completed-workflow states that intentionally differ from the generated concept. No portfolio or marketing sections were added.

The implementation was visually verified for faithful use of the accepted layout and design system, with the explicit operational and data differences above. No material unrecorded visual mismatches remained in the reviewed primary workflows. The screenshots show synthetic QA state; test databases and operator credentials are excluded from the download.
