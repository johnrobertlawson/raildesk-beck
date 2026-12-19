// Shared project schema, validation, source-file compiler, and octilinear layout helper.
// Runs unchanged in browser (window.RailSchema) and Node.js (CommonJS).
'use strict';

(function (root, factory) {
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = factory();
  } else {
    root.RailSchema = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  const CSV_COLS = [
    'station_id',
    'name',
    'lat',
    'lon',
    'x',
    'y',
    'kind',
    'label',
    'limited',
    'closed',
    'proposed',
    'badges',
  ];

  const VALID_KINDS = new Set(['auto', 'ring', 'arrow', 'via']);
  const VALID_LABELS = new Set(['auto', 'NE', 'SE', 'NW', 'SW', 'E', 'W', 'N', 'S']);
  const VALID_STATUSES = new Set(['open', 'vision', 'limited', 'proposal']);
  const VALID_LINE_STYLES = new Set(['solid', 'double', 'triple', 'brt', 'freight']);
  const VALID_ORIENTATIONS = new Set(['landscape', 'portrait', 'square', 'auto']);
  const VALID_LINKS = new Set(['internal', 'walk']);
  const VALID_BADGES = new Set(['airport', 'ferry', 'rail', 'subway']);
  const HEX_RE = /^#[0-9a-f]{6}$/i;

  function cloneProject(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function parseBool(val) {
    if (typeof val === 'boolean') return val;
    const s = String(val ?? '').trim().toLowerCase();
    return s === '1' || s === 'true' || s === 'yes' || s === 'y' || s === 'dagger' || s === '+';
  }

  function parseBadges(val) {
    if (!val) return [];
    const items = Array.isArray(val)
      ? val.map(x => String(x).trim().toLowerCase())
      : String(val).split(/[|,\s]+/).map(x => x.trim().toLowerCase()).filter(Boolean);
    const out = [];
    for (const b of items) {
      if (!VALID_BADGES.has(b)) {
        throw new Error('Unknown transport badge: ' + b);
      }
      if (!out.includes(b)) out.push(b);
    }
    return out;
  }

  function validateProject(p) {
    if (!p || p.version !== 1 || !Array.isArray(p.routes) || !p.routes.length || typeof p.title !== 'string' || !p.title.trim()) {
      throw new Error('Expected a version 1 Raildesk project with a title and at least one route.');
    }
    if (!p.stations || typeof p.stations !== 'object' || !p.lines || typeof p.lines !== 'object') {
      throw new Error('Project must define stations and lines objects.');
    }

    for (const [k, s] of Object.entries(p.stations)) {
      if (!s || s.id !== k || !Number.isFinite(s.x) || !Number.isFinite(s.y) || typeof s.name !== 'string') {
        throw new Error('Invalid station record: ' + k);
      }
      s.kind = s.kind || 'auto';
      s.label = s.label || 'auto';
      if (!VALID_KINDS.has(s.kind)) throw new Error('Unknown station kind: ' + s.kind);
      if (!VALID_LABELS.has(s.label)) throw new Error('Unknown label side: ' + s.label);
      if (parseBool(s.limited)) {
        s.limited = true;
      } else {
        delete s.limited;
      }
      if (parseBool(s.closed)) {
        s.closed = true;
      } else {
        delete s.closed;
      }
      if (parseBool(s.proposed)) {
        s.proposed = true;
      } else {
        delete s.proposed;
      }
      const badges = parseBadges(s.badges);
      if (badges.length) {
        s.badges = badges;
      } else {
        delete s.badges;
      }
    }

    for (const [lid, line] of Object.entries(p.lines)) {
      if (!line || !HEX_RE.test(line.color || '')) {
        throw new Error('Invalid #rrggbb colour for line: ' + lid);
      }
      line.color = line.color.toLowerCase();
      line.name = String(line.name || lid);
      const st = (line.style || 'solid').trim().toLowerCase();
      if (!VALID_LINE_STYLES.has(st)) {
        throw new Error('Invalid line style for ' + lid + ': ' + line.style);
      }
      if (st !== 'solid') {
        line.style = st;
      } else {
        delete line.style;
      }
      if (line.note != null && String(line.note).trim()) {
        line.note = String(line.note).trim();
        if (line.noteColor && HEX_RE.test(line.noteColor)) {
          line.noteColor = line.noteColor.toLowerCase();
        } else {
          delete line.noteColor;
        }
      } else {
        delete line.note;
        delete line.noteColor;
      }
    }

    if (p.orientation != null) {
      const ori = String(p.orientation).trim().toLowerCase();
      if (!VALID_ORIENTATIONS.has(ori)) {
        throw new Error('Invalid page orientation: ' + p.orientation);
      }
      if (ori === 'landscape') {
        delete p.orientation;
      } else {
        p.orientation = ori;
      }
    }

    for (const r of p.routes) {
      const status = r.status || 'open';
      if (
        !Object.hasOwn(p.lines, r.line) ||
        !Array.isArray(r.stops) ||
        r.stops.length < 2 ||
        !VALID_STATUSES.has(status) ||
        r.stops.some(id => !Object.hasOwn(p.stations, id))
      ) {
        throw new Error('Invalid route section on line: ' + r.line);
      }
      r.status = status;
      r.skip = Array.isArray(r.skip) ? r.skip : [];
    }

    p.links = p.links || [];
    for (const l of p.links) {
      if (
        !Array.isArray(l) ||
        l.length !== 3 ||
        !VALID_LINKS.has(l[2]) ||
        l[0] === l[1] ||
        !Object.hasOwn(p.stations, l[0]) ||
        !Object.hasOwn(p.stations, l[1])
      ) {
        throw new Error('Invalid interchange link: ' + (Array.isArray(l) ? l.join(' / ') : String(l)));
      }
    }

    if (p.water != null) {
      if (!Array.isArray(p.water)) throw new Error('water layer must be an array.');
      for (const w of p.water) {
        if (!Array.isArray(w.points) || w.points.length < 2) {
          throw new Error('Each water feature needs at least 2 coordinate points.');
        }
      }
    }

    if (p.boundaries != null) {
      if (!Array.isArray(p.boundaries)) throw new Error('boundaries layer must be an array.');
      for (const b of p.boundaries) {
        if (b.points != null && (!Array.isArray(b.points) || (b.points.length > 0 && b.points.length < 2))) {
          throw new Error('Each boundary polyline needs at least 2 coordinate points.');
        }
      }
    }

    return p;
  }

  function parseCSV(text) {
    const rows = [];
    let row = [];
    let cell = '';
    let quoted = false;

    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (c === '"') {
        if (quoted && text[i + 1] === '"') {
          cell += '"';
          i++;
        } else {
          quoted = !quoted;
        }
      } else if (c === ',' && !quoted) {
        row.push(cell);
        cell = '';
      } else if (c === '\n' && !quoted) {
        row.push(cell.replace(/\r$/, ''));
        rows.push(row);
        row = [];
        cell = '';
      } else {
        cell += c;
      }
    }
    if (quoted) throw new Error('Unclosed quote in station CSV.');
    row.push(cell.replace(/\r$/, ''));
    if (row.some(s => s.trim())) rows.push(row);
    return rows;
  }

  function csvCell(val) {
    return '"' + String(val ?? '').replace(/"/g, '""') + '"';
  }

  function serializeFiles(p) {
    const csvRows = [
      CSV_COLS.join(','),
      ...Object.values(p.stations).map(s =>
        [
          s.id,
          s.name,
          s.lat ?? '',
          s.lon ?? '',
          s.x ?? '',
          s.y ?? '',
          s.kind || 'auto',
          s.label || 'auto',
          s.limited ? 'true' : '',
          s.closed ? 'true' : '',
          s.proposed ? 'true' : '',
          (s.badges || []).join('|'),
        ]
          .map(csvCell)
          .join(',')
      ),
    ];

    const routeRows = p.routes.map(r => {
      const line = p.lines[r.line];
      const parts = [r.line, line.name, line.color, r.status || 'open'];
      if (line.style && line.style !== 'solid') parts.push(line.style);
      const header = parts.join(' | ');
      const stops = r.stops.map(k => (r.skip?.includes(k) ? '~' : '') + k).join(' > ');
      return header + ' : ' + stops;
    });

    const linkRows = (p.links || []).map(([a, b, t]) => `${a} > ${b} | ${t}`);

    return {
      csv: csvRows.join('\n'),
      routes: routeRows.join('\n'),
      links: linkRows.join('\n'),
    };
  }

  function parseProject(title, csvText, routeText, linkText, meta = {}) {
    const stations = {};
    const lines = {};
    const routes = [];
    const links = [];

    const rows = parseCSV((csvText || '').trim());
    const header = (rows.shift() || []).map(x => x.trim().toLowerCase().replace(/^\uFEFF/, ''));

    for (const row of rows) {
      const rec = Object.fromEntries(header.map((k, i) => [k, (row[i] ?? '').trim()]));
      const id = rec.station_id || rec.id;
      if (!id) throw new Error('Station CSV requires a station_id column and non-empty IDs.');
      if (Object.hasOwn(stations, id)) throw new Error('Duplicate station ID: ' + id);

      const station = {
        id,
        name: Object.hasOwn(rec, 'name') ? rec.name : id,
        kind: rec.kind || 'auto',
        label: rec.label || 'auto',
      };
      if (parseBool(rec.limited)) station.limited = true;
      if (parseBool(rec.closed)) station.closed = true;
      if (parseBool(rec.proposed)) station.proposed = true;
      const badges = parseBadges(rec.badges);
      if (badges.length) station.badges = badges;

      for (const key of ['x', 'y', 'lat', 'lon']) {
        if (rec[key]) {
          station[key] = Number(rec[key]);
          if (!Number.isFinite(station[key])) {
            throw new Error(`Invalid ${key} coordinate for ${id}`);
          }
        }
      }
      stations[id] = station;
    }

    const strictStations = rows.length > 0;
    const rawRoutes = (routeText || '')
      .split(/\r?\n/)
      .map(x => x.trim())
      .filter(x => x && !x.startsWith('//') && !x.startsWith('#'));

    for (const raw of rawRoutes) {
      const sep = raw.indexOf(':');
      if (sep < 0) throw new Error('Missing colon in route row: ' + raw);
      const spec = raw
        .slice(0, sep)
        .split('|')
        .map(v => v.trim());
      const [lineId, name, colorRaw, status, styleRaw] =
        spec.length === 5
          ? spec
          : spec.length === 4
          ? [...spec, 'solid']
          : [spec[0], spec[0], spec[1] || '#17678a', spec[2] || 'open', 'solid'];
      const color = (colorRaw || '').toLowerCase();
      const style = (styleRaw || 'solid').toLowerCase();

      if (!lineId || !HEX_RE.test(color) || !VALID_STATUSES.has(status) || !VALID_LINE_STYLES.has(style)) {
        throw new Error('Check line family, #rrggbb colour, status (open/vision/limited/proposal), and style (solid/double/triple/brt/freight): ' + raw);
      }
      const lineDef = style !== 'solid' ? { name, color, style } : { name, color };
      const metaLine = (meta.lineNotes && meta.lineNotes[lineId]) || (meta.lines && meta.lines[lineId]);
      if (metaLine && metaLine.note) {
        lineDef.note = String(metaLine.note).trim();
        if (metaLine.noteColor && HEX_RE.test(metaLine.noteColor)) {
          lineDef.noteColor = metaLine.noteColor.toLowerCase();
        }
      }
      if (
        lines[lineId] &&
        (lines[lineId].color !== lineDef.color ||
          lines[lineId].name !== lineDef.name ||
          (lines[lineId].style || 'solid') !== (lineDef.style || 'solid'))
      ) {
        throw new Error('Inconsistent line family definition: ' + lineId);
      }
      lines[lineId] = lineDef;

      const skip = [];
      const stops = raw
        .slice(sep + 1)
        .split('>')
        .map(tok => {
          let k = tok.trim();
          const pass = k.startsWith('~');
          if (pass) k = k.slice(1).trim();
          if (!k) throw new Error('Empty station stop in route: ' + raw);
          if (pass) skip.push(k);
          if (!stations[k]) {
            if (strictStations) throw new Error('Route refers to missing station ID: ' + k);
            stations[k] = { id: k, name: k, kind: 'auto', label: 'auto' };
          }
          return k;
        });

      if (stops.length < 2) throw new Error('Each route section needs at least 2 stops: ' + raw);
      routes.push({ line: lineId, stops, skip, status });
    }

    // Equirectangular projection seed for lat/lon imports lacking schematic x/y
    const geo = Object.values(stations).filter(s => Number.isFinite(s.lat) && Number.isFinite(s.lon));
    if (geo.length) {
      const lat0 = geo.reduce((acc, s) => acc + s.lat, 0) / geo.length;
      const lon0 = geo.reduce((acc, s) => acc + s.lon, 0) / geo.length;
      const cosLat = Math.cos((lat0 * Math.PI) / 180);
      const gx = s => (s.lon - lon0) * cosLat;
      const gy = s => lat0 - s.lat;
      const span = Math.max(
        0.001,
        ...geo.map(s => Math.abs(gx(s)) * 2),
        ...geo.map(s => Math.abs(gy(s)) * 2)
      );
      const scale = 1200 / span;
      for (const s of geo) {
        if (s.x == null || s.y == null) {
          s.x = Math.round((gx(s) * scale) / 5) * 5 || 0;
          s.y = Math.round((gy(s) * scale) / 5) * 5 || 0;
        }
      }
    }

    // Simple schematic row fallback for unplaced nodes
    const occupied = new Set(
      Object.values(stations)
        .filter(s => s.x != null && s.y != null)
        .map(s => `${s.x},${s.y}`)
    );
    routes.forEach((r, rIdx) =>
      r.stops.forEach((sid, sIdx) => {
        const s = stations[sid];
        if (s.x != null && s.y != null) return;
        const prev = sIdx > 0 ? stations[r.stops[sIdx - 1]] : null;
        const x = prev ? prev.x + 95 : 90;
        let y = prev ? prev.y : 70 + rIdx * 92;
        while (occupied.has(`${x},${y}`)) y += 65;
        s.x = x;
        s.y = y;
        occupied.add(`${x},${y}`);
      })
    );

    const rawLinks = (linkText || '')
      .split(/\r?\n/)
      .map(s => s.trim())
      .filter(s => s && !s.startsWith('//') && !s.startsWith('#'));

    for (const row of rawLinks) {
      const [pairPart, kindPart] = row.split('|');
      const ends = pairPart.split('>').map(x => x.trim());
      links.push([ends[0], ends[1], (kindPart || 'internal').trim()]);
    }

    const assembled = {
      version: 1,
      title: (title || '').trim() || 'Untitled network',
      subtitle: meta.subtitle || 'Custom network  /  schematic study',
      stations,
      lines,
      routes,
      links,
      sources: meta.sources || [],
      notes: meta.notes || [],
    };
    if (Array.isArray(meta.water) && meta.water.length) {
      assembled.water = cloneProject(meta.water);
    }
    if (Array.isArray(meta.boundaries) && meta.boundaries.length) {
      assembled.boundaries = cloneProject(meta.boundaries);
    }
    if (meta.orientation) {
      assembled.orientation = meta.orientation;
    }
    if (meta.limitedNote) {
      assembled.limitedNote = String(meta.limitedNote).trim();
    }
    return validateProject(assembled);
  }

  function snapNetworkToOctilinear(project, grid = 20, iterations = 18) {
    const proj = validateProject(cloneProject(project));
    const stations = proj.stations;
    const sids = Object.keys(stations);

    const edges = [];
    const seen = new Set();
    for (const r of proj.routes) {
      for (let i = 1; i < r.stops.length; i++) {
        const a = r.stops[i - 1];
        const b = r.stops[i];
        if (a === b) continue;
        const key = a < b ? `${a}\0${b}` : `${b}\0${a}`;
        if (!seen.has(key)) {
          seen.add(key);
          edges.push([a, b]);
        }
      }
    }

    const S2 = Math.SQRT1_2;
    const dirs = [
      [1, 0],
      [-1, 0],
      [0, 1],
      [0, -1],
      [S2, S2],
      [S2, -S2],
      [-S2, S2],
      [-S2, -S2],
    ];
    const minLen = Math.max(grid * 2.5, 45);
    const pos = Object.fromEntries(sids.map(id => [id, [stations[id].x, stations[id].y]]));
    const orig = Object.fromEntries(sids.map(id => [id, [stations[id].x, stations[id].y]]));

    for (let iter = 0; iter < iterations; iter++) {
      const forces = Object.fromEntries(sids.map(id => [id, [0, 0]]));
      for (const [a, b] of edges) {
        const dx = pos[b][0] - pos[a][0];
        const dy = pos[b][1] - pos[a][1];
        const dist = Math.hypot(dx, dy) || 1;
        const ux = dx / dist;
        const uy = dy / dist;
        let bestDir = dirs[0];
        let bestDot = -Infinity;
        for (const d of dirs) {
          const dot = d[0] * ux + d[1] * uy;
          if (dot > bestDot) {
            bestDot = dot;
            bestDir = d;
          }
        }
        const targetLen = Math.max(minLen, Math.round(dist / grid) * grid);
        const ex = (bestDir[0] * targetLen - dx) * 0.22;
        const ey = (bestDir[1] * targetLen - dy) * 0.22;
        forces[a][0] -= ex;
        forces[a][1] -= ey;
        forces[b][0] += ex;
        forces[b][1] += ey;
      }

      for (const id of sids) {
        forces[id][0] += (orig[id][0] - pos[id][0]) * 0.05;
        forces[id][1] += (orig[id][1] - pos[id][1]) * 0.05;
      }

      for (let i = 0; i < sids.length; i++) {
        const a = sids[i];
        for (let j = i + 1; j < sids.length; j++) {
          const b = sids[j];
          const dx = pos[b][0] - pos[a][0];
          const dy = pos[b][1] - pos[a][1];
          const d = Math.hypot(dx, dy);
          if (d < minLen * 0.85) {
            const push = (minLen * 0.85 - d) * 0.3;
            const nx = d > 0.1 ? dx / d : 1;
            const ny = d > 0.1 ? dy / d : 0;
            forces[a][0] -= nx * push;
            forces[a][1] -= ny * push;
            forces[b][0] += nx * push;
            forces[b][1] += ny * push;
          }
        }
      }

      for (const id of sids) {
        pos[id][0] += forces[id][0];
        pos[id][1] += forces[id][1];
      }
    }

    const occupied = new Set();
    for (const id of sids) {
      let gx = Math.round(pos[id][0] / grid) * grid || 0;
      const gy = Math.round(pos[id][1] / grid) * grid || 0;
      while (occupied.has(`${gx},${gy}`)) gx += grid;
      occupied.add(`${gx},${gy}`);
      stations[id].x = gx;
      stations[id].y = gy;
    }

    return proj;
  }

  function makeJunctionStudy() {
    const sampleRoutes = [
      'Coast | #006994 | open : West Quay > Garden > Exchange west > Pier',
      'Valley | #b23a2c | open : West Quay > Garden > Exchange west > Hilltop',
      'Loop | #6a4c93 | open : Market > Exchange east > Airport Parkway',
      'Branch | #4d7c2b | limited : Exchange south > Dunes',
    ].join('\n');

    const p = parseProject(
      'Exchange junction',
      '',
      sampleRoutes,
      'Exchange west > Exchange east | internal\nExchange east > Exchange south | internal'
    );

    const coords = {
      'West Quay': [100, 240],
      'Garden': [220, 240],
      'Exchange west': [360, 240],
      'Pier': [600, 240],
      'Hilltop': [480, 360],
      'Market': [180, 190],
      'Exchange east': [400, 190],
      'Airport Parkway': [600, 190],
      'Exchange south': [400, 140],
      'Dunes': [500, 40],
    };
    for (const [k, [x, y]] of Object.entries(coords)) {
      p.stations[k].x = x;
      p.stations[k].y = y;
    }

    p.stations['Exchange east'].name = 'Exchange';
    p.stations['Exchange east'].label = 'SE';
    p.stations['Exchange west'].name = '';
    p.stations['Exchange south'].name = '';
    p.stations['Pier'].badges = ['ferry'];
    p.stations['Airport Parkway'].badges = ['airport'];
    p.stations['Dunes'].limited = true;
    p.water = [
      {
        id: 'harbour-channel',
        kind: 'river',
        width: 28,
        points: [
          [40, 300],
          [560, 300],
          [660, 200],
          [660, 40],
        ],
        label: { text: 'Harbour Reach', x: 260, y: 304, angle: 0 },
      },
    ];
    p.subtitle = 'Fictional network  /  2000s Beck interchange & piping study';
    p.notes = [
      'Exchange uses three linked ports fused into a continuous white Tube-style stadium.',
      'Garden is a shared stop across two parallel routes.',
      'Dunes demonstrates the piped limited-service track motif and dagger (†) station superscript.',
    ];
    return validateProject(p);
  }

  return {
    CSV_COLS,
    VALID_KINDS,
    VALID_LABELS,
    VALID_STATUSES,
    VALID_LINE_STYLES,
    VALID_ORIENTATIONS,
    VALID_LINKS,
    VALID_BADGES,
    cloneProject,
    validateProject,
    parseCSV,
    serializeFiles,
    parseProject,
    snapNetworkToOctilinear,
    makeJunctionStudy,
  };
});
