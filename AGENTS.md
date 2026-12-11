# AGENTS.md — Raildesk Development & Beck Cartography Guide

Guidelines and lessons learned for working on **Raildesk** (`web/map.js`, `web/schema.js`, `railmap.py`, `macos/RaildeskApp.swift`) and curated network examples (`build_starter.py`, `build_tyne_wear_tees.py`).

---

## 1. Architecture, Build & Verification Workflow

- **Authoritative sources**: Edit the Python network builders (`build_starter.py`, `build_tyne_wear_tees.py`) rather than hand-editing generated `web/*.json` or `examples/*/` files. Running the builders compiles and validates the JSON and unpacks `stations.csv`, `routes.txt`, `links.txt`, and `metadata.json` into `examples/`.
- **Shared engine**: `web/map.js` (SVG renderer) and `web/schema.js` (validator/CSV compiler/octilinear snapper) run identically in the browser, Node.js (`test_web.js`), and macOS `WKWebView`.
- **Fast automated tests**:
  ```sh
  make test
  # runs build_starter.py, build_tyne_wear_tees.py, python3 -m unittest test_railmap.py, node test_web.js
  ```
- **Full macOS app & reference PDF build**:
  ```sh
  ./scripts/build_macos.sh
  ```
  Note: On macOS, `swiftc` module caching and headless `WKWebView` PDF export require running outside a restricted terminal sandbox, and `sips -s format png` cannot rasterize raw `.svg` files directly—render `.pdf` first (`./scripts/build_macos.sh` or `railmap.py render`), then rasterize `reference/*.pdf` to PNG with `sips` and inspect the rendered image visually. Every layout edit should be visually checked for label collisions and tick orientation.
- **Adding a new preset**: Register new networks in `web/index.html` (`#preset`), `web/app.js` (`loadPreset` + `menuAction`), `macos/RaildeskApp.swift` (`sendMenuAction` + File menu), `Makefile`, `scripts/build_macos.sh`, `test_railmap.py`, and `test_web.js`.

---

## 2. General 2000s Beck-Style Rules (Package-Wide)

These rules apply to `web/map.js` and **every** schematic network:

1. **Strict octilinearity & fillet clearance**:
   - Every edge between consecutive stops/bends must be strictly `0°`, `45°`, or `90°`.
   - Keep `>= 30–35` schematic units between consecutive non-collinear corners so `cornerRadius = 25` fillets never collapse into `< 4.5`-unit micro-kinks (`assertNoMicroKinks` in `test_web.js`).
2. **Same-edge parity on shared corridors**:
   - Whenever multiple routes share a physical corridor, **every** route on that corridor must list the same intermediate station IDs (prefixing non-stopping calls with `~passthrough`). Omitting an intermediate stop creates a separate unbundled edge that crosses the parallel tracks.
3. **Zero-twist, kink-free parallel bundles (`web/map.js`)**:
   - `bfsSeeds` must only propagate across edges sharing `> 1` line (`shared.length > 1`) and must sort shared lines within their occupied slots (`desiredShared`) rather than relying only on `reverse()`, which cannot fix 2-element middle/outer swaps in 3+ line bundles.
   - Straight-line trunk alignment (`e.shift`) must iterate to convergence along straight corridors so narrower trunks (`k=1`, `k=2`) keep exact centerline alignment when branches join or leave.
4. **Directional & wye junctions (no ambiguous 90° T-junctions)**:
   - Unidirectional branches must peel off or sweep in at **45°** showing the true direction of through-running movement.
   - True two-way / triangular junctions must be drawn as explicit **wye junctions** (45° chords), using `status = "limited"` (**piped/chequered**) when one direction is rare, Sunday-only, or diversionary.
   - Never depict ungrounded chords that dead-end mid-map; every terminating line must end at a clear station/`O` interchange/terminus or continuation arrow.
5. **Uniform-size `O`-interchange symbols & multi-port complexes**:
   - Every `O` ring across a map must have the **exact same standard diameter** (`rInner = R * 0.72`, `rOuter = rInner + 2.75 * scale`). Never scale circle radii with bundle size.
   - Single-node stations spanning 2+ parallel lanes render as a standard-thickness rounded stadium capsule across the bundle.
   - Multi-port interchanges (`internal` links) support 2-port `O–O`, 3-port straight `O–O–O`, or 3-port triangle complexes using uniform `O` ports.
   - **Semi-termini**: When a regular full-colour service terminates where a lower-frequency through service continues, use a **double `O–O`** (solid line ending at the main `O`, piped/dashed `limited` through-service passing via the linked `O`).
   - **Walk links (`walk`)**: Both ends of an out-of-station walk must be named and placed clear of unrelated crossing tracks.
6. **Ticks & continuation arrows (`web/map.js`)**:
   - Stations placed on rounded 45°/90° bends anchor their ticks to the quadratic Bezier curve midpoint `M` with perpendicular normal `N` (`cornerPts`), never to the unfilleted vertex.
   - On multi-track bundles where only one line calls, keep both the tick and its station label on the calling line's outer side so ticks never cross non-stopping tracks.
   - Multi-track `arrow` termini draw one compact per-lane chevron in each terminating line's colour rather than one oversized arrowhead.

---

## 3. Example-Specific Conventions

### Strathclyde ([build_starter.py](file:///Users/johnlawson/Documents/GitHub/raildesk-beck/build_starter.py))
- Regional ScotRail corridors, Glasgow Subway circle, and indicative Option C Clyde Metro (`proposal`).
- Directional 45° sweeps applied at Dalreoch, Bellgrove/Springburn, Whifflet, Greenfaulds, Mount Florida, Newton, Cathcart, Hamilton Central (Airbles), Kilwinning, Ardrossan South Beach, Paisley Canal, and piped Barassie–Kilmarnock.

### Tyne-Wear-Tees ([build_tyne_wear_tees.py](file:///Users/johnlawson/Documents/GitHub/raildesk-beck/build_tyne_wear_tees.py))
- **Negotiable limits**: `Berwick and Edinburgh`, `Carlisle`, `York and London`, `Saltburn`, and `Whitby†`.
- **Real-world service geography**:
  - `DC` (`Durham Coast & Tyne Valley`): extends west from `Newcastle` along the Tyne Valley (`open` through `Hexham`, `limited` piped beyond `Hexham` to `Carlisle` alongside `TV`) and terminates south at **`Nunthorpe`** (`O–O` semi-terminus).
  - `EW` (`Esk Valley · Whitby & Sun Newcastle`, `limited` piped): runs through the linked lower `O` of `Nunthorpe` to `Whitby†` and extends north along the Durham Coast on Sundays to `Newcastle`.
  - `GC` (`Grand Central`): `Sunderland` → `Seaham` → `Hartlepool` → `Eaglescliffe` → `Northallerton` → `York and London`.
  - `SD` (`Hartlepool – Darlington (Sundays)`, `limited` piped): `Hartlepool` → `Stockton` → `Eaglescliffe` → `Darlington`.
  - `ST` (`Stillington · ECML Diversion`, `limited` piped ECML red): merges directly onto the ECML at `+1320,1130` south of `Durham` via `~Stockton`–`~Eaglescliffe`–`~Yarm`–`Northallerton` with **no Ferryhill station or ring**.
  - `NL` (`Northumberland Line`) to `Ashington` with `Northumberland Park` `O–O`; Tyne & Wear Metro `MG`/`MY` with `Manors` ↔ `Manors (Metro)` walk link; indicative proposed `WM` (`Washington Metro Loop`) and `LR` (`Leamside Line`).
- **Key Cartouche**: Open top-left corner (`x < 880, y < 580`) holds the boxed A3 legend cleanly above `Carlisle`–`Hexham`.
