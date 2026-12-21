# TraceWeaver design

Near-black green with pale-green signal and timeline accents, monospaced evidence and an investigation queue.

## References

Product-site references selected from [GSAP Showcase](https://gsap.com/showcase/): [Autopilot](https://launch.joinautopilot.com/) for disciplined dark typography, signal emphasis and purposeful motion; [Butter](https://www.butter.video/) for confident light-product typography, space and clean controls. These informed an original operational app design.

## Implementation spec

- [Accepted full-screen concept](design/concept.png) and [extracted design spec](design/spec.json).
- Primary tokens: `--bg: #111714`, `--surface: #18201c`, `--text: #f0f2ec`, `--accent: #b3e68f`.
- Self-hosted Inter for interface text and IBM Plex Mono for evidence, times and hashes.
- React JavaScript modules own the app shell, feature views, native forms and local state. Backend responses supply operational values.
- Code-native SVG graphs and charts, with outlined icons and visible keyboard focus.
- Scoped GSAP motion with cleanup; reduced-motion support.
- Wide tables and graphs scroll within their region on small screens.

## Final comparison

See the [six-point fidelity ledger and copy diff](docs/QA.md), [desktop render](docs/screenshots/desktop.jpg) and [mobile render](docs/screenshots/mobile.jpg). Functional forms, actual source records, evidence timestamps and completed-workflow states intentionally take precedence over invented details in the generated concept.
