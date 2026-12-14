// 2000s Beck / London Underground schematic SVG renderer.
// Runs identically in browser, native macOS WebKit app, and Node.js tests.
'use strict';

const FONT_STACK = "'Gill Sans','GillSans','Gill Sans MT','Johnston100','P22 Underground','Avenir Next','Helvetica Neue',sans-serif";
const A3_ASPECT = 420 / 297; // Landscape A3 (sqrt(2) : 1)
const A3_PORTRAIT_ASPECT = 297 / 420; // Portrait A3 (1 : sqrt(2))
const SQUARE_ASPECT = 1.0; // Square sheet (1 : 1)

function esc(val) {
  return String(val ?? '').replace(/[<>&"']/g, ch => ({
    '<': '&lt;',
    '>': '&gt;',
    '&': '&amp;',
    '"': '&quot;',
    "'": '&apos;',
  }[ch]));
}

function strokeLine(a, b, color, width, extra = '') {
  return `<line x1="${a[0].toFixed(2)}" y1="${a[1].toFixed(2)}" x2="${b[0].toFixed(2)}" y2="${b[1].toFixed(2)}" stroke="${color}" stroke-width="${width.toFixed(2)}" ${extra}/>`;
}

function octilinearSeg(p, q) {
  const dx = q[0] - p[0];
  const dy = q[1] - p[1];
  const diag = Math.min(Math.abs(dx), Math.abs(dy));
  const mid = [p[0] + Math.sign(dx) * diag, p[1] + Math.sign(dy) * diag];
  return [p, mid, q].filter((pt, idx, arr) => !idx || pt[0] !== arr[idx - 1][0] || pt[1] !== arr[idx - 1][1]);
}

function unitVec(p, q) {
  const dx = q[0] - p[0];
  const dy = q[1] - p[1];
  const len = Math.hypot(dx, dy) || 1;
  return [dx / len, dy / len];
}

function roundedPath(points, radius, closeLoop = false) {
  const pts = points.filter((v, i) => !i || Math.hypot(v[0] - points[i - 1][0], v[1] - points[i - 1][1]) > 0.2);
  if (pts.length < 2) return '';
  if (pts.length === 2) {
    return `M${pts[0][0].toFixed(1)},${pts[0][1].toFixed(1)} L${pts[1][0].toFixed(1)},${pts[1][1].toFixed(1)}` + (closeLoop ? ' Z' : '');
  }

  // Collapse collinear intermediate vertices so fillets sit cleanly on real corners
  const corners = [pts[0]];
  for (let i = 1; i < pts.length - 1; i++) {
    const u = unitVec(corners.at(-1), pts[i]);
    const v = unitVec(pts[i], pts[i + 1]);
    if (Math.abs(u[0] * v[1] - u[1] * v[0]) < 0.01 && u[0] * v[0] + u[1] * v[1] > 0) continue;
    corners.push(pts[i]);
  }
  corners.push(pts.at(-1));

  if (closeLoop && corners.length >= 3) {
    const first = corners[0];
    const last = corners.at(-1);
    const closed = Math.hypot(first[0] - last[0], first[1] - last[1]) < 0.5 ? corners.slice(0, -1) : corners;
    const n = closed.length;
    let d = '';
    for (let i = 0; i < n; i++) {
      const A = closed[(i - 1 + n) % n];
      const B = closed[i];
      const C = closed[(i + 1) % n];
      const r = Math.min(
        radius,
        Math.hypot(B[0] - A[0], B[1] - A[1]) * 0.45,
        Math.hypot(C[0] - B[0], C[1] - B[1]) * 0.45
      );
      const u = unitVec(A, B);
      const v = unitVec(B, C);
      const pIn = [B[0] - u[0] * r, B[1] - u[1] * r];
      const pOut = [B[0] + v[0] * r, B[1] + v[1] * r];
      d += (i === 0 ? `M${pIn[0].toFixed(1)},${pIn[1].toFixed(1)}` : ` L${pIn[0].toFixed(1)},${pIn[1].toFixed(1)}`);
      d += ` Q${B[0].toFixed(1)},${B[1].toFixed(1)} ${pOut[0].toFixed(1)},${pOut[1].toFixed(1)}`;
    }
    return d + ' Z';
  }

  let d = `M${corners[0][0].toFixed(1)},${corners[0][1].toFixed(1)}`;
  for (let i = 1; i < corners.length - 1; i++) {
    const A = corners[i - 1];
    const B = corners[i];
    const C = corners[i + 1];
    const r = Math.min(
      radius,
      Math.hypot(B[0] - A[0], B[1] - A[1]) / 2,
      Math.hypot(C[0] - B[0], C[1] - B[1]) / 2
    );
    const u = unitVec(A, B);
    const v = unitVec(B, C);
    d += ` L${(B[0] - u[0] * r).toFixed(1)},${(B[1] - u[1] * r).toFixed(1)}`;
    d += ` Q${B[0].toFixed(1)},${B[1].toFixed(1)} ${(B[0] + v[0] * r).toFixed(1)},${(B[1] + v[1] * r).toFixed(1)}`;
  }
  const end = corners.at(-1);
  return d + ` L${end[0].toFixed(1)},${end[1].toFixed(1)}`;
}

function estimateTextWidth(text, fontSize, bold = false) {
  // Tuned specifically for Gill Sans / humanist sans metrics
  let units = 0;
  for (const ch of text) {
    if ('ilj.,:;\'!| '.includes(ch)) units += 0.27;
    else if ('ftr()[]/\\-'.includes(ch)) units += 0.37;
    else if ('MWm@#%&'.includes(ch)) units += 0.84;
    else if (ch === '†') units += 0.44;
    else if (ch >= 'A' && ch <= 'Z') units += 0.65;
    else units += 0.52;
  }
  return units * fontSize * (bold ? 1.06 : 1.0);
}

function renderBadgeGlyph(kind, x, y, size) {
  // x, y is top-left of square badge [size x size]
  const s = size / 16;
  let inner = '';
  if (kind === 'airport') {
    // Classic Tube top-down swept-wing aircraft silhouette
    inner = `<path d="M8 1.2 L9.3 5.6 L14.8 8.7 L14.8 10.3 L9.3 8.6 L9.2 12.6 L11.5 14.1 L11.5 15.2 L8 14.2 L4.5 15.2 L4.5 14.1 L6.8 12.6 L6.7 8.6 L1.2 10.3 L1.2 8.7 L6.7 5.6 Z" fill="#13293d"/>`;
  } else if (kind === 'ferry') {
    // Classic UK maritime/rail ferry badge: navy rounded tile + white vessel & wave
    inner =
      `<rect x="0.6" y="0.6" width="14.8" height="14.8" rx="2.6" fill="#133b5c"/>` +
      `<path d="M3.2 9.4 L4.6 6.2 L11.4 6.2 L12.8 9.4 Z" fill="#ffffff"/>` +
      `<rect x="5.8" y="3.7" width="4.4" height="2.6" rx="0.5" fill="#ffffff"/>` +
      `<rect x="7.3" y="2.1" width="1.4" height="1.7" fill="#ffffff"/>` +
      `<path d="M2.2 11.4 Q4.1 10.2 6 11.4 T9.8 11.4 T13.8 11.4" fill="none" stroke="#ffffff" stroke-width="1.35" stroke-linecap="round"/>`;
  } else if (kind === 'subway') {
    // Underground / Subway roundel
    inner =
      `<circle cx="8" cy="8" r="5.6" fill="none" stroke="#ee841c" stroke-width="2.6"/>` +
      `<line x1="1.1" y1="8" x2="14.9" y2="8" stroke="#142f4b" stroke-width="2.6" stroke-linecap="butt"/>`;
  } else if (kind === 'rail') {
    // British Rail double-arrow motif
    inner =
      `<rect x="0.6" y="1.6" width="14.8" height="12.8" rx="2.2" fill="#c8102e"/>` +
      `<path d="M2.2 6.1 H13.8 M2.2 9.9 H13.8 M5.6 3.5 L9.2 6.1 L4.4 9.9 L8.0 12.5" fill="none" stroke="#ffffff" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round"/>`;
  }
  return `<g transform="translate(${x.toFixed(2)} ${y.toFixed(2)}) scale(${s.toFixed(4)})">${inner}</g>`;
}

function drawStatusTrack(pathD, color, width, status, opacityAttr = '', lineStyle = 'solid') {
  if (status === 'proposal') {
    // Classic Tube "under construction / proposed" dashed corridor
    const dashOn = (width * 1.65).toFixed(2);
    const dashOff = (width * 1.15).toFixed(2);
    if (lineStyle === 'double') {
      // Proposed Metro / DLR: dashed double parallel line
      return (
        `<path d="${pathD}" fill="none" stroke="${color}" stroke-width="${width.toFixed(2)}" stroke-dasharray="${dashOn} ${dashOff}" stroke-linejoin="round" stroke-linecap="butt"${opacityAttr}/>` +
        `<path d="${pathD}" fill="none" stroke="#ffffff" stroke-width="${(width * 0.44).toFixed(2)}" stroke-dasharray="${dashOn} ${dashOff}" stroke-linejoin="round" stroke-linecap="butt"${opacityAttr}/>`
      );
    }
    return `<path d="${pathD}" fill="none" stroke="${color}" stroke-width="${(width * 0.88).toFixed(2)}" stroke-dasharray="${dashOn} ${dashOff}" stroke-linejoin="round" stroke-linecap="butt"${opacityAttr}/>`;
  }
  if (status === 'limited') {
    // Classic Tube Aldwych / Woodford-Hainault "piped" chequered motif:
    // continuous coloured outer rails framing alternating solid colour and white rectangular cells.
    const innerWhite = (width * 0.50).toFixed(2);
    const innerDashW = (width * 0.52).toFixed(2);
    const dashLen = (width * 1.38).toFixed(2);
    return (
      `<path d="${pathD}" fill="none" stroke="${color}" stroke-width="${width.toFixed(2)}" stroke-linejoin="round" stroke-linecap="butt"${opacityAttr}/>` +
      `<path d="${pathD}" fill="none" stroke="#ffffff" stroke-width="${innerWhite}" stroke-linejoin="round" stroke-linecap="butt"${opacityAttr}/>` +
      `<path d="${pathD}" fill="none" stroke="${color}" stroke-width="${innerDashW}" stroke-dasharray="${dashLen} ${dashLen}" stroke-linejoin="round" stroke-linecap="butt"${opacityAttr}/>`
    );
  }
  if (lineStyle === 'double') {
    // Classic Tube DLR / Overground / Metro double parallel line (hollow white core)
    return (
      `<path d="${pathD}" fill="none" stroke="${color}" stroke-width="${width.toFixed(2)}" stroke-linejoin="round" stroke-linecap="butt"${opacityAttr}/>` +
      `<path d="${pathD}" fill="none" stroke="#ffffff" stroke-width="${(width * 0.44).toFixed(2)}" stroke-linejoin="round" stroke-linecap="butt"${opacityAttr}/>`
    );
  }
  // Regular open heavy-rail route
  return `<path d="${pathD}" fill="none" stroke="${color}" stroke-width="${width.toFixed(2)}" stroke-linejoin="round" stroke-linecap="round"${opacityAttr}/>`;
}

function boxOverlapArea(a, b) {
  const ox = Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0]));
  const oy = Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
  return ox * oy;
}

function boxHitsSegment(box, p, q) {
  let t0 = 0;
  let t1 = 1;
  for (let i = 0; i < 2; i++) {
    const d = q[i] - p[i];
    if (Math.abs(d) < 0.01) {
      if (p[i] < box[i] || p[i] > box[i + 2]) return false;
      continue;
    }
    const a = (box[i] - p[i]) / d;
    const b = (box[i + 2] - p[i]) / d;
    t0 = Math.max(t0, Math.min(a, b));
    t1 = Math.min(t1, Math.max(a, b));
  }
  return t1 >= t0;
}

function makeMap(P, opts = true) {
  const options = typeof opts === 'boolean'
    ? { proposals: opts, water: true, showVias: false, selectedId: null, highlightLine: null }
    : {
        proposals: opts.proposals !== false,
        water: opts.water !== false,
        showVias: Boolean(opts.showVias),
        selectedId: opts.selectedId || null,
        highlightLine: opts.highlightLine || null,
      };

  const S = P.stations;
  const L = P.lines;
  const activeRoutes = P.routes.filter(r => options.proposals || r.status !== 'proposal');
  const pos = id => [+S[id].x, +S[id].y];
  const lineColor = lid => (/^#[0-9a-f]{6}$/i.test(L[lid]?.color) ? L[lid].color : '#26455b');
  const lineStyle = lid => (L[lid]?.style === 'double' ? 'double' : 'solid');

  const seen = new Map();
  const calls = new Map();
  const callStatuses = new Map();
  const edges = new Map();

  for (const r of activeRoutes) {
    const st = r.status || 'open';
    for (const id of r.stops) {
      if (!seen.has(id)) seen.set(id, new Set());
      seen.get(id).add(r.line);
      if (!r.skip?.includes(id)) {
        if (!calls.has(id)) calls.set(id, new Set());
        calls.get(id).add(r.line);
        if (!callStatuses.has(id)) callStatuses.set(id, new Set());
        callStatuses.get(id).add(st);
      }
    }
    for (let i = 1; i < r.stops.length; i++) {
      let [a, b] = [r.stops[i - 1], r.stops[i]];
      if (a === b) continue;
      if (S[a].x > S[b].x || (S[a].x === S[b].x && S[a].y > S[b].y)) [a, b] = [b, a];
      const key = JSON.stringify([a, b]);
      if (!edges.has(key)) edges.set(key, { a, b, lines: {} });
      // Prefer 'open' over 'limited' over 'proposal' if same line appears twice on an edge
      const prev = edges.get(key).lines[r.line];
      if (!prev || st === 'open' || (st === 'limited' && prev === 'proposal')) {
        edges.get(key).lines[r.line] = st;
      }
    }
  }

  const activeStops = Object.values(S).filter(s => seen.has(s.id));
  if (!activeStops.length) throw new Error('At least one visible route is required.');

  // Compute drawing bounding box (tight initial padding; later expanded to fit placed labels)
  let rawMinX = Math.min(...activeStops.map(s => s.x)) - 80;
  let rawMaxX = Math.max(...activeStops.map(s => s.x)) + 90;
  let rawMinY = Math.min(...activeStops.map(s => s.y)) - 55;
  let rawMaxY = Math.max(...activeStops.map(s => s.y)) + 55;

  const baseSpanW = Math.max(880, rawMaxX - rawMinX);
  const baseSpanH = Math.max(520, rawMaxY - rawMinY);
  const geomSpan = Math.sqrt(baseSpanW * baseSpanH);
  const scale = Math.max(0.74, Math.min(1.06, geomSpan / 1900));
  const f = 15.0 * scale;
  const w = 7.2 * scale;
  const R = 8.4 * scale;
  const gap = w + 1.45 * scale;
  const cornerRadius = 25 * scale;
  const ringInner = R * 0.88; // ~2.05x track width inner white diameter (Feb 2000 Tube proportions)
  const ringOuter = ringInner + 3.4 * scale; // ~3.0x track width outer diameter
  const dumbbellBlack = 13.8 * scale; // Pinched Beck barbell waist
  const dumbbellWhite = 7.0 * scale;

  const txt = (x, y, text, size = f, bold = false, anchor = 'start', fill = '#13293d', extra = '') =>
    `<text x="${x.toFixed(2)}" y="${y.toFixed(2)}" text-anchor="${anchor}" font-family="${FONT_STACK}" font-size="${size.toFixed(2)}" font-weight="${bold ? '600' : '400'}" fill="${fill}"${extra}>${esc(text)}</text>`;

  // Parallel bundle lane ordering (prevents twists and unnecessary crossings across junctions)
  const lineKeys = Object.keys(L);
  const lineRank = lid => {
    const idx = lineKeys.indexOf(lid);
    return idx < 0 ? 1000 : idx;
  };
  const stationEdges = new Map();
  for (const e of edges.values()) {
    e.ps = octilinearSeg(pos(e.a), pos(e.b));
    e.shift = 0;
    e.order = Object.keys(e.lines).sort((x, y) => lineRank(x) - lineRank(y));
    for (const id of [e.a, e.b]) {
      if (!stationEdges.has(id)) stationEdges.set(id, []);
      stationEdges.get(id).push(e);
    }
  }

  // Score each line's lateral preference relative to edge normal based on how it enters/exits
  // non-collinear branches within a few hops of the bundle endpoints.
  const lateralPref = (e, lid) => {
    if (e.ps.length < 2) return 0;
    const u0 = unitVec(e.ps[0], e.ps[1]);
    const n0 = [-u0[1], u0[0]];
    const u1 = unitVec(e.ps.at(-2), e.ps.at(-1));
    const n1 = [-u1[1], u1[0]];
    const pa = pos(e.a);
    const pb = pos(e.b);
    let score = 0;
    let count = 0;

    for (const r of activeRoutes) {
      if (r.line !== lid) continue;
      for (let i = 1; i < r.stops.length; i++) {
        const s0 = r.stops[i - 1];
        const s1 = r.stops[i];
        const forward = s0 === e.a && s1 === e.b;
        const backward = s0 === e.b && s1 === e.a;
        if (!forward && !backward) continue;

        const [nStart, pStart, nEnd, pEnd] = forward ? [n0, pa, n1, pb] : [n1, pb, n0, pa];
        for (let step = 1; step <= 4; step++) {
          const idx = i - 1 - step;
          if (idx < 0) break;
          const q = pos(r.stops[idx]);
          const dx = q[0] - pStart[0];
          const dy = q[1] - pStart[1];
          const len = Math.hypot(dx, dy);
          if (len > 0.5) {
            score += ((dx * nStart[0] + dy * nStart[1]) / len) / step;
            count++;
          }
        }
        for (let step = 1; step <= 4; step++) {
          const idx = i + step;
          if (idx >= r.stops.length) break;
          const q = pos(r.stops[idx]);
          const dx = q[0] - pEnd[0];
          const dy = q[1] - pEnd[1];
          const len = Math.hypot(dx, dy);
          if (len > 0.5) {
            score += ((dx * nEnd[0] + dy * nEnd[1]) / len) / step;
            count++;
          }
        }
      }
    }
    return count ? score / count : 0;
  };

  for (const e of edges.values()) {
    if (e.order.length > 1) {
      const prefs = new Map(e.order.map(lid => [lid, lateralPref(e, lid)]));
      e.order.sort((a, b) => {
        const diff = prefs.get(a) - prefs.get(b);
        return Math.abs(diff) > 1e-4 ? diff : lineRank(a) - lineRank(b);
      });
    }
  }

  const lateral = (e, id) => {
    const out = id === e.a ? unitVec(e.ps[0], e.ps[1]) : unitVec(e.ps.at(-1), e.ps.at(-2));
    let n = unitVec(e.ps[0], e.ps[1]);
    n = [-n[1], n[0]];
    const r = [-out[1], out[0]];
    const sgn = n[0] * r[0] + n[1] * r[1];
    return l => (e.order.indexOf(l) - (e.order.length - 1) / 2) * sgn;
  };

  const visitedEdges = new Set();
  const bfsSeeds = [...edges.values()].filter(e => e.ps.length > 1 && e.order.length > 1).sort((a, b) => b.order.length - a.order.length);
  for (const start of bfsSeeds) {
    if (visitedEdges.has(start)) continue;
    visitedEdges.add(start);
    const queue = [start];
    while (queue.length) {
      const e = queue.shift();
      for (const id of [e.a, e.b]) {
        for (const fEdge of stationEdges.get(id) || []) {
          if (visitedEdges.has(fEdge) || fEdge.ps.length < 2) continue;
          const shared = fEdge.order.filter(l => e.lines[l]);
          if (shared.length <= 1) continue;

          const le = lateral(e, id);
          const lf = lateral(fEdge, id);
          let vote = 0;
          for (let i = 0; i < shared.length; i++) {
            for (let j = i + 1; j < shared.length; j++) {
              const A = shared[i];
              const B = shared[j];
              vote += Math.sign(-(le(A) - le(B))) * Math.sign(lf(A) - lf(B));
            }
          }
          if (vote < 0) fEdge.order.reverse();

          // Enforce exact relative ordering of all shared lines across the junction
          // (prevents 2-element middle/outer swaps that reverse() alone cannot repair)
          const outF = id === fEdge.a ? unitVec(fEdge.ps[0], fEdge.ps[1]) : unitVec(fEdge.ps.at(-1), fEdge.ps.at(-2));
          let nF = unitVec(fEdge.ps[0], fEdge.ps[1]);
          nF = [-nF[1], nF[0]];
          const rF = [-outF[1], outF[0]];
          const sgnF = nF[0] * rF[0] + nF[1] * rF[1] >= 0 ? 1 : -1;

          const slots = [];
          fEdge.order.forEach((l, idx) => {
            if (e.lines[l]) slots.push(idx);
          });
          const desiredShared = shared.slice().sort((a, b) => (-le(a) - -le(b)) * sgnF);
          slots.forEach((slotIdx, i) => {
            fEdge.order[slotIdx] = desiredShared[i];
          });

          visitedEdges.add(fEdge);
          queue.push(fEdge);
        }
      }
    }
  }

  // Straight-line lane alignment: shift wider bundles where a straight trunk continues collinearly
  // so through-running lines never jog sideways when branches join or leave.
  const routesPassStraight = new Set();
  for (const r of activeRoutes) {
    for (let i = 1; i + 1 < r.stops.length; i++) {
      const a = r.stops[i - 1];
      const v = r.stops[i];
      const b = r.stops[i + 1];
      if (a === v || v === b) continue;
      const d1 = unitVec(pos(a), pos(v));
      const d2 = unitVec(pos(v), pos(b));
      if (d1[0] * d2[0] + d1[1] * d2[1] > 0.99) {
        const e1 = a < v || (S[a].x === S[v].x && S[a].y < S[v].y) ? [a, v] : [v, a];
        const e2 = v < b || (S[v].x === S[b].x && S[v].y < S[b].y) ? [v, b] : [b, v];
        const k1 = JSON.stringify(S[a].x > S[v].x || (S[a].x === S[v].x && S[a].y > S[v].y) ? [v, a] : [a, v]);
        const k2 = JSON.stringify(S[v].x > S[b].x || (S[v].x === S[b].x && S[v].y > S[b].y) ? [b, v] : [v, b]);
        routesPassStraight.add(`${r.line}|${k1}|${k2}`);
        routesPassStraight.add(`${r.line}|${k2}|${k1}`);
      }
    }
  }

  const edgeKeyMap = new Map();
  for (const [k, e] of edges.entries()) edgeKeyMap.set(e, k);
  const rawOff = (e, lid) => (e.order.indexOf(lid) - (e.order.length - 1) / 2) * gap;
  const edgeNormal = e => {
    const u = unitVec(e.ps[0], e.ps[1]);
    return [-u[1], u[0]];
  };

  const multiEdges = [...edges.values()].filter(e => e.ps.length === 2 && e.order.length >= 2);
  multiEdges.sort((a, b) => a.order.length - b.order.length);
  const maxPasses = Math.max(8, multiEdges.length + 2);
  for (let pass = 0; pass < maxPasses; pass++) {
    let changed = false;
    for (const e of multiEdges) {
      const ke = edgeKeyMap.get(e);
      const ne = edgeNormal(e);
      const maxShift = ((e.order.length - 1) * 0.5) * gap;
      const candidates = [];
      for (const id of [e.a, e.b]) {
        const ueIn = id === e.b ? unitVec(e.ps[0], e.ps[1]) : unitVec(e.ps[1], e.ps[0]);
        for (const f of stationEdges.get(id) || []) {
          if (f === e || f.ps.length !== 2) continue;
          const ufOut = id === f.a ? unitVec(f.ps[0], f.ps[1]) : unitVec(f.ps[1], f.ps[0]);
          if (ueIn[0] * ufOut[0] + ueIn[1] * ufOut[1] <= 0.99) continue;
          const kf = edgeKeyMap.get(f);
          const nf = edgeNormal(f);
          const align = Math.round(ne[0] * nf[0] + ne[1] * nf[1]);
          if (!align) continue;
          for (const lid of e.order) {
            if (!f.lines[lid]) continue;
            if (!routesPassStraight.has(`${lid}|${ke}|${kf}`)) continue;
            const desired = align * (f.shift + rawOff(f, lid)) - rawOff(e, lid);
            if (Math.abs(desired) <= maxShift + 0.1) {
              // Strongly prefer aligning to narrower anchor trunks (e.g. k=1 at shift=0)
              const weight = f.order.length < e.order.length ? 10 : f.shift !== 0 ? 3 : 0.2;
              candidates.push({ desired, weight });
            } else if (f.order.length === e.order.length && Math.abs(-rawOff(e, lid)) <= maxShift + 0.1) {
              // Equal-width bundles with opposite lane offsets: meet smoothly at centerline (0)
              candidates.push({ desired: -rawOff(e, lid), weight: 1.5 });
            }
          }
        }
      }
      if (candidates.length) {
        const buckets = new Map();
        for (const { desired, weight } of candidates) {
          const key = desired.toFixed(2);
          buckets.set(key, (buckets.get(key) || 0) + weight);
        }
        let bestShift = e.shift;
        let bestScore = -1;
        for (const [k, wSum] of buckets.entries()) {
          if (wSum > bestScore) {
            bestScore = wSum;
            bestShift = Number(k);
          }
        }
        if (Math.abs(bestShift - e.shift) > 0.05) {
          e.shift = bestShift;
          changed = true;
        }
      }
    }
    if (!changed) break;
  }

  const offsetPts = (e, lid) => {
    const ps = e.ps;
    const normals = ps.slice(1).map((v, i) => {
      const u = unitVec(ps[i], v);
      return [-u[1], u[0]];
    });
    const off = (e.shift || 0) + (e.order.indexOf(lid) - (e.order.length - 1) / 2) * gap;
    const pts = ps.map((v, i) => {
      const n = normals[Math.max(0, i - 1)];
      const m = normals[Math.min(i, normals.length - 1)];
      const k = 1 + n[0] * m[0] + n[1] * m[1];
      return [v[0] + ((n[0] + m[0]) * off) / k, v[1] + ((n[1] + m[1]) * off) / k];
    });
    return { off, normals, pts };
  };

  const trackSegments = [];
  const places = new Map();
  for (const e of edges.values()) {
    if (e.ps.length < 2) continue;
    for (const lid of e.order) {
      const { off, normals, pts } = offsetPts(e, lid);
      const st = e.lines[lid];
      for (let i = 1; i < pts.length; i++) {
        trackSegments.push([pts[i - 1], pts[i]]);
      }
      const endpoints = [
        [e.a, pts[0], normals[0], pts[1]],
        [e.b, pts.at(-1), normals.at(-1), pts.at(-2)],
      ];
      for (const [id, v, n, dir] of endpoints) {
        if (!places.has(id)) places.set(id, []);
        places.get(id).push({ l: lid, v, n, off, bundle: e.order.length, dir, status: st });
      }
    }
  }

  // 1. Schematic Water Layer (River Clyde / Firth of Clyde)
  const waterParts = [];
  if (options.water && Array.isArray(P.water) && P.water.length) {
    const casings = [];
    const fills = [];
    const waterLabels = [];
    const borderStroke = Math.max(1.4, 2.2 * scale);

    for (const wf of P.water) {
      if (!Array.isArray(wf.points) || wf.points.length < 2) continue;
      const rad = (wf.radius ?? 45) * scale;
      if (wf.kind === 'polygon' || wf.kind === 'estuary') {
        const d = roundedPath(wf.points, rad, true);
        casings.push(`<path d="${d}" fill="#85c1e5" stroke="#85c1e5" stroke-width="${(borderStroke * 2).toFixed(2)}" stroke-linejoin="round"/>`);
        fills.push(`<path d="${d}" fill="#d6effb" stroke="none"/>`);
      } else {
        const rw = (wf.width || 22) * scale;
        const d = roundedPath(wf.points, rad, false);
        casings.push(`<path d="${d}" fill="none" stroke="#85c1e5" stroke-width="${(rw + borderStroke * 2).toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>`);
        fills.push(`<path d="${d}" fill="none" stroke="#d6effb" stroke-width="${rw.toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>`);
      }
      if (wf.label && wf.label.text) {
        const lx = wf.label.x;
        const ly = wf.label.y;
        const ang = wf.label.angle || 0;
        const lsz = (wf.label.size || 13.5) * scale;
        waterLabels.push(
          `<text x="0" y="0" transform="translate(${lx.toFixed(1)} ${ly.toFixed(1)}) rotate(${ang})" ` +
          `text-anchor="middle" dominant-baseline="central" font-family="${FONT_STACK}" font-style="italic" ` +
          `font-size="${lsz.toFixed(2)}" letter-spacing="${(1.1 * scale).toFixed(2)}" fill="#2b739e">${esc(wf.label.text)}</text>`
        );
      }
    }
    waterParts.push(`<g id="waterLayer">${casings.join('')}${fills.join('')}${waterLabels.join('')}</g>`);
  }

  // 2. Continuous Radiused Route Tracks
  const joinChain = (chain, pts) => {
    if (!chain.length) return pts.slice();
    const p = chain.at(-1);
    const q = pts[0];
    if (Math.hypot(p[0] - q[0], p[1] - q[1]) < 0.3) return chain.concat(pts.slice(1));
    const prevPt = chain.at(-2);
    const nextPt = pts[1];
    const len1 = Math.hypot(p[0] - prevPt[0], p[1] - prevPt[1]);
    const len2 = Math.hypot(nextPt[0] - q[0], nextPt[1] - q[1]);
    const d1 = unitVec(prevPt, p);
    const d2 = unitVec(q, nextPt);
    const cross = d1[0] * d2[1] - d1[1] * d2[0];
    if (Math.abs(cross) > 0.05) {
      const t = ((q[0] - p[0]) * d2[1] - (q[1] - p[1]) * d2[0]) / cross;
      const x = [p[0] + d1[0] * t, p[1] + d1[1] * t];
      const s = (x[0] - q[0]) * d2[0] + (x[1] - q[1]) * d2[1];
      if (Math.abs(t) < 42 * scale && t > -len1 * 0.85 && s < len2 * 0.85) {
        return chain.slice(0, -1).concat([x], pts.slice(1));
      }
    }
    const j = Math.min(Math.hypot(q[0] - p[0], q[1] - p[1]) / 2, len1 * 0.45, len2 * 0.45);
    return chain.slice(0, -1).concat(
      [
        [p[0] - d1[0] * j, p[1] - d1[1] * j],
        [q[0] + d2[0] * j, q[1] + d2[1] * j],
      ],
      pts.slice(1)
    );
  };

  const edgeOf = (a, b) =>
    edges.get(JSON.stringify(S[a].x > S[b].x || (S[a].x === S[b].x && S[a].y > S[b].y) ? [b, a] : [a, b]));

  const statusOrder = { proposal: 0, limited: 1, open: 2 };
  const routeParts = [];
  const cornerPts = new Map();
  const sortedRoutes = activeRoutes
    .slice()
    .sort((a, b) => statusOrder[a.status || 'open'] - statusOrder[b.status || 'open']);

  for (const r of sortedRoutes) {
    let chain = [];
    let chainStops = [];
    const c = lineColor(r.line);
    const st = r.status || 'open';
    const dimmed = options.highlightLine && options.highlightLine !== r.line;
    const opAttr = dimmed ? ' opacity="0.2"' : '';

    const flush = () => {
      if (chain.length >= 2) {
        const d = roundedPath(chain, cornerRadius, false);
        routeParts.push(drawStatusTrack(d, c, w, st, opAttr, lineStyle(r.line)));

        // Record exact Bezier midpoint and perpendicular normal for any station sitting on a rounded corner
        const pts = chain.filter((v, i) => !i || Math.hypot(v[0] - chain[i - 1][0], v[1] - chain[i - 1][1]) > 0.2);
        if (pts.length >= 3 && chainStops.length) {
          const corners = [pts[0]];
          for (let i = 1; i < pts.length - 1; i++) {
            const u = unitVec(corners.at(-1), pts[i]);
            const v = unitVec(pts[i], pts[i + 1]);
            if (Math.abs(u[0] * v[1] - u[1] * v[0]) < 0.01 && u[0] * v[0] + u[1] * v[1] > 0) continue;
            corners.push(pts[i]);
          }
          corners.push(pts.at(-1));

          const uniqStops = [...new Set(chainStops)].filter(sid => S[sid] && S[sid].kind !== 'via');
          for (let k = 1; k < corners.length - 1; k++) {
            const A = corners[k - 1];
            const B = corners[k];
            const C = corners[k + 1];
            const rFillet = Math.min(
              cornerRadius,
              Math.hypot(B[0] - A[0], B[1] - A[1]) / 2,
              Math.hypot(C[0] - B[0], C[1] - B[1]) / 2
            );
            const u = unitVec(A, B);
            const v = unitVec(B, C);
            const pIn = [B[0] - u[0] * rFillet, B[1] - u[1] * rFillet];
            const pOut = [B[0] + v[0] * rFillet, B[1] + v[1] * rFillet];
            const M = [
              0.25 * pIn[0] + 0.5 * B[0] + 0.25 * pOut[0],
              0.25 * pIn[1] + 0.5 * B[1] + 0.25 * pOut[1],
            ];
            const T = unitVec(pIn, pOut);
            const N = [-T[1], T[0]];

            let bestSid = null;
            let bestDist = 22 * scale;
            for (const sid of uniqStops) {
              const sp = pos(sid);
              const dist = Math.hypot(sp[0] - B[0], sp[1] - B[1]);
              if (dist < bestDist) {
                bestDist = dist;
                bestSid = sid;
              }
            }
            if (bestSid) {
              if (!cornerPts.has(bestSid)) cornerPts.set(bestSid, new Map());
              cornerPts.get(bestSid).set(r.line, { M, N });
            }
          }
        }
      }
      chain = [];
      chainStops = [];
    };

    for (let i = 1; i < r.stops.length; i++) {
      const a = r.stops[i - 1];
      const b = r.stops[i];
      const e = a !== b && edgeOf(a, b);
      if (!e || e.ps.length < 2) {
        flush();
        continue;
      }
      if (!chainStops.length) chainStops.push(a);
      chainStops.push(b);
      let pts = offsetPts(e, r.line).pts;
      if (a !== e.a) pts = pts.slice().reverse();
      chain = joinChain(chain, pts);
    }
    flush();
  }

  // 3. Stations, Fused White "Barbell / Stadium" Interchanges, Ticks & Continuation Arrows
  const activeLinks = (P.links || []).filter(([a, b]) => seen.has(a) && seen.has(b));
  const linkedIds = new Set();
  const internalLinkedIds = new Set();
  for (const [a, b, kind] of activeLinks) {
    linkedIds.add(a);
    linkedIds.add(b);
    if (kind !== 'walk') {
      internalLinkedIds.add(a);
      internalLinkedIds.add(b);
    }
  }

  const walkLinkSvg = [];
  const stadiumBlackSvg = [];
  const stadiumWhiteSvg = [];
  const ringAnchors = new Map();

  for (const [a, b, kind] of activeLinks) {
    if (kind !== 'walk') {
      const pa = pos(a);
      const pb = pos(b);
      stadiumBlackSvg.push(strokeLine(pa, pb, '#141920', dumbbellBlack, 'stroke-linecap="round"'));
      stadiumWhiteSvg.push(strokeLine(pa, pb, '#ffffff', dumbbellWhite, 'stroke-linecap="round"'));
    }
  }

  const symbolLayer = [];
  const hitLayer = [];
  const occupiedZones = [];
  const deferredTicks = new Map();
  const effectiveKinds = new Map();

  const sortOrder = s => (s.kind === 'ring' ? 0 : s.kind === 'arrow' ? 1 : 2);
  for (const s of activeStops.slice().sort((a, b) => sortOrder(a) - sortOrder(b))) {
    const id = s.id;
    const [x, y] = pos(id);
    const isSelected = options.selectedId === id;

    if (s.kind === 'via') {
      let handle = '';
      if (isSelected) {
        handle = `<circle cx="${x}" cy="${y}" r="${(R * 1.45).toFixed(2)}" fill="#d97706" fill-opacity="0.22" stroke="#d97706" stroke-width="${(2 * scale).toFixed(2)}"/>`;
      } else if (options.showVias) {
        handle = `<circle cx="${x}" cy="${y}" r="${(4.6 * scale).toFixed(2)}" fill="#ffffff" fill-opacity="0.88" stroke="#b45309" stroke-width="${(1.5 * scale).toFixed(2)}"/>`;
      }
      hitLayer.push(
        `<g data-station="${esc(id)}" data-via="true" style="cursor:move">` +
        `<title>Bend point (${x}, ${y})</title>${handle}` +
        `<circle cx="${x}" cy="${y}" r="${Math.max(8, R * 1.15).toFixed(2)}" fill="transparent" stroke="none"/></g>`
      );
      continue;
    }

    const pr = places.get(id) || [];
    const ent = pr.slice().sort((a, b) => b.bundle - a.bundle);
    const stationCalls = calls.get(id) || new Set();
    const isRing = !s.closed && (linkedIds.has(id) || s.kind === 'ring' || (s.kind === 'auto' && stationCalls.size > 1 && (ent[0]?.bundle || 1) < 2));
    const effKind = s.closed ? 'closed' : s.kind === 'arrow' && !linkedIds.has(id) ? 'arrow' : isRing ? 'ring' : 'tick';
    effectiveKinds.set(id, effKind);

    let markSvg = '';
    let hitRadius = Math.max(10, R + 3 * scale);

    if (effKind === 'arrow' && ent.length) {
      const seenArrows = new Set();
      const arrows = [];
      for (const e of ent) {
        const key = `${e.l}:${e.v[0].toFixed(1)},${e.v[1].toFixed(1)}`;
        if (!seenArrows.has(key)) {
          seenArrows.add(key);
          arrows.push(e);
        }
      }
      // Uniform full-size continuation chevron across single- and multi-track termini
      const dStr = 'M -13.5 -8.2 L 0.5 0 L -13.5 8.2';
      const sw = '4.2';
      let sumX = 0;
      let sumY = 0;
      let sumDx = 0;
      let sumDy = 0;
      const colors = new Set();
      for (const e of arrows) {
        sumX += e.v[0];
        sumY += e.v[1];
        const u = unitVec(e.dir, e.v);
        sumDx += u[0];
        sumDy += u[1];
        colors.add(lineColor(e.l));
      }
      const cx = sumX / arrows.length;
      const cy = sumY / arrows.length;
      const dirLen = Math.hypot(sumDx, sumDy) || 1;
      const ux = sumDx / dirLen;
      const uy = sumDy / dirLen;
      const tipShift = arrows.length > 1 ? 5.5 * scale : 0;
      const ax = cx + ux * tipShift;
      const ay = cy + uy * tipShift;
      const ang = (Math.atan2(uy, ux) * 180) / Math.PI;
      const arrowColor = colors.size === 1 ? [...colors][0] : '#142f4b';
      markSvg += `<path d="${dStr}" transform="translate(${ax.toFixed(2)} ${ay.toFixed(2)}) rotate(${ang.toFixed(2)}) scale(${scale.toFixed(4)})" fill="none" stroke="${arrowColor}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"/>`;
      occupiedZones.push([ax - R - 4, ay - R - 4, ax + R + 4, ay + R + 4]);
    } else if (effKind === 'ring') {
      // Uniform standard O-interchange ring size across the whole map (~3.0x track width, Feb 2000 Tube proportions):
      // 1-2 parallel tracks share a single standard O; 3+ parallel tracks render as a pinched Beck O-O dumbbell.
      const rInner = ringInner;
      const rOuter = ringOuter;

      if (internalLinkedIds.has(id) || !ent.length || ent[0].bundle < 2) {
        stadiumBlackSvg.push(`<circle cx="${x.toFixed(2)}" cy="${y.toFixed(2)}" r="${rOuter.toFixed(2)}" fill="#141920"/>`);
        stadiumWhiteSvg.push(`<circle cx="${x.toFixed(2)}" cy="${y.toFixed(2)}" r="${rInner.toFixed(2)}" fill="#ffffff"/>`);
        ringAnchors.set(id, [[x, y]]);
        hitRadius = Math.max(hitRadius, rOuter + 2 * scale);
        occupiedZones.push([x - rOuter - 2, y - rOuter - 2, x + rOuter + 2, y + rOuter + 2]);
      } else {
        const maxBundle = ent[0].bundle;
        const cpMap = cornerPts.get(id);
        const ref = ent.find(e => e.bundle === maxBundle && !cpMap?.has(e.l)) || ent[0];
        const refCp = cpMap?.get(ref.l);
        const axisN = refCp ? refCp.N : ref.n;
        const origin = refCp ? refCp.M : [x, y];
        const sameBundle = refCp
          ? ent.filter(e => Math.abs(e.n[0] * ref.n[0] + e.n[1] * ref.n[1]) > 0.99 || cpMap.has(e.l))
          : ent.filter(e => Math.abs(e.n[0] * ref.n[0] + e.n[1] * ref.n[1]) > 0.99);
        let minP = Infinity;
        let maxP = -Infinity;
        for (const e of sameBundle) {
          const pt = refCp ? (cpMap?.get(e.l)?.M || e.v) : e.v;
          const proj = (pt[0] - origin[0]) * axisN[0] + (pt[1] - origin[1]) * axisN[1];
          if (proj < minP) minP = proj;
          if (proj > maxP) maxP = proj;
        }
        if (!Number.isFinite(minP)) {
          minP = 0;
          maxP = 0;
        }
        const pMin = [origin[0] + axisN[0] * minP, origin[1] + axisN[1] * minP];
        const pMax = [origin[0] + axisN[0] * maxP, origin[1] + axisN[1] * maxP];
        const pMid = [(pMin[0] + pMax[0]) / 2, (pMin[1] + pMax[1]) / 2];
        const span = Math.hypot(pMax[0] - pMin[0], pMax[1] - pMin[1]);
        if (span <= gap * 1.15) {
          // Single standard O centered cleanly over 1-2 parallel tracks (no stretched pill)
          stadiumBlackSvg.push(`<circle cx="${pMid[0].toFixed(2)}" cy="${pMid[1].toFixed(2)}" r="${rOuter.toFixed(2)}" fill="#141920"/>`);
          stadiumWhiteSvg.push(`<circle cx="${pMid[0].toFixed(2)}" cy="${pMid[1].toFixed(2)}" r="${rInner.toFixed(2)}" fill="#ffffff"/>`);
          ringAnchors.set(id, [pMid]);
          hitRadius = Math.max(hitRadius, rOuter + 2 * scale);
          occupiedZones.push([pMid[0] - rOuter - 2, pMid[1] - rOuter - 2, pMid[0] + rOuter + 2, pMid[1] + rOuter + 2]);
        } else {
          // 3+ parallel tracks: consistent Beck O-O dumbbell matching explicit internal links
          stadiumBlackSvg.push(
            strokeLine(pMin, pMax, '#141920', dumbbellBlack, 'stroke-linecap="round"'),
            `<circle cx="${pMin[0].toFixed(2)}" cy="${pMin[1].toFixed(2)}" r="${rOuter.toFixed(2)}" fill="#141920"/>`,
            `<circle cx="${pMax[0].toFixed(2)}" cy="${pMax[1].toFixed(2)}" r="${rOuter.toFixed(2)}" fill="#141920"/>`
          );
          stadiumWhiteSvg.push(
            strokeLine(pMin, pMax, '#ffffff', dumbbellWhite, 'stroke-linecap="round"'),
            `<circle cx="${pMin[0].toFixed(2)}" cy="${pMin[1].toFixed(2)}" r="${rInner.toFixed(2)}" fill="#ffffff"/>`,
            `<circle cx="${pMax[0].toFixed(2)}" cy="${pMax[1].toFixed(2)}" r="${rInner.toFixed(2)}" fill="#ffffff"/>`
          );
          ringAnchors.set(id, [pMin, pMax]);
          hitRadius = Math.max(hitRadius, rOuter + span / 2 + 2 * scale);
          occupiedZones.push([
            Math.min(pMin[0], pMax[0]) - rOuter - 2,
            Math.min(pMin[1], pMax[1]) - rOuter - 2,
            Math.max(pMin[0], pMax[0]) + rOuter + 2,
            Math.max(pMin[1], pMax[1]) + rOuter + 2,
          ]);
        }
      }
    } else if (effKind === 'closed' && ent.length) {
      // Classic TfL Tube temporarily-closed station marker: white-haloed bold red X across the track
      const ref = ent[0];
      const bundle = ent.filter(
        e => e.bundle === ref.bundle && Math.abs(e.n[0] - ref.n[0]) < 0.001 && Math.abs(e.n[1] - ref.n[1]) < 0.001
      );
      const offs = bundle.map(e => e.off);
      const midOff = offs.length ? (Math.min(...offs) + Math.max(...offs)) / 2 : 0;
      const cx = x + ref.n[0] * midOff;
      const cy = y + ref.n[1] * midOff;
      const arm = Math.max(7.2 * scale, ((offs.length ? Math.max(...offs) - Math.min(...offs) : 0) * 0.45) + 5.2 * scale);
      const d1a = [cx - arm, cy - arm];
      const d1b = [cx + arm, cy + arm];
      const d2a = [cx - arm, cy + arm];
      const d2b = [cx + arm, cy - arm];
      markSvg +=
        strokeLine(d1a, d1b, '#ffffff', 6.8 * scale, 'stroke-linecap="round"') +
        strokeLine(d2a, d2b, '#ffffff', 6.8 * scale, 'stroke-linecap="round"') +
        strokeLine(d1a, d1b, '#c8102e', 3.2 * scale, 'stroke-linecap="round"') +
        strokeLine(d2a, d2b, '#c8102e', 3.2 * scale, 'stroke-linecap="round"');
      occupiedZones.push([cx - arm - 3, cy - arm - 3, cx + arm + 3, cy + arm + 3]);
    } else if (stationCalls.size && ent.length) {
      // Classic Feb 2000 Beck / Tube map line-coloured ticks (never black bars; double-lines keep hollow white core unbroken)
      const ref = ent[0];
      const bundle = ent.filter(
        e => e.bundle === ref.bundle && Math.abs(e.n[0] - ref.n[0]) < 0.001 && Math.abs(e.n[1] - ref.n[1]) < 0.001
      );
      const byLane = new Map(bundle.map(e => [e.off, e]));
      let lanes = [...byLane.values()].sort((a, b) => a.off - b.off);
      let tickOrigin = [x, y];
      let tickN = ref.n;

      const cpMap = cornerPts.get(id);
      const callingCorner = cpMap && lanes.find(l => stationCalls.has(l.l) && cpMap.has(l.l));
      if (callingCorner) {
        const refCp = cpMap.get(callingCorner.l);
        tickOrigin = refCp.M;
        tickN = refCp.N;
        lanes = lanes
          .map(lane => {
            const cp = cpMap.get(lane.l);
            const projOff = cp
              ? (cp.M[0] - tickOrigin[0]) * tickN[0] + (cp.M[1] - tickOrigin[1]) * tickN[1]
              : lane.off - callingCorner.off;
            return { ...lane, off: projOff };
          })
          .sort((a, b) => a.off - b.off);
      }

      const tickProtrusion = w * 0.5 + 5.2 * scale;
      const tickW = 4.2 * scale;
      const n = tickN;
      const drawLaneTick = (fromOff, toOff, lid) =>
        strokeLine(
          [tickOrigin[0] + n[0] * fromOff, tickOrigin[1] + n[1] * fromOff],
          [tickOrigin[0] + n[0] * toOff, tickOrigin[1] + n[1] * toOff],
          lineColor(lid),
          tickW,
          'stroke-linecap="butt"'
        );
      const innerStart = (lane, dirSign) => lane.off + (lineStyle(lane.l) === 'double' ? dirSign * (w * 0.22) : 0);

      for (let i = 0; i < lanes.length; i++) {
        if (!stationCalls.has(lanes[i].l)) continue;
        let j = i;
        while (j + 1 < lanes.length && stationCalls.has(lanes[j + 1].l)) j++;

        const isSingleTerminus =
          lanes.length === 1 &&
          i === j &&
          ent.filter(e => e.l === lanes[0].l).length === 1;

        if (isSingleTerminus) {
          // Classic Beck flat "T" terminus end-bar extending symmetrically on both sides of the track
          const barHalf = w * 0.5 + 5.0 * scale;
          const barW = 4.6 * scale;
          const lo = lanes[0].off;
          markSvg += strokeLine(
            [tickOrigin[0] + n[0] * (lo - barHalf), tickOrigin[1] + n[1] * (lo - barHalf)],
            [tickOrigin[0] + n[0] * (lo + barHalf), tickOrigin[1] + n[1] * (lo + barHalf)],
            lineColor(lanes[0].l),
            barW,
            'stroke-linecap="butt"'
          );
          i = j;
          continue;
        }

        const lv = {
          N: [0, -1],
          S: [0, 1],
          E: [1, 0],
          W: [-1, 0],
          NE: [1, -1],
          NW: [-1, -1],
          SE: [1, 1],
          SW: [-1, 1],
        }[s.label];
        const towardNeg = lv && lv[0] * tickN[0] + lv[1] * tickN[1] < -0.01;

        if (lanes.length === 1 && !lv) {
          deferredTicks.set(id, {
            idx: symbolLayer.length,
            x: tickOrigin[0],
            y: tickOrigin[1],
            n: tickN,
            off: lanes[0].off,
            innerOff: lineStyle(lanes[0].l) === 'double' ? w * 0.22 : 0,
            c: lineColor(lanes[0].l),
            protrusion: tickProtrusion,
            tickW,
          });
          markSvg += '@@TICK@@';
          i = j;
          continue;
        }

        if (lanes.length === 1) {
          const sg = towardNeg ? -1 : 1;
          markSvg += drawLaneTick(innerStart(lanes[0], sg), lanes[0].off + sg * tickProtrusion, lanes[0].l);
        } else if (i === 0 && j === lanes.length - 1) {
          // All parallel lines call: classic Beck opposed outward line-coloured ticks (never black)
          markSvg += drawLaneTick(innerStart(lanes[0], -1), lanes[0].off - tickProtrusion, lanes[0].l);
          markSvg += drawLaneTick(innerStart(lanes[j], 1), lanes[j].off + tickProtrusion, lanes[j].l);
          // For 3+ parallel calling lanes, add subtle in-lane colour bridge ticks for middle lanes
          for (let k = 1; k < j; k++) {
            markSvg += drawLaneTick(lanes[k].off - w * 0.45, lanes[k].off + w * 0.45, lanes[k].l);
          }
        } else if (i === 0 && j < lanes.length - 1) {
          // Outer '-' subset calls: outermost lane protrudes '-', inner calling lanes bridge cleanly in their own colour
          markSvg += drawLaneTick(innerStart(lanes[0], -1), lanes[0].off - tickProtrusion, lanes[0].l);
          for (let k = 1; k <= j; k++) {
            markSvg += drawLaneTick(innerStart(lanes[k], -1), lanes[k - 1].off + w * 0.46, lanes[k].l);
          }
        } else if (j === lanes.length - 1 && i > 0) {
          // Outer '+' subset calls: outermost lane protrudes '+', inner calling lanes bridge cleanly in their own colour
          markSvg += drawLaneTick(innerStart(lanes[j], 1), lanes[j].off + tickProtrusion, lanes[j].l);
          for (let k = i; k < j; k++) {
            markSvg += drawLaneTick(innerStart(lanes[k], 1), lanes[k + 1].off - w * 0.46, lanes[k].l);
          }
        } else {
          // Interior-only subset of 3+ bundle: mark each calling lane cleanly without crossing neighbours
          for (let k = i; k <= j; k++) {
            markSvg += drawLaneTick(lanes[k].off - w * 0.45, lanes[k].off + w * 0.45, lanes[k].l);
          }
        }
        i = j;
      }
      occupiedZones.push([tickOrigin[0] - R - 2, tickOrigin[1] - R - 2, tickOrigin[0] + R + 2, tickOrigin[1] + R + 2]);
    }

    if (markSvg) symbolLayer.push(markSvg);
    const halo = isSelected
      ? `<circle class="selection-halo" cx="${x.toFixed(2)}" cy="${y.toFixed(2)}" r="${(hitRadius + 3.5 * scale).toFixed(2)}" fill="#f59e0b" fill-opacity="0.18" stroke="#d97706" stroke-width="${(2.2 * scale).toFixed(2)}"/>`
      : '';
    hitLayer.push(
      `<g data-station="${esc(id)}" class="${isSelected ? 'selected' : ''}" style="cursor:grab">` +
      `<title>${esc(s.name || s.id)}</title>${halo}` +
      `<circle cx="${x.toFixed(2)}" cy="${y.toFixed(2)}" r="${hitRadius.toFixed(2)}" fill="transparent" stroke="none"/></g>`
    );
  }

  // Anchor out-of-station walk links to the closest interchange circle center on each end
  for (const [a, b, kind] of activeLinks) {
    if (kind !== 'walk') continue;
    const ptsA = ringAnchors.get(a) || [pos(a)];
    const ptsB = ringAnchors.get(b) || [pos(b)];
    let bestPa = ptsA[0];
    let bestPb = ptsB[0];
    let bestDist = Infinity;
    for (const pa of ptsA) {
      for (const pb of ptsB) {
        const d = Math.hypot(pa[0] - pb[0], pa[1] - pb[1]);
        if (d < bestDist) {
          bestDist = d;
          bestPa = pa;
          bestPb = pb;
        }
      }
    }
    walkLinkSvg.push(
      strokeLine(
        bestPa,
        bestPb,
        '#182028',
        2.4 * scale,
        `stroke-dasharray="${(4.4 * scale).toFixed(2)} ${(3.2 * scale).toFixed(2)}" stroke-linecap="round"`
      )
    );
  }

  // 4. Typography, Label Collision Solver, Dagger (†) Superscripts, Closed Markers & Mode Badges
  const labelLayer = [];
  const usedBadgesOnMap = new Set();
  let anyDaggerOnMap = false;
  let anyClosedOnMap = false;

  // Place explicit-side labels first so auto labels route cleanly around pinned labels!
  const labelOrder = activeStops
    .filter(s => s.kind !== 'via' && s.name)
    .sort((a, b) => {
      const aPinned = a.label && a.label !== 'auto' ? 0 : 1;
      const bPinned = b.label && b.label !== 'auto' ? 0 : 1;
      if (aPinned !== bPinned) return aPinned - bPinned;
      return sortOrder(a) - sortOrder(b);
    });

  for (const s of labelOrder) {
    const effKind = effectiveKinds.get(s.id) || s.kind;
    const isClosed = effKind === 'closed';
    if (isClosed) anyClosedOnMap = true;
    const bold = effKind === 'ring' || effKind === 'arrow';
    const sz = effKind === 'arrow' ? f * 0.92 : f;
    const lineH = sz * 1.07;

    // Determine whether station receives the 2000s Tube limited-service cross/dagger (†)
    const stSet = callStatuses.get(s.id);
    const allCallsLimited = Boolean(stSet && stSet.size > 0 && [...stSet].every(st => st === 'limited'));
    const hasDagger = !isClosed && effKind !== 'arrow' && (Boolean(s.limited) || allCallsLimited);
    if (hasDagger) anyDaggerOnMap = true;

    // Wrap long multi-word names cleanly into 2 balanced rows
    let rows = [s.name];
    if (s.name.length >= 16 && s.name.includes(' ')) {
      const words = s.name.split(' ');
      let splitIdx = 1;
      let bestDiff = Infinity;
      for (let i = 1; i < words.length; i++) {
        const leftLen = words.slice(0, i).join(' ').length;
        const rightLen = words.slice(i).join(' ').length;
        const diff = Math.abs(leftLen - rightLen);
        if (diff < bestDiff) {
          bestDiff = diff;
          splitIdx = i;
        }
      }
      rows = [words.slice(0, splitIdx).join(' '), words.slice(splitIdx).join(' ')];
    }

    // Append dagger/closed glyph to final row for measurement
    const displayRows = rows.slice();
    if (hasDagger) {
      displayRows[displayRows.length - 1] += '†';
    } else if (isClosed) {
      displayRows[displayRows.length - 1] += ' ×';
    }

    const badges = Array.isArray(s.badges) ? s.badges : [];
    badges.forEach(b => usedBadgesOnMap.add(b));
    const badgeSize = sz * 0.98;
    const badgeGap = 3.2 * scale;
    const totalBadgeW = badges.length ? badges.length * (badgeSize + badgeGap) + 1.5 * scale : 0;

    const rowWidths = displayRows.map((t, idx) => estimateTextWidth(t, sz, bold) + (idx === 0 ? totalBadgeW : 0));
    const blockW = Math.max(...rowWidths);
    const blockH = sz + (displayRows.length - 1) * lineH;
    const x = s.x;
    const y = s.y;

    const choice = s.label || 'auto';
    const candidateDirs = choice === 'auto' ? ['NE', 'SE', 'NW', 'SW', 'E', 'W', 'N', 'S'] : [choice];
    const dists = (effKind === 'ring' ? [17.5, 24.5, 33, 45] : [13.5, 20.5, 28.5, 41]).map(d => d * scale);

    let best = null;
    for (const dist of dists) {
      for (const dir of candidateDirs) {
        let anchor = 'start';
        let anchorX = x;
        let boxLeft = x;
        if (dir.includes('E')) {
          anchor = 'start';
          anchorX = x + dist;
          boxLeft = anchorX;
        } else if (dir.includes('W')) {
          anchor = 'end';
          anchorX = x - dist;
          boxLeft = anchorX - blockW;
        } else {
          anchor = 'middle';
          anchorX = x;
          boxLeft = x - blockW / 2;
        }

        let boxTop = y - blockH / 2;
        if (dir.includes('N')) boxTop = y - dist - blockH + (dir.length === 2 ? sz * 0.22 : 0);
        else if (dir.includes('S')) boxTop = y + dist - (dir.length === 2 ? sz * 0.22 : 0);

        const pad = 1.8 * scale;
        const box = [boxLeft - pad, boxTop - pad, boxLeft + blockW + pad, boxTop + blockH + pad];
        let cost = dist * 1.55 + candidateDirs.indexOf(dir) * 0.85;

        for (const z of occupiedZones) cost += boxOverlapArea(box, z) * 7.5;
        for (const [p, q] of trackSegments) {
          if (boxHitsSegment(box, p, q)) cost += 420;
        }
        if (box[0] < rawMinX + 10 || box[1] < rawMinY + 10 || box[2] > rawMaxX - 10 || box[3] > rawMaxY - 10) {
          cost += 4500;
        }
        if (!best || cost < best.cost) {
          best = { cost, box, anchor, anchorX, firstBaselineY: boxTop + sz * 0.82, dir };
        }
      }
    }

    occupiedZones.push(best.box);

    // Resolve deferred single-lane tick direction toward placed label
    const dt = deferredTicks.get(s.id);
    if (dt) {
      const cx = (best.box[0] + best.box[2]) / 2 - dt.x;
      const cy = (best.box[1] + best.box[3]) / 2 - dt.y;
      const sg = cx * dt.n[0] + cy * dt.n[1] < 0 ? -1 : 1;
      const n = dt.n;
      const startOff = dt.off + sg * (dt.innerOff || 0);
      symbolLayer[dt.idx] = symbolLayer[dt.idx].replace(
        '@@TICK@@',
        strokeLine(
          [dt.x + n[0] * startOff, dt.y + n[1] * startOff],
          [dt.x + n[0] * (dt.off + sg * dt.protrusion), dt.y + n[1] * (dt.off + sg * dt.protrusion)],
          dt.c,
          dt.tickW,
          'stroke-linecap="butt"'
        )
      );
      deferredTicks.delete(s.id);
    }

    // Render multi-line text + optional dagger superscript / closed red cross + transport badges
    const textEls = rows.map((rowText, idx) => {
      const by = best.firstBaselineY + idx * lineH;
      const isLast = idx === rows.length - 1;
      const italicAttr = effKind === 'arrow' || isClosed ? ' font-style="italic"' : '';
      const fill = effKind === 'arrow' ? '#23496d' : isClosed ? '#52657a' : '#13293d';
      if (isClosed) {
        const strikeAttr = ' text-decoration="line-through"';
        const suffix = isLast
          ? `<tspan dx="${(2.2 * scale).toFixed(2)}" fill="#c8102e" font-style="normal" font-weight="700" text-decoration="none">×</tspan>`
          : '';
        return (
          `<text x="${best.anchorX.toFixed(2)}" y="${by.toFixed(2)}" text-anchor="${best.anchor}" ` +
          `font-family="${FONT_STACK}" font-size="${sz.toFixed(2)}" font-weight="400" fill="${fill}"${italicAttr}>` +
          `<tspan${strikeAttr}>${esc(rowText)}</tspan>${suffix}</text>`
        );
      }
      if (isLast && hasDagger) {
        return (
          `<text x="${best.anchorX.toFixed(2)}" y="${by.toFixed(2)}" text-anchor="${best.anchor}" ` +
          `font-family="${FONT_STACK}" font-size="${sz.toFixed(2)}" font-weight="${bold ? '600' : '400'}" fill="${fill}"${italicAttr}>` +
          `${esc(rowText)}<tspan dx="${(1.1 * scale).toFixed(2)}" dy="${(-sz * 0.26).toFixed(2)}" font-size="${(sz * 0.76).toFixed(2)}" font-weight="600">†</tspan></text>`
        );
      }
      return txt(best.anchorX, by, rowText, sz, bold, best.anchor, fill, italicAttr);
    });

    // Place mode badges neatly beside the first row on the outer side of the label
    const badgeEls = [];
    if (badges.length) {
      const row0Text = rows[0] + (rows.length === 1 && hasDagger ? '†' : '');
      const row0W = estimateTextWidth(row0Text, sz, bold);
      const badgeY = best.firstBaselineY - sz * 0.80;
      let startBx;
      if (best.anchor === 'end') {
        startBx = best.anchorX - row0W - totalBadgeW;
      } else if (best.anchor === 'middle') {
        startBx = best.anchorX + row0W / 2 + badgeGap;
      } else {
        startBx = best.anchorX + row0W + badgeGap;
      }
      badges.forEach((bKind, bIdx) => {
        badgeEls.push(renderBadgeGlyph(bKind, startBx + bIdx * (badgeSize + badgeGap), badgeY, badgeSize));
      });
    }

    labelLayer.push(
      `<g data-station="${esc(s.id)}" style="cursor:grab">${textEls.join('')}${badgeEls.join('')}</g>`
    );
  }

  for (const dt of deferredTicks.values()) {
    const n = dt.n;
    const startOff = dt.off + (dt.innerOff || 0);
    symbolLayer[dt.idx] = symbolLayer[dt.idx].replace(
      '@@TICK@@',
      strokeLine(
        [dt.x + n[0] * startOff, dt.y + n[1] * startOff],
        [dt.x + n[0] * (dt.off + dt.protrusion), dt.y + n[1] * (dt.off + dt.protrusion)],
        dt.c,
        dt.tickW,
        'stroke-linecap="butt"'
      )
    );
  }

  // Expand raw bounds slightly if any placed labels extended past initial margin
  for (const z of occupiedZones) {
    rawMinX = Math.min(rawMinX, z[0] - 24 * scale);
    rawMaxX = Math.max(rawMaxX, z[2] + 24 * scale);
    rawMinY = Math.min(rawMinY, z[1] - 24 * scale);
    rawMaxY = Math.max(rawMaxY, z[3] + 24 * scale);
  }

  // 5. Boxed 2000s Tube Key / Legend Cartouche & Proportional Sheet Framing
  const orient = P.orientation || 'landscape';
  const targetAspect =
    orient === 'portrait'
      ? A3_PORTRAIT_ASPECT
      : orient === 'square'
      ? SQUARE_ASPECT
      : orient === 'auto'
      ? null
      : A3_ASPECT;
  const activeLineIds = Object.keys(L).filter(lid => activeRoutes.some(r => r.line === lid));
  const hasDoubleLine = activeLineIds.some(lid => lineStyle(lid) === 'double');
  const hasLimitedRoute = activeRoutes.some(r => r.status === 'limited');
  const hasProposalRoute = activeRoutes.some(r => r.status === 'proposal');
  const hasWalkLink = activeLinks.some(l => l[2] === 'walk');
  const hasArrow = activeStops.some(s => effectiveKinds.get(s.id) === 'arrow');

  const symItems = [
    { kind: 'interchange', label: 'Interchange / linked complex' },
  ];
  if (hasWalkLink) symItems.push({ kind: 'walk', label: 'Out-of-station walk' });
  if (hasDoubleLine) symItems.push({ kind: 'metro', label: 'Metro / light rail' });
  if (hasLimitedRoute) symItems.push({ kind: 'limited', label: 'Limited / restricted service' });
  if (anyDaggerOnMap) symItems.push({ kind: 'dagger', label: 'Restricted station calls' });
  if (anyClosedOnMap) symItems.push({ kind: 'closed', label: 'Station temporarily closed' });
  if (hasProposalRoute) symItems.push({ kind: 'proposal', label: 'Indicative proposed corridor' });
  if (hasArrow) symItems.push({ kind: 'arrow', label: 'Continues beyond diagram' });
  if (usedBadgesOnMap.has('airport')) symItems.push({ kind: 'airport', label: 'Airport connection' });
  if (usedBadgesOnMap.has('ferry')) symItems.push({ kind: 'ferry', label: 'Ferry connection' });
  if (usedBadgesOnMap.has('subway')) symItems.push({ kind: 'subway', label: 'Subway connection' });
  if (usedBadgesOnMap.has('rail')) symItems.push({ kind: 'rail', label: 'National Rail connection' });

  const lineCols = orient === 'landscape' && activeLineIds.length > 10 ? 3 : 2;
  const lineRows = Math.ceil(activeLineIds.length / lineCols);
  const symCols = 2;
  const symRows = Math.ceil(symItems.length / symCols);

  const keyPad = 15 * scale;
  const lineFontSz = 12.2 * scale;
  const symFontSz = 11.8 * scale;
  const swatchW = 36 * scale;
  const colGutter = 14 * scale;

  // Size legend columns dynamically to content so no labels clip and no horizontal space is wasted
  const lineColWidths = Array.from({ length: lineCols }, () => 170 * scale);
  activeLineIds.forEach((lid, idx) => {
    const col = idx % lineCols;
    const itemW = swatchW + estimateTextWidth(L[lid].name, lineFontSz, false) + colGutter;
    if (itemW > lineColWidths[col]) lineColWidths[col] = itemW;
  });
  const totalLineColsW = lineColWidths.reduce((a, b) => a + b, 0) - colGutter;
  const maxSymW = Math.max(
    ...symItems.map(item => 35 * scale + estimateTextWidth(item.label, symFontSz, false))
  );
  const minTitleW = Math.max(
    estimateTextWidth(P.title, 23 * scale, true),
    estimateTextWidth(P.subtitle || 'Schematic diagram  ·  not to scale', 11.4 * scale, false)
  );
  const innerKeyW = Math.max(totalLineColsW, maxSymW * symCols + colGutter, minTitleW);
  const keyW = innerKeyW + keyPad * 2;
  const rowStep = 20.5 * scale;
  const keyTitleBand = 52 * scale;
  const keyH = keyTitleBand + 20 * scale + lineRows * rowStep + 22 * scale + symRows * rowStep + keyPad;

  // Test whether the Key Cartouche fits cleanly inside an open corner of the map (preferring bottom-right, like London Tube)
  let drawW = Math.max(880, rawMaxX - rawMinX);
  let drawH = Math.max(520, rawMaxY - rawMinY);

  // Pad drawing canvas to target aspect ratio (A3 landscape or portrait) before checking corners
  if (targetAspect) {
    if (drawW / drawH < targetAspect) {
      const extraW = drawH * targetAspect - drawW;
      rawMinX -= extraW / 2;
      rawMaxX += extraW / 2;
      drawW = rawMaxX - rawMinX;
    } else {
      const extraH = drawW / targetAspect - drawH;
      rawMinY -= extraH / 2;
      rawMaxY += extraH / 2;
      drawH = rawMaxY - rawMinY;
    }
  }

  const marginInset = 24 * scale;
  const cornerCandidates = [
    // Bottom-right (classic Tube map key corner)
    [rawMaxX - marginInset - keyW, rawMaxY - marginInset - keyH],
    // Top-left
    [rawMinX + marginInset, rawMinY + marginInset],
    // Bottom-left
    [rawMinX + marginInset, rawMaxY - marginInset - keyH],
    // Top-right
    [rawMaxX - marginInset - keyW, rawMinY + marginInset],
  ];

  let chosenKeyMapBox = null;
  for (const [cx, cy] of cornerCandidates) {
    const candidate = [cx - 8 * scale, cy - 8 * scale, cx + keyW + 8 * scale, cy + keyH + 8 * scale];
    if (candidate[0] < rawMinX || candidate[1] < rawMinY || candidate[2] > rawMaxX || candidate[3] > rawMaxY) continue;
    let hits = false;
    for (const z of occupiedZones) {
      if (boxOverlapArea(candidate, z) > 0.5) {
        hits = true;
        break;
      }
    }
    if (!hits) {
      for (const [p, q] of trackSegments) {
        if (boxHitsSegment(candidate, p, q)) {
          hits = true;
          break;
        }
      }
    }
    if (!hits) {
      chosenKeyMapBox = [cx, cy];
      break;
    }
  }

  // If no open corner exists on a small/dense custom map, extend bottom of canvas to hold the Key cleanly
  if (!chosenKeyMapBox) {
    rawMaxY += keyH + marginInset * 1.4;
    drawH = rawMaxY - rawMinY;
    if (targetAspect && drawW / drawH < targetAspect) {
      const extraW = drawH * targetAspect - drawW;
      rawMinX -= extraW / 2;
      rawMaxX += extraW / 2;
      drawW = rawMaxX - rawMinX;
    }
    chosenKeyMapBox = [rawMaxX - marginInset - keyW, rawMaxY - marginInset - keyH];
  }

  const W = Math.round(drawW);
  const H = Math.round(drawH);
  const kx = chosenKeyMapBox[0] - rawMinX;
  const ky = chosenKeyMapBox[1] - rawMinY;

  // Build boxed Key & Title Cartouche (Feb 2000 London Underground pocket map style)
  const cartouche = [];
  cartouche.push(
    `<rect x="${kx.toFixed(1)}" y="${ky.toFixed(1)}" width="${keyW.toFixed(1)}" height="${keyH.toFixed(1)}" fill="#ffffff" fill-opacity="0.97" stroke="#142f4b" stroke-width="${(2.2 * scale).toFixed(2)}"/>`,
    `<rect x="${kx.toFixed(1)}" y="${ky.toFixed(1)}" width="${keyW.toFixed(1)}" height="${keyTitleBand.toFixed(1)}" fill="#142f4b"/>`,
    txt(kx + keyPad, ky + 27 * scale, P.title, 23 * scale, true, 'start', '#ffffff'),
    txt(kx + keyPad, ky + 43 * scale, P.subtitle || 'Schematic diagram  ·  not to scale', 11.4 * scale, false, 'start', '#c9dfec')
  );

  let cyCursor = ky + keyTitleBand + 17 * scale;
  cartouche.push(txt(kx + keyPad, cyCursor, 'Key to lines', 13.0 * scale, true, 'start', '#142f4b'));
  cyCursor += 6 * scale;

  const lineColOffsets = [];
  let accX = 0;
  for (let c = 0; c < lineCols; c++) {
    lineColOffsets.push(accX);
    accX += lineColWidths[c];
  }

  activeLineIds.forEach((lid, idx) => {
    const col = idx % lineCols;
    const row = Math.floor(idx / lineCols);
    const lx = kx + keyPad + lineColOffsets[col];
    const ly = cyCursor + (row + 0.72) * rowStep;
    const routesForLine = activeRoutes.filter(r => r.line === lid);
    const swatchStatus = routesForLine.every(r => r.status === 'proposal')
      ? 'proposal'
      : routesForLine.every(r => r.status === 'limited')
      ? 'limited'
      : 'open';
    const swD = `M${lx.toFixed(1)},${(ly - 4 * scale).toFixed(1)} L${(lx + 29 * scale).toFixed(1)},${(ly - 4 * scale).toFixed(1)}`;
    cartouche.push(
      drawStatusTrack(swD, lineColor(lid), w * 0.86, swatchStatus, '', lineStyle(lid)),
      txt(lx + swatchW, ly, L[lid].name, lineFontSz, false, 'start', '#13293d')
    );
  });

  cyCursor += lineRows * rowStep + 9 * scale;
  cartouche.push(
    strokeLine([kx + keyPad, cyCursor], [kx + keyW - keyPad, cyCursor], '#bfd0dc', 1 * scale),
    txt(kx + keyPad, cyCursor + 14 * scale, 'Key to symbols', 12.6 * scale, true, 'start', '#142f4b')
  );
  cyCursor += 18 * scale;

  const symColW = innerKeyW / symCols;
  symItems.forEach((item, idx) => {
    const col = idx % symCols;
    const row = Math.floor(idx / symCols);
    const sx = kx + keyPad + col * symColW;
    const sy = cyCursor + (row + 0.72) * rowStep;
    const midY = sy - 4.0 * scale;
    let icon = '';

    if (item.kind === 'interchange') {
      icon =
        strokeLine([sx + 5 * scale, midY], [sx + 23 * scale, midY], '#141920', 7.8 * scale, 'stroke-linecap="round"') +
        `<circle cx="${(sx + 5 * scale).toFixed(1)}" cy="${midY.toFixed(1)}" r="${(6.0 * scale).toFixed(2)}" fill="#141920"/>` +
        `<circle cx="${(sx + 23 * scale).toFixed(1)}" cy="${midY.toFixed(1)}" r="${(6.0 * scale).toFixed(2)}" fill="#141920"/>` +
        strokeLine([sx + 5 * scale, midY], [sx + 23 * scale, midY], '#ffffff', 3.8 * scale, 'stroke-linecap="round"') +
        `<circle cx="${(sx + 5 * scale).toFixed(1)}" cy="${midY.toFixed(1)}" r="${(3.8 * scale).toFixed(2)}" fill="#ffffff"/>` +
        `<circle cx="${(sx + 23 * scale).toFixed(1)}" cy="${midY.toFixed(1)}" r="${(3.8 * scale).toFixed(2)}" fill="#ffffff"/>`;
    } else if (item.kind === 'walk') {
      icon =
        strokeLine([sx + 5 * scale, midY], [sx + 23 * scale, midY], '#182028', 2.0 * scale, `stroke-dasharray="${(3.5 * scale).toFixed(1)} ${(2.6 * scale).toFixed(1)}"`) +
        `<circle cx="${(sx + 5 * scale).toFixed(1)}" cy="${midY.toFixed(1)}" r="${(4.8 * scale).toFixed(2)}" fill="#ffffff" stroke="#141920" stroke-width="${(1.9 * scale).toFixed(2)}"/>` +
        `<circle cx="${(sx + 23 * scale).toFixed(1)}" cy="${midY.toFixed(1)}" r="${(4.8 * scale).toFixed(2)}" fill="#ffffff" stroke="#141920" stroke-width="${(1.9 * scale).toFixed(2)}"/>`;
    } else if (item.kind === 'metro') {
      const d = `M${sx.toFixed(1)},${midY.toFixed(1)} L${(sx + 28 * scale).toFixed(1)},${midY.toFixed(1)}`;
      icon = drawStatusTrack(d, '#009a44', w * 0.86, 'open', '', 'double');
    } else if (item.kind === 'limited') {
      const d = `M${sx.toFixed(1)},${midY.toFixed(1)} L${(sx + 28 * scale).toFixed(1)},${midY.toFixed(1)}`;
      icon = drawStatusTrack(d, '#1d4ed8', w * 0.86, 'limited');
    } else if (item.kind === 'proposal') {
      const d = `M${sx.toFixed(1)},${midY.toFixed(1)} L${(sx + 28 * scale).toFixed(1)},${midY.toFixed(1)}`;
      icon = drawStatusTrack(d, '#64748b', w * 0.86, 'proposal');
    } else if (item.kind === 'dagger') {
      icon = txt(sx + 14 * scale, sy + 1 * scale, '†', 15.5 * scale, true, 'middle', '#13293d');
    } else if (item.kind === 'closed') {
      const cx = sx + 14 * scale;
      const arm = 5.2 * scale;
      icon =
        strokeLine([cx - arm, midY - arm], [cx + arm, midY + arm], '#c8102e', 2.8 * scale, 'stroke-linecap="round"') +
        strokeLine([cx - arm, midY + arm], [cx + arm, midY - arm], '#c8102e', 2.8 * scale, 'stroke-linecap="round"');
    } else if (item.kind === 'arrow') {
      icon =
        strokeLine([sx + 2 * scale, midY], [sx + 25 * scale, midY], '#1665ab', 3.2 * scale, 'stroke-linecap="round"') +
        `<path d="M ${(sx + 18 * scale).toFixed(1)} ${(midY - 5 * scale).toFixed(1)} L ${(sx + 26 * scale).toFixed(1)} ${midY.toFixed(1)} L ${(sx + 18 * scale).toFixed(1)} ${(midY + 5 * scale).toFixed(1)}" fill="none" stroke="#1665ab" stroke-width="${(3.0 * scale).toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>`;
    } else if (['airport', 'ferry', 'subway', 'rail'].includes(item.kind)) {
      const bSz = 13.5 * scale;
      icon = renderBadgeGlyph(item.kind, sx + 7 * scale, midY - bSz / 2, bSz);
    }

    cartouche.push(icon, txt(sx + 35 * scale, sy, item.label, symFontSz, false, 'start', '#13293d'));
  });

  // Outer classic sheet border rule (no grid)
  const frameInset = 10 * scale;
  const borderFrame = `<rect x="${frameInset.toFixed(1)}" y="${frameInset.toFixed(1)}" width="${(W - frameInset * 2).toFixed(1)}" height="${(H - frameInset * 2).toFixed(1)}" fill="none" stroke="#142f4b" stroke-width="${(1.8 * scale).toFixed(2)}"/>`;

  const interchangeGroup = `<g id="interchanges">${walkLinkSvg.join('')}${stadiumBlackSvg.join('')}${stadiumWhiteSvg.join('')}</g>`;

  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(P.title)}">` +
    `<rect width="${W}" height="${H}" fill="#ffffff"/>` +
    `<g id="drawing" transform="translate(${(-rawMinX).toFixed(2)} ${(-rawMinY).toFixed(2)})">` +
    `${waterParts.join('')}` +
    `<g id="routes">${routeParts.join('')}</g>` +
    `${interchangeGroup}` +
    `<g id="symbols">${symbolLayer.join('')}</g>` +
    `<g id="labels">${labelLayer.join('')}</g>` +
    `<g id="hitTargets">${hitLayer.join('')}</g>` +
    `</g>` +
    `<g id="furniture">${cartouche.join('')}${borderFrame}</g>` +
    `</svg>`
  );
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { makeMap, estimateTextWidth, roundedPath };
}
