# Raildesk

A local schematic editor for real and imaginary railways. No account, external map tiles, font server, JavaScript build step, or network connection is needed after extraction. PDF export is built into the browser editor. The February 2000 reference is a visual grammar, not a tracing: all Strathclyde geometry, colours and type settings here are original.

## On a Mac

Extract the ZIP, open Terminal in the extracted folder containing `railmap.py`, and run:

```sh
conda env create -f environment.yml
conda activate raildesk
python railmap.py edit
```

An existing Python 3.10+ environment works too. The server binds to a random port on 127.0.0.1 and opens your default browser. If a browser does not open, visit the address printed in Terminal. Stop the server with Ctrl-C.

## Three ways to draw

1. **Quick:** Open the curated Strathclyde sheet, or choose **New custom network**, clear its station CSV, and enter a route such as `Harbour | #047d81 | open : Pier > Market > Museum`. Repeat a name on a second row to share it. Empty CSV means infer station records; a nonempty CSV is strict and catches misspelled IDs.
2. **Guided:** Click a map symbol or choose it from the station selector. Drag to move; the amber dot previews a snapped position. Near horizontal, vertical and diagonal alignments with adjacent stations attract the pointer. Shift suppresses alignment suggestions; arrow keys nudge five units when focus is outside a form control. Choose a printed name, ring/arrow/tick and preferred label side. Save project JSON before closing. The editor keeps up to 25 undo states during the session, not a browser-local database.
3. **Files first:** The **Source text** tab exposes populated station CSV, route sections and interchange links. **Download source files** returns all three plus metadata. The CLI works on exactly these files:

```sh
python railmap.py unpack web/strathclyde.json my-network
# Edit my-network/stations.csv, routes.txt, links.txt, metadata.json
python railmap.py build my-network revised.json
python railmap.py edit revised.json
```

Replace the text in the source pane to paste CSV or an entire route list. Use **Apply source text** before exporting it. With lat/lon and no x/y, a local equirectangular projection seeds positions. Without either, the compiler uses a simple branch layout; it is a starting point, not a whole-network optimizer. Unpack/rebuild preserves pinned schematic coordinates.

## Symbols are data

- **Stable ID, optional display name.** Station records are also used for individual boarding groups (ports), future endpoints and continuation arrows. A blank port name is useful in a labelled complex. Strathclyde uses local mnemonic IDs, not CRS codes; real CRS or other identifiers can be used in a new project.
- **Routes:** `id | printed family | #rrggbb | open : station-id > station-id`. The shorter form omits the separate ID. Add rows for branches and repeat the same ID at both ends of a loop. A section is not a promise of through running between all branch pairs.
- **Shared track:** Identical adjacent ID pairs bundle automatically into separate coloured strokes. On a shared bundle, an ordinary tick marks the adjacent calling lanes; prefix a station with `~` if that family passes through without a depicted call. This records the editorial stopping pattern, not a guarantee of platform assignment on the day. At junctions use an explicit ring rather than a tick. The glyph engine assumes locally contiguous parallel lanes; inspect complicated splits.
- **Interchange complex:** Make a separate port ID for each group that needs its own ring, place it on its own route, and write `west-port > middle-port | internal`. Add further links, including a third or fourth port, without merging those ports or connecting every pair. Internal links are black-cased white connectors. Use `walk` for a different station reached on foot. A coincident crossing does not create a transfer.
- **Status:** `open` is solid; `limited` is broken in the family colour; `proposal` is dotted and switchable. Split a route into separate rows at a status boundary and state the actual restriction or source in metadata. An arrow endpoint is a continuation, not a station or a claim that every service runs through.
- **Fictional practice sheet:** Select **Junction study**. Garden is a shared stop, Exchange is a three-port interchange, and Dunes is a weekends-only branch. Move the middle port and inspect the linked rings before attempting a large London-style complex.

## Output

**Export PDF** produces a vector A3 landscape map, then source/edition notes where supplied. **SVG** produces the map artwork. **Save project** saves the editable JSON; graphic exports do not replace the source. Zoom changes the working view, not the print scale. If desired, render headlessly using the same browser renderer:

```sh
python -m pip install playwright
python -m playwright install chromium
python railmap.py render revised.json revised.pdf
python railmap.py render revised.json revised.svg --no-proposals
```

## Strathclyde edition and limits

The starter covers principal local corridors to their termini and uses arrows for selected longer-distance continuations. It is an editorial regional overview as at 9 December 2026, not a complete trip timetable, a platform plan, an accessibility guide, or a full audit of every stopping pattern. No speculative Clyde Metro stations or alignment are asserted. See **Notes**, the PDF's second sheet and the URLs in the JSON. The official proposal is optional; the timetable changes are dated notes rather than false new lines. A network without coordinates or a timetable is fully supported. Automatic national timetable ingestion, global lane-order optimization and routable pedestrian station interiors are not implemented.

The design-critical checks are the shared tick at Garden, the three Exchange rings, the high/low-level groups in Glasgow, the coastal limited-service segment, and the difference between the Paisley proposal and an operating branch. Verify the operating timetable and station-level detail anew before using any edition as passenger information. For very long labels or a dense bespoke layout, zoom in and set label sides or move stations before printing.

## Implementation

Python standard library: local server, CSV/text import/export, optional headless command. Vanilla JS: station editing, geometry, SVG, PDF and local downloads. Libraries and their notices are bundled in `web/vendor/`. Authoring source for the preset: `build_starter.py`; regeneration is not needed to use it.

## Beck-style geometry (bend points)

- Every track segment is drawn horizontal, vertical or at 45°; each route is one continuous stroke with radiused corners (no mitred zig-zags).
- Bend points are hidden nodes (`kind` = `via`, empty name). In `build_starter.py` write `+x,y` inside a section; stations between two anchors are spaced evenly along the straight segment, and a non-octilinear segment raises an error.
- In the editor, bend points are invisible drag handles on corners.
- Parallel lines keep their relative order through junctions, so bundles do not twist.
- Clyde Metro proposals use a hollow (cased) line: SPT Option C corridors and "places to connect", not designed stations.
