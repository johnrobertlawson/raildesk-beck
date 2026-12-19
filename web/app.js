// Interactive Raildesk editor controller (browser & native macOS WKWebView app).
'use strict';

const $ = id => document.getElementById(id);
const {
  cloneProject,
  validateProject,
  serializeFiles,
  parseProject,
  snapNetworkToOctilinear,
  makeJunctionStudy,
} = window.RailSchema;

const STORAGE_KEY = 'raildesk.autosave.v1';
const MAX_HISTORY = 40;

let P = null;
let selected = null;
let zoom = 1;
let historyStack = [];
let redoStack = [];
let drag = null;
let panDrag = null;
let spaceHeld = false;
let mode = 'map';
let dirty = false;
let highlightLine = null;
let selectedRouteIdx = 0;

function hasNativeBridge() {
  return Boolean(window.webkit?.messageHandlers?.raildesk);
}

function postNative(payload) {
  if (hasNativeBridge()) {
    window.webkit.messageHandlers.raildesk.postMessage(payload);
    return true;
  }
  return false;
}

function slugFilename() {
  return (P?.title || 'network')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '') || 'network';
}

function message(text) {
  $('status').textContent = text;
}

function setDirty(nextDirty) {
  dirty = Boolean(nextDirty);
  $('dirtyBadge').hidden = !dirty;
  postNative({ action: 'setDirty', dirty, title: P?.title || 'Raildesk' });
  if (P) {
    try {
      if (dirty) {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(P));
      } else {
        localStorage.removeItem(STORAGE_KEY);
      }
    } catch (_) {
      // Ignore storage quota / private browsing restrictions
    }
  }
}

function browserSaveAs(name, content, mimeType) {
  const blob = content instanceof Blob ? content : new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 15000);
}

function checkpoint() {
  if (!P) return;
  historyStack.push(cloneProject(P));
  if (historyStack.length > MAX_HISTORY) historyStack.shift();
  redoStack = [];
  setDirty(true);
}

function undoEdit() {
  if (!historyStack.length) return;
  redoStack.push(cloneProject(P));
  P = historyStack.pop();
  refresh();
  message('Undid edit.');
}

function redoEdit() {
  if (!redoStack.length) return;
  historyStack.push(cloneProject(P));
  P = redoStack.pop();
  refresh();
  message('Redid edit.');
}

function guard(fn) {
  return async (...args) => {
    try {
      return await fn(...args);
    } catch (err) {
      message('Could not complete: ' + err.message);
      console.error(err);
    }
  };
}

function currentRenderOptions(forExport = false) {
  return {
    proposals: $('proposed').checked,
    water: $('waterToggle').checked,
    showVias: forExport ? false : $('viasToggle').checked,
    selectedId: forExport ? null : selected,
    highlightLine: forExport ? null : highlightLine,
  };
}

function exportSVGString() {
  return makeMap(P, currentRenderOptions(true));
}

function syncSourcePane() {
  if (!P) return;
  const f = serializeFiles(P);
  $('routeText').value = f.routes;
  $('csvText').value = f.csv;
  $('linkText').value = f.links;
  $('titleText').value = P.title;
  $('subtitleText').value = P.subtitle || '';
}

function syncBuilderPane() {
  if (!P) return;
  const lineEntries = Object.entries(P.lines);
  $('bRouteLine').replaceChildren(
    ...lineEntries.map(([lid, l]) => new Option(`${lid} · ${l.name}`, lid))
  );

  $('bRouteSelect').replaceChildren(
    ...P.routes.map((r, idx) => {
      const first = P.stations[r.stops[0]]?.name || r.stops[0];
      const last = P.stations[r.stops.at(-1)]?.name || r.stops.at(-1);
      return new Option(`${idx + 1}. [${r.line}] ${first} → ${last} (${r.status || 'open'})`, String(idx));
    })
  );
  if (selectedRouteIdx >= P.routes.length) selectedRouteIdx = Math.max(0, P.routes.length - 1);
  $('bRouteSelect').value = String(selectedRouteIdx);
  loadBuilderRoute(selectedRouteIdx);

  const stationOpts = Object.values(P.stations)
    .filter(s => s.kind !== 'via')
    .sort((a, b) => (a.name || a.id).localeCompare(b.name || b.id));
  $('bLinkA').replaceChildren(...stationOpts.map(s => new Option(`${s.name || '(port)'} [${s.id}]`, s.id)));
  $('bLinkB').replaceChildren(...stationOpts.map(s => new Option(`${s.name || '(port)'} [${s.id}]`, s.id)));

  const linksContainer = $('bLinksList');
  linksContainer.innerHTML = '';
  (P.links || []).forEach(([a, b, kind], idx) => {
    const row = document.createElement('div');
    row.className = 'link-item';
    const label = document.createElement('span');
    label.textContent = `${a} ↔ ${b} (${kind})`;
    const delBtn = document.createElement('button');
    delBtn.className = 'danger';
    delBtn.textContent = '×';
    delBtn.title = 'Remove link';
    delBtn.onclick = () => {
      checkpoint();
      P.links.splice(idx, 1);
      refresh();
      message('Removed interchange link.');
    };
    row.append(label, delBtn);
    linksContainer.append(row);
  });
}

function loadBuilderRoute(idx) {
  const r = P?.routes?.[idx];
  if (!r) return;
  selectedRouteIdx = idx;
  $('bRouteLine').value = r.line;
  $('bRouteStatus').value = r.status || 'open';
  $('bRouteStops').value = r.stops.map(k => (r.skip?.includes(k) ? '~' : '') + k).join(' > ');
  const line = P.lines[r.line];
  if (line) {
    $('bLineId').value = r.line;
    $('bLineName').value = line.name;
    $('bLineColor').value = line.color;
  }
}

function switchPane(nextMode) {
  mode = nextMode;
  for (const key of ['map', 'builder', 'data', 'note']) {
    $(key + 'Pane').hidden = key !== nextMode;
    $(key + 'tab').setAttribute('aria-pressed', String(key === nextMode));
  }
  if (nextMode === 'data') syncSourcePane();
  if (nextMode === 'builder') syncBuilderPane();
}

function inspectStation() {
  if (!P || !selected || !P.stations[selected]) return;
  const s = P.stations[selected];
  if ([...$('station').options].some(o => o.value === selected)) {
    $('station').value = selected;
  }
  $('sname').value = s.name;
  $('kind').value = s.kind || 'auto';
  $('lab').value = s.label || 'auto';
  $('slimited').checked = Boolean(s.limited);
  const badges = new Set(s.badges || []);
  document.querySelectorAll('.sbadge').forEach(cb => {
    cb.checked = badges.has(cb.value);
  });
  $('deleteNode').hidden = s.kind !== 'via';
}

function populateStationDropdown() {
  if (!P) return;
  const query = ($('stationSearch').value || '').trim().toLowerCase();
  const includeVias = $('viasToggle').checked || P.stations[selected]?.kind === 'via';
  let list = Object.values(P.stations).filter(s => includeVias || s.kind !== 'via');
  if (query) {
    list = list.filter(
      s => (s.name || '').toLowerCase().includes(query) || s.id.toLowerCase().includes(query)
    );
  }
  list.sort((a, b) => (a.name || a.id).localeCompare(b.name || b.id));
  $('station').replaceChildren(
    ...list.map(s => {
      const tag = s.kind === 'via' ? ` [bend ${s.x},${s.y}]` : s.name ? '' : ` [${s.id}]`;
      return new Option((s.name || s.id) + tag, s.id);
    })
  );
  if (selected && P.stations[selected] && list.some(s => s.id === selected)) {
    $('station').value = selected;
  }
}

function draw() {
  if (!P) return;
  const paper = $('paper');
  paper.innerHTML = makeMap(P, currentRenderOptions(false));
  paper.style.width = (zoom * 100).toFixed(1) + '%';
  $('zoomReadout').textContent = Math.round(zoom * 100) + '%';
  $('sheetTitle').textContent = P.title;

  const soloEl = $('soloIndicator');
  if (highlightLine && P.lines[highlightLine]) {
    soloEl.hidden = false;
    soloEl.textContent = `Solo: ${P.lines[highlightLine].name} ×`;
  } else {
    soloEl.hidden = true;
  }

  const realStations = Object.values(P.stations).filter(s => s.kind !== 'via').length;
  const bendCount = Object.values(P.stations).filter(s => s.kind === 'via').length;
  $('meta').textContent = `${realStations} stations/ports · ${bendCount} bends · ${Object.keys(P.lines).length} line families`;
  $('undo').disabled = !historyStack.length;
  $('redo').disabled = !redoStack.length;
  inspectStation();
}

function refresh() {
  if (!P) return;
  const nonVias = Object.values(P.stations)
    .filter(s => s.kind !== 'via')
    .sort((a, b) => (a.name || a.id).localeCompare(b.name || b.id));
  if (!selected || !P.stations[selected]) {
    selected = P.stations['partick'] ? 'partick' : nonVias[0]?.id || Object.keys(P.stations)[0];
  }

  populateStationDropdown();

  const famContainer = $('families');
  famContainer.innerHTML = '';
  for (const [lid, line] of Object.entries(P.lines)) {
    const item = document.createElement('div');
    item.className = 'family-item' + (highlightLine === lid ? ' active' : '');
    const sw = document.createElement('i');
    sw.className = 'sw';
    sw.style.background = /^#[a-f0-9]{6}$/i.test(line.color) ? line.color : '#888';
    const label = document.createElement('span');
    label.textContent = line.name;
    item.append(sw, label);
    item.onclick = () => {
      highlightLine = highlightLine === lid ? null : lid;
      refresh();
      message(highlightLine ? `Highlighting ${line.name}. Click again to show all.` : 'Showing all line families.');
    };
    famContainer.append(item);
  }

  const notesHtml =
    (P.notes || []).map(n => `<p>${esc(n)}</p>`).join('') +
    (P.sources || [])
      .filter(s => /^https?:\/\//i.test(s[1]))
      .map(s => `<p><a target="_blank" rel="noopener" href="${esc(s[1])}">${esc(s[0])}</a></p>`)
      .join('');
  $('notes').innerHTML = notesHtml || '<p>No editorial notes attached to this project.</p>';

  draw();
  syncSourcePane();
  if (mode === 'builder') syncBuilderPane();
}

async function loadPreset(id) {
  let proj;
  if (id === 'greater-manchester') {
    const resp = await fetch('greater-manchester.json');
    if (!resp.ok) throw new Error('Could not load greater-manchester.json');
    proj = await resp.json();
  } else if (id === 'strathclyde') {
    const resp = await fetch('strathclyde.json');
    if (!resp.ok) throw new Error('Could not load strathclyde.json');
    proj = await resp.json();
  } else if (id === 'tyne-wear-tees') {
    const resp = await fetch('tyne-wear-tees.json');
    if (!resp.ok) throw new Error('Could not load tyne-wear-tees.json');
    proj = await resp.json();
  } else if (id === 'tyne-wear-tees-2050') {
    const resp = await fetch('tyne-wear-tees-2050.json');
    if (!resp.ok) throw new Error('Could not load tyne-wear-tees-2050.json');
    proj = await resp.json();
  } else if (id === 'okc-norman-past') {
    const resp = await fetch('okc-norman-past.json');
    if (!resp.ok) throw new Error('Could not load okc-norman-past.json');
    proj = await resp.json();
  } else if (id === 'okc-norman') {
    const resp = await fetch('okc-norman.json');
    if (!resp.ok) throw new Error('Could not load okc-norman.json');
    proj = await resp.json();
  } else if (id === 'okc-norman-2060') {
    const resp = await fetch('okc-norman-2060.json');
    if (!resp.ok) throw new Error('Could not load okc-norman-2060.json');
    proj = await resp.json();
  } else if (id === 'junction') {
    proj = makeJunctionStudy();
  } else {
    proj = parseProject('My railway', '', 'Blue | #15659b | open : First stop > Junction > Terminus', '');
  }

  if (P) checkpoint();
  P = validateProject(proj);
  highlightLine = null;
  selected =
    id === 'greater-manchester' && P.stations['manchester-piccadilly']
      ? 'manchester-piccadilly'
      : id === 'strathclyde' && P.stations['partick']
      ? 'partick'
      : (id === 'tyne-wear-tees' || id === 'tyne-wear-tees-2050') && P.stations['newcastle']
      ? 'newcastle'
      : (id === 'okc-norman' || id === 'okc-norman-2060') && P.stations['santa-fe-depot']
      ? 'santa-fe-depot'
      : id === 'okc-norman-past' && P.stations['okc-santa-fe-depot']
      ? 'okc-santa-fe-depot'
      : null;
  if ($('preset') && [...$('preset').options].some(o => o.value === id)) {
    $('preset').value = id;
  }
  zoom = 1;
  $('proposed').checked = true;
  $('waterToggle').checked = true;
  refresh();
  switchPane(id === 'blank' ? 'data' : 'map');
  if (!historyStack.length) setDirty(false);
  message('Loaded ' + P.title + '.');
}

function changeZoom(nextZoom, focalClientX = null, focalClientY = null) {
  const stage = $('stage');
  const prevZoom = zoom;
  zoom = Math.max(0.45, Math.min(6.0, nextZoom));
  if (Math.abs(zoom - prevZoom) < 0.001) return;

  const box = stage.getBoundingClientRect();
  const cx = focalClientX != null ? focalClientX - box.left : box.width / 2;
  const cy = focalClientY != null ? focalClientY - box.top : box.height / 2;
  const contentX = stage.scrollLeft + cx;
  const contentY = stage.scrollTop + cy;
  const ratio = zoom / prevZoom;

  $('paper').style.width = (zoom * 100).toFixed(1) + '%';
  $('zoomReadout').textContent = Math.round(zoom * 100) + '%';
  stage.scrollLeft = contentX * ratio - cx;
  stage.scrollTop = contentY * ratio - cy;
}

// Convert pointer clientX/Y into #drawing schematic coordinates
function clientToDrawingCoords(clientX, clientY) {
  const drawing = $('drawing');
  if (!drawing) return null;
  const ctm = drawing.getScreenCTM();
  if (!ctm) return null;
  const pt = new DOMPoint(clientX, clientY).matrixTransform(ctm.inverse());
  return [pt.x, pt.y];
}

function snapDrag(e) {
  const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(drag.m);
  const x = drag.x + p.x - drag.pt.x;
  const y = drag.y + p.y - drag.pt.y;
  let best = 12;
  let bx = Math.round(x / 5) * 5;
  let by = Math.round(y / 5) * 5;

  if (!e.shiftKey) {
    for (const r of P.routes) {
      r.stops.forEach((id, idx) => {
        if (id !== drag.id) return;
        for (const j of [idx - 1, idx + 1]) {
          const neighbor = P.stations[r.stops[j]];
          if (!neighbor) return;
          const dx = x - neighbor.x;
          const dy = y - neighbor.y;
          for (const [vx, vy] of [
            [1, 0],
            [0, 1],
            [Math.SQRT1_2, Math.SQRT1_2],
            [Math.SQRT1_2, -Math.SQRT1_2],
          ]) {
            const t = dx * vx + dy * vy;
            const qx = neighbor.x + t * vx;
            const qy = neighbor.y + t * vy;
            const dist = Math.hypot(x - qx, y - qy);
            if (dist < best && Math.abs(t) > 15) {
              best = dist;
              bx = Math.round(qx);
              by = Math.round(qy);
            }
          }
        }
      });
    }
  }
  return [bx, by];
}

function removeBendPoint(viaId) {
  const s = P?.stations?.[viaId];
  if (!s || s.kind !== 'via') return false;
  checkpoint();
  for (const r of P.routes) {
    r.stops = r.stops.filter(id => id !== viaId);
    r.skip = (r.skip || []).filter(id => id !== viaId);
  }
  // Keep valid route invariant (>= 2 stops)
  P.routes = P.routes.filter(r => r.stops.length >= 2);
  delete P.stations[viaId];
  selected = null;
  refresh();
  message('Removed bend point.');
  return true;
}

function pointToSegmentDist(px, py, ax, ay, bx, by) {
  const dx = bx - ax;
  const dy = by - ay;
  const len2 = dx * dx + dy * dy;
  if (len2 < 1) return Math.hypot(px - ax, py - ay);
  const t = Math.max(0.08, Math.min(0.92, ((px - ax) * dx + (py - ay) * dy) / len2));
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

function insertBendAtClientPoint(clientX, clientY) {
  const coords = clientToDrawingCoords(clientX, clientY);
  if (!coords) return;
  const [mx, my] = coords;

  let bestEdge = null;
  let bestDist = 26;
  const showProps = $('proposed').checked;

  for (const r of P.routes) {
    if (!showProps && r.status === 'proposal') continue;
    for (let i = 1; i < r.stops.length; i++) {
      const a = r.stops[i - 1];
      const b = r.stops[i];
      if (a === b) continue;
      const sa = P.stations[a];
      const sb = P.stations[b];
      // Check against the actual 2-part octilinear polyline between sa and sb
      const segPts = octilinearSeg([sa.x, sa.y], [sb.x, sb.y]);
      for (let k = 1; k < segPts.length; k++) {
        const d = pointToSegmentDist(mx, my, segPts[k - 1][0], segPts[k - 1][1], segPts[k][0], segPts[k][1]);
        if (d < bestDist) {
          bestDist = d;
          bestEdge = [a, b];
        }
      }
    }
  }

  if (!bestEdge) return;
  const [edgeA, edgeB] = bestEdge;
  const bx = Math.round(mx / 5) * 5;
  const by = Math.round(my / 5) * 5;
  let newId = `bend-${bx}-${by}`;
  let suffix = 2;
  while (P.stations[newId]) {
    newId = `bend-${bx}-${by}-${suffix++}`;
  }

  checkpoint();
  P.stations[newId] = { id: newId, name: '', kind: 'via', label: 'auto', x: bx, y: by };

  // Insert into every parallel route sharing edgeA <-> edgeB so bundles bend together
  for (const r of P.routes) {
    const nextStops = [r.stops[0]];
    for (let i = 1; i < r.stops.length; i++) {
      const prev = r.stops[i - 1];
      const curr = r.stops[i];
      if ((prev === edgeA && curr === edgeB) || (prev === edgeB && curr === edgeA)) {
        nextStops.push(newId);
      }
      nextStops.push(curr);
    }
    r.stops = nextStops;
  }

  $('viasToggle').checked = true;
  selected = newId;
  refresh();
  message(`Inserted bend point at (${bx}, ${by}). Drag to reshape track, or press Delete to remove.`);
}

// Single-page vector A3 landscape PDF export (browser jsPDF fallback & programmatic headless export)
async function exportPDF(download = true) {
  if (download && postNative({ action: 'exportPDF', filename: slugFilename() + '.pdf' })) {
    message('Opening macOS PDF export panel…');
    return null;
  }

  // Render clean export SVG offscreen so editor halos / bend handles are excluded
  const holder = document.createElement('div');
  holder.style.position = 'fixed';
  holder.style.left = '-99999px';
  holder.style.top = '0';
  holder.innerHTML = exportSVGString();
  document.body.appendChild(holder);

  try {
    const elem = holder.querySelector('svg');
    const [, , w, h] = elem.getAttribute('viewBox').split(' ').map(Number);
    const isPortrait = h > w;
    const pageW = isPortrait ? 297 : Math.min(420, Math.max(297, 297 * (w / h)));
    const pageH = isPortrait ? Math.min(420, Math.max(297, 297 * (h / w))) : 297;
    const pdf = new jspdf.jsPDF({
      orientation: pageW >= pageH ? 'landscape' : 'portrait',
      unit: 'mm',
      format: [pageW, pageH],
      compress: true,
    });
    const scale = Math.min((pageW - 10) / w, (pageH - 8) / h);
    pdf.setProperties({
      title: P.title,
      author: 'Raildesk',
      subject: P.subtitle || 'Beck schematic diagram',
      creator: 'Raildesk Schematic Editor',
    });
    await pdf.svg(elem, {
      x: (pageW - w * scale) / 2,
      y: (pageH - h * scale) / 2,
      width: w * scale,
      height: h * scale,
    });

    if (download) {
      pdf.save(slugFilename() + '.pdf');
    }
    return pdf.output('arraybuffer');
  } finally {
    holder.remove();
  }
}

async function saveProjectJSON(saveAs = false) {
  const payload = JSON.stringify(P, null, 2) + '\n';
  if (postNative({ action: saveAs ? 'saveJSONAs' : 'saveJSON', filename: slugFilename() + '.json', content: payload })) {
    return;
  }
  browserSaveAs(slugFilename() + '.json', payload, 'application/json');
  setDirty(false);
  message('Project JSON saved.');
}

function exportSVGFile() {
  const svg = exportSVGString();
  if (postNative({ action: 'saveSVG', filename: slugFilename() + '.svg', content: svg })) {
    return;
  }
  browserSaveAs(slugFilename() + '.svg', svg, 'image/svg+xml');
  message('Clean vector SVG exported.');
}

async function exportSourceZip() {
  const zip = new JSZip();
  const f = serializeFiles(P);
  zip.file('stations.csv', f.csv + '\n');
  zip.file('routes.txt', f.routes + '\n');
  zip.file('links.txt', f.links + '\n');
  const { stations, lines, routes, links, ...meta } = P;
  zip.file('metadata.json', JSON.stringify(meta, null, 2) + '\n');

  if (hasNativeBridge()) {
    const b64 = await zip.generateAsync({ type: 'base64' });
    postNative({ action: 'saveZIP', filename: slugFilename() + '-sources.zip', base64: b64 });
    return;
  }
  const blob = await zip.generateAsync({ type: 'blob' });
  browserSaveAs(slugFilename() + '-sources.zip', blob, 'application/zip');
  message('Editable source ZIP exported.');
}

// Wire UI event handlers
for (const key of ['map', 'builder', 'data', 'note']) {
  $(key + 'tab').onclick = () => switchPane(key);
}

$('lab').replaceChildren(...['auto', 'NE', 'SE', 'NW', 'SW', 'E', 'W', 'N', 'S'].map(s => new Option(s, s)));
$('preset').onchange = guard(() => loadPreset($('preset').value));
$('stationSearch').oninput = () => populateStationDropdown();

$('station').onchange = () => {
  selected = $('station').value;
  draw();
  const g = [...$('paper').querySelectorAll('g[data-station]')].find(v => v.dataset.station === selected);
  if (!g) {
    message('This station is currently hidden by the proposals toggle.');
    return;
  }
  changeZoom(Math.max(zoom, 1.8));
  const rect = g.getBoundingClientRect();
  const box = $('stage').getBoundingClientRect();
  $('stage').scrollBy(
    rect.left + rect.width / 2 - box.left - box.width / 2,
    rect.top + rect.height / 2 - box.top - box.height / 2
  );
  message('Selected ' + (P.stations[selected].name || selected) + '.');
};

$('apply').onclick = guard(() => {
  if (!selected || !P.stations[selected]) return;
  checkpoint();
  const badges = [...document.querySelectorAll('.sbadge:checked')].map(cb => cb.value);
  const st = P.stations[selected];
  st.name = $('sname').value;
  st.kind = $('kind').value;
  st.label = $('lab').value;
  if ($('slimited').checked) st.limited = true;
  else delete st.limited;
  if (badges.length) st.badges = badges;
  else delete st.badges;
  refresh();
  message('Updated ' + (st.name || st.id) + '.');
});

$('deleteNode').onclick = () => {
  if (selected) removeBendPoint(selected);
};

$('octiSnap').onclick = guard(() => {
  checkpoint();
  P = snapNetworkToOctilinear(P, 20, 18);
  refresh();
  message('Snapped network toward 0°/45°/90° octilinear grid. Use Undo (⌘Z) to revert.');
});

$('proposed').onchange = draw;
$('waterToggle').onchange = draw;
$('viasToggle').onchange = () => {
  populateStationDropdown();
  draw();
};
$('soloIndicator').onclick = () => {
  highlightLine = null;
  refresh();
};

$('undo').onclick = undoEdit;
$('redo').onclick = redoEdit;
$('save').onclick = guard(() => saveProjectJSON(false));
$('svg').onclick = guard(exportSVGFile);
$('template').onclick = guard(exportSourceZip);

$('open').onclick = () => {
  if (!postNative({ action: 'openJSON' })) {
    $('file').click();
  }
};

$('file').onchange = guard(async () => {
  if (!$('file').files.length) return;
  const parsed = validateProject(JSON.parse(await $('file').files[0].text()));
  checkpoint();
  P = parsed;
  selected = null;
  highlightLine = null;
  refresh();
  switchPane('map');
  setDirty(false);
  message('Loaded ' + P.title + '.');
  $('file').value = '';
});

$('build').onclick = guard(() => {
  const meta = { ...P, subtitle: $('subtitleText').value.trim() || P.subtitle };
  const nextProj = parseProject(
    $('titleText').value,
    $('csvText').value,
    $('routeText').value,
    $('linkText').value,
    meta
  );
  checkpoint();
  P = nextProj;
  refresh();
  switchPane('map');
  message('Compiled and applied source text.');
});

// Visual Builder actions
$('bRouteSelect').onchange = () => loadBuilderRoute(Number($('bRouteSelect').value));

$('bSaveLine').onclick = guard(() => {
  const lid = $('bLineId').value.trim();
  const name = $('bLineName').value.trim() || lid;
  const color = $('bLineColor').value.toLowerCase();
  if (!lid) throw new Error('Enter a short line code (e.g. NC).');
  checkpoint();
  P.lines[lid] = { ...(P.lines[lid] || {}), name, color };
  refresh();
  syncBuilderPane();
  message(`Saved line family ${lid} (${name}).`);
});

function parseStopsInput(raw) {
  const skip = [];
  const stops = raw
    .split('>')
    .map(t => t.trim())
    .filter(Boolean)
    .map(tok => {
      const pass = tok.startsWith('~');
      const id = (pass ? tok.slice(1) : tok).trim();
      if (!id) throw new Error('Empty stop ID.');
      if (pass) skip.push(id);
      if (!P.stations[id]) {
        P.stations[id] = { id, name: id, kind: 'auto', label: 'auto', x: 200, y: 200 };
      }
      return id;
    });
  if (stops.length < 2) throw new Error('Route section needs at least 2 stops separated by >.');
  return { stops, skip };
}

$('bSaveRoute').onclick = guard(() => {
  const r = P.routes[selectedRouteIdx];
  if (!r) throw new Error('No route section selected.');
  checkpoint();
  const { stops, skip } = parseStopsInput($('bRouteStops').value);
  r.line = $('bRouteLine').value;
  r.status = $('bRouteStatus').value;
  r.stops = stops;
  r.skip = skip;
  validateProject(P);
  refresh();
  syncBuilderPane();
  message('Updated route section.');
});

$('bAddRoute').onclick = guard(() => {
  checkpoint();
  const { stops, skip } = parseStopsInput($('bRouteStops').value);
  P.routes.push({
    line: $('bRouteLine').value,
    status: $('bRouteStatus').value,
    stops,
    skip,
  });
  selectedRouteIdx = P.routes.length - 1;
  validateProject(P);
  refresh();
  syncBuilderPane();
  message('Added new route section.');
});

$('bDelRoute').onclick = guard(() => {
  if (P.routes.length <= 1) throw new Error('A project must keep at least one route section.');
  checkpoint();
  P.routes.splice(selectedRouteIdx, 1);
  selectedRouteIdx = Math.max(0, selectedRouteIdx - 1);
  refresh();
  syncBuilderPane();
  message('Deleted route section.');
});

$('bAddLink').onclick = guard(() => {
  const a = $('bLinkA').value;
  const b = $('bLinkB').value;
  const kind = $('bLinkKind').value;
  if (!a || !b || a === b) throw new Error('Choose two distinct station ports to link.');
  checkpoint();
  P.links.push([a, b, kind]);
  validateProject(P);
  refresh();
  syncBuilderPane();
  message(`Linked ${a} ↔ ${b} (${kind}).`);
});

$('pdf').onclick = guard(async () => {
  $('pdf').disabled = true;
  try {
    message('Preparing single-sheet vector A3 PDF…');
    const res = await exportPDF(true);
    if (res) message('Single-sheet A3 vector PDF exported.');
  } finally {
    $('pdf').disabled = false;
  }
});

$('fit').onclick = () => changeZoom(1);
$('plus').onclick = () => changeZoom(zoom * 1.3);
$('minus').onclick = () => changeZoom(zoom / 1.3);

// Trackpad pinch & Cmd/Ctrl + wheel zoom-to-cursor
$('stage').addEventListener(
  'wheel',
  e => {
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      const factor = Math.exp(-e.deltaY * 0.0045);
      changeZoom(zoom * factor, e.clientX, e.clientY);
    }
  },
  { passive: false }
);

// Station drag & empty-canvas pan
$('stage').onpointerdown = e => {
  const stationGroup = !spaceHeld && e.target.closest('[data-station]');
  if (stationGroup && $('drawing')) {
    selected = stationGroup.dataset.station;
    inspectStation();
    const m = $('drawing').getScreenCTM().inverse();
    const pt = new DOMPoint(e.clientX, e.clientY).matrixTransform(m);
    drag = {
      id: selected,
      m,
      pt,
      x: P.stations[selected].x,
      y: P.stations[selected].y,
    };
    $('stage').setPointerCapture(e.pointerId);
    e.preventDefault();
    return;
  }

  // Pan stage when dragging background paper / stage
  if (e.button === 0) {
    panDrag = {
      startX: e.clientX,
      startY: e.clientY,
      scrollLeft: $('stage').scrollLeft,
      scrollTop: $('stage').scrollTop,
    };
    $('stage').classList.add('panning');
    $('stage').setPointerCapture(e.pointerId);
    e.preventDefault();
  }
};

$('stage').onpointermove = e => {
  if (drag) {
    const [x, y] = snapDrag(e);
    let dot = document.getElementById('ghost');
    if (!dot) {
      dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      dot.id = 'ghost';
      dot.setAttribute('r', '10');
      dot.setAttribute('fill', '#d97706');
      dot.setAttribute('fill-opacity', '0.82');
      $('drawing').append(dot);
    }
    dot.setAttribute('cx', String(x));
    dot.setAttribute('cy', String(y));
    return;
  }
  if (panDrag) {
    $('stage').scrollLeft = panDrag.scrollLeft - (e.clientX - panDrag.startX);
    $('stage').scrollTop = panDrag.scrollTop - (e.clientY - panDrag.startY);
  }
};

function clearPointerOps() {
  drag = null;
  panDrag = null;
  $('stage').classList.remove('panning');
  document.getElementById('ghost')?.remove();
}

$('stage').onpointercancel = clearPointerOps;

$('stage').onpointerup = e => {
  if (drag) {
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(drag.m);
    const moved = Math.hypot(p.x - drag.pt.x, p.y - drag.pt.y);
    if (moved > 3) {
      checkpoint();
      [P.stations[drag.id].x, P.stations[drag.id].y] = snapDrag(e);
      message(`Moved ${P.stations[drag.id].name || drag.id}. Hold Shift to bypass neighbour alignment.`);
    }
    clearPointerOps();
    draw();
    return;
  }
  clearPointerOps();
};

// Double-click track segment to insert a bend point
$('paper').ondblclick = e => {
  if (e.target.closest('[data-station]')) return;
  insertBendAtClientPoint(e.clientX, e.clientY);
};

// Keyboard shortcuts (Undo/Redo, Save, Open, Export PDF, Zoom, Nudge, Delete bend)
document.addEventListener('keydown', e => {
  if (e.code === 'Space' && !['TEXTAREA', 'INPUT', 'SELECT'].includes(document.activeElement.tagName)) {
    spaceHeld = true;
  }

  const mod = e.metaKey || e.ctrlKey;
  if (mod && e.key.toLowerCase() === 'z') {
    if (['TEXTAREA', 'INPUT'].includes(document.activeElement.tagName)) return;
    e.preventDefault();
    if (e.shiftKey) redoEdit();
    else undoEdit();
    return;
  }
  if (mod && e.key.toLowerCase() === 's') {
    e.preventDefault();
    saveProjectJSON(e.shiftKey);
    return;
  }
  if (mod && e.key.toLowerCase() === 'o') {
    e.preventDefault();
    $('open').click();
    return;
  }
  if (mod && e.shiftKey && e.key.toLowerCase() === 'e') {
    e.preventDefault();
    $('pdf').click();
    return;
  }
  if (mod && (e.key === '=' || e.key === '+')) {
    e.preventDefault();
    changeZoom(zoom * 1.3);
    return;
  }
  if (mod && e.key === '-') {
    e.preventDefault();
    changeZoom(zoom / 1.3);
    return;
  }
  if (mod && e.key === '0') {
    e.preventDefault();
    changeZoom(1);
    return;
  }

  if (!P || ['TEXTAREA', 'INPUT', 'SELECT'].includes(document.activeElement.tagName)) return;

  if ((e.key === 'Backspace' || e.key === 'Delete') && selected && P.stations[selected]?.kind === 'via') {
    e.preventDefault();
    removeBendPoint(selected);
    return;
  }

  const step = e.shiftKey ? 1 : 5;
  const delta = {
    ArrowLeft: [-step, 0],
    ArrowRight: [step, 0],
    ArrowUp: [0, -step],
    ArrowDown: [0, step],
  }[e.key];
  if (delta && selected && P.stations[selected]) {
    e.preventDefault();
    checkpoint();
    P.stations[selected].x += delta[0];
    P.stations[selected].y += delta[1];
    draw();
  }
});

document.addEventListener('keyup', e => {
  if (e.code === 'Space') spaceHeld = false;
});

window.addEventListener('beforeunload', e => {
  if (dirty && !hasNativeBridge()) {
    e.preventDefault();
    e.returnValue = '';
  }
});

// Public API used by native macOS app, headless renderer, and automated tests
window.railAPI = {
  set(proj, markClean = true) {
    P = validateProject(cloneProject(proj));
    selected = null;
    highlightLine = null;
    refresh();
    if (markClean) setDirty(false);
  },
  loadFromNative(jsonText, filename = '') {
    const parsed = validateProject(JSON.parse(jsonText));
    checkpoint();
    P = parsed;
    selected = null;
    highlightLine = null;
    historyStack = [];
    redoStack = [];
    refresh();
    setDirty(false);
    message('Opened ' + (filename || P.title) + '.');
  },
  markSaved(pathLabel = '') {
    setDirty(false);
    message(pathLabel ? `Saved ${pathLabel}.` : 'Saved.');
  },
  notifyMessage(msg) {
    message(msg);
  },
  menuAction(cmd) {
    if (cmd === 'new') loadPreset('blank');
    else if (cmd === 'greater-manchester') loadPreset('greater-manchester');
    else if (cmd === 'strathclyde') loadPreset('strathclyde');
    else if (cmd === 'tyne-wear-tees') loadPreset('tyne-wear-tees');
    else if (cmd === 'tyne-wear-tees-2050') loadPreset('tyne-wear-tees-2050');
    else if (cmd === 'okc-norman-past') loadPreset('okc-norman-past');
    else if (cmd === 'okc-norman') loadPreset('okc-norman');
    else if (cmd === 'okc-norman-2060') loadPreset('okc-norman-2060');
    else if (cmd === 'junction') loadPreset('junction');
    else if (cmd === 'open') $('open').click();
    else if (cmd === 'save') saveProjectJSON(false);
    else if (cmd === 'saveAs') saveProjectJSON(true);
    else if (cmd === 'exportPDF') $('pdf').click();
    else if (cmd === 'exportSVG') exportSVGFile();
    else if (cmd === 'exportZIP') exportSourceZip();
    else if (cmd === 'undo') undoEdit();
    else if (cmd === 'redo') redoEdit();
    else if (cmd === 'zoomIn') changeZoom(zoom * 1.3);
    else if (cmd === 'zoomOut') changeZoom(zoom / 1.3);
    else if (cmd === 'zoomFit') changeZoom(1);
    else if (cmd === 'toggleProposals') {
      $('proposed').checked = !$('proposed').checked;
      draw();
    } else if (cmd === 'toggleWater') {
      $('waterToggle').checked = !$('waterToggle').checked;
      draw();
    } else if (cmd === 'toggleVias') {
      $('viasToggle').checked = !$('viasToggle').checked;
      populateStationDropdown();
      draw();
    } else if (cmd === 'octilinearSnap') {
      $('octiSnap').click();
    }
  },
  project: () => cloneProject(P),
  files: serializeFiles,
  parseProject,
  exportPDF,
  exportSVGString,
  makeMap,
};

window.ready = guard(async () => {
  await loadPreset('greater-manchester');
  const projectParam = new URLSearchParams(location.search).get('project');
  if (projectParam === 'local') {
    const response = await fetch('local-project.json');
    if (!response.ok) throw new Error('Local project not found');
    P = validateProject(await response.json());
    historyStack = [];
    redoStack = [];
    refresh();
    setDirty(false);
  }
})();
