/* levelchart.js - zoomable level-axis charts for teardown reports. No dependencies, no network.
 *
 * Usage: levelchart.py embed() writes an empty div, a JSON script tag (type application/json, class lc-spec,
 * data-for = the div id) holding the spec, and this file inlined once; every lc-spec mounts on load.
 * From code: LevelChart.mount(element, spec) -> {setView(x0, x1), reset(), render(), hover(x), view(), destroy()}
 * Never put a closing script tag in this file: it is inlined into reports.
 *
 * spec (plain JSON):
 *   data      {column: [values...]} one entry per level in play order (or rows: [{...}, ...])
 *   x         level-number column (default "order")
 *   category  {field, names: {"0": "normal", "1": "HARD"}, colors: {"0": 1, "1": 2}}  colors: palette slot 1-8 or a CSS color
 *   panels    [{type: "bar"|"line", y: "col" | ["col", ...], names: [...], label, format, min, max, height,
 *               lines: [{y, name, color, dash}]}]   panels share the x zoom; one unit per panel (never two y-axes)
 *   markers   [{at: 51, label: "step at L51"}]      at = x value; label shown when there is room, always in the tooltip
 *   ranges    [{from: 1, to: 30, label: "onboarding"}]
 *   presets   [[1, 30], [1, 100]]                   x ranges for quick buttons ("All" is always there)
 *   tooltip   [{y: "col", label: "sand", format: ",d"}]  extra fields on hover
 *   link      "levels.html#L{x}"                    click a bar to open it ({x} = level, {i} = row index)
 *   linkTarget "_blank" (default) or "_self";  view [x0, x1] initial range;  xLabel "L";  title (aria label)
 *   formats: "int", ",d", "pct" (0.42 -> 42%), "pct1", "f1", "f2"; default prints the number
 *
 * Interaction: Ctrl/Cmd + wheel or pinch zooms at the pointer, drag pans, Shift + wheel or a sideways swipe pans,
 * drag on the overview strip selects a range (drag the window to move it, its edges to resize), buttons zoom,
 * focus + arrow keys step through levels (Shift = 10), + / - zoom, 0 shows all, Enter opens the level.
 * Theming: override --lc-ink, --lc-ink2, --lc-muted, --lc-grid, --lc-axis, --lc-surface, --lc-1 ... --lc-8 on .lc.
 */
(function (global) {
  'use strict';
  if (global.LevelChart) return;
  var NS = 'http://www.w3.org/2000/svg';
  var LIGHT = '--lc-ink:#0b0b0b;--lc-ink2:#52514e;--lc-muted:#7d7c77;--lc-grid:#e8e7e2;--lc-axis:#bdbcb6;--lc-surface:#fcfcfb;' +
    '--lc-band:rgba(11,11,11,.09);--lc-range:rgba(11,11,11,.035);--lc-brush:rgba(42,120,214,.13);--lc-dim:rgba(252,252,251,.72);' +
    '--lc-1:#2a78d6;--lc-2:#eb6834;--lc-3:#1baf7a;--lc-4:#eda100;--lc-5:#e87ba4;--lc-6:#008300;--lc-7:#6250d6;--lc-8:#e34948;';
  var DARK = '--lc-ink:#f0efec;--lc-ink2:#c3c2b7;--lc-muted:#9a998f;--lc-grid:#2e2e2b;--lc-axis:#4c4b47;--lc-surface:#1a1a19;' +
    '--lc-band:rgba(240,239,236,.12);--lc-range:rgba(240,239,236,.045);--lc-brush:rgba(57,135,229,.2);--lc-dim:rgba(26,26,25,.68);' +
    '--lc-1:#3987e5;--lc-2:#d95926;--lc-3:#199e70;--lc-4:#c98500;--lc-5:#d55181;--lc-6:#008300;--lc-7:#9085e9;--lc-8:#e66767;';
  var CSS = ':where(.lc){' + LIGHT + '--lc-font:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}' +
    '@media (prefers-color-scheme:dark){:where(:root:not([data-theme="light"])) :where(.lc){' + DARK + '}}' +
    ':where(:root[data-theme="dark"]) :where(.lc){' + DARK + '}' +
    '.lc{position:relative;font-family:var(--lc-font);font-size:12px;line-height:1.4;color:var(--lc-ink);outline:none;min-width:0}' +
    '.lc:focus-visible{box-shadow:0 0 0 2px var(--lc-1);border-radius:4px}' +
    '.lc-bar{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:0 0 6px}' +
    '.lc-btn{font:inherit;min-width:32px;height:30px;padding:0 10px;border:1px solid var(--lc-axis);border-radius:4px;background:var(--lc-surface);color:var(--lc-ink);cursor:pointer}' +
    '.lc-btn:hover{border-color:var(--lc-ink2)}.lc-btn[aria-pressed="true"]{background:var(--lc-ink);color:var(--lc-surface);border-color:var(--lc-ink)}' +
    '.lc-btn:focus-visible{outline:2px solid var(--lc-1);outline-offset:1px}.lc-btn:disabled{opacity:.45;cursor:default}' +
    '.lc-sep{width:1px;height:20px;background:var(--lc-grid);margin:0 2px}' +
    '.lc-read{color:var(--lc-ink2);margin-left:auto;font-variant-numeric:tabular-nums;white-space:nowrap}' +
    '.lc-stage{position:relative;touch-action:pan-y;cursor:crosshair;-webkit-user-select:none;user-select:none}' +
    '.lc-stage.lc-grab{cursor:grabbing}' +
    '.lc-ph{display:flex;flex-wrap:wrap;gap:2px 14px;align-items:center;margin:8px 0 0 46px;color:var(--lc-ink2)}' +
    '.lc-ph b{color:var(--lc-ink);font-weight:600}' +
    '.lc-sw{display:inline-flex;align-items:center;gap:5px;white-space:nowrap}.lc-sw i{display:inline-block;width:10px;height:10px;border-radius:2px}' +
    '.lc-sw i.lc-ln{height:2px;width:14px;border-radius:1px}' +
    '.lc svg{display:block;width:100%;overflow:visible}.lc text{font-family:var(--lc-font);font-size:11px;fill:var(--lc-ink2)}' +
    '.lc-ov{margin-top:8px;touch-action:none;cursor:pointer}' +
    '.lc-hint{color:var(--lc-muted);font-size:11px;margin:4px 0 0 46px;transition:color .25s}.lc-hint.lc-flash{color:var(--lc-ink)}' +
    '.lc-tip{position:absolute;z-index:5;pointer-events:none;background:var(--lc-surface);color:var(--lc-ink);border:1px solid var(--lc-axis);' +
    'border-radius:6px;padding:6px 9px;box-shadow:0 4px 14px rgba(0,0,0,.16);min-width:130px;max-width:300px;font-size:12px}' +
    '.lc-tip[hidden],.lc-table[hidden]{display:none}' +
    '.lc-tt{display:flex;gap:10px;align-items:baseline;margin-bottom:4px}.lc-tt b{font-size:13px}' +
    '.lc-tr{display:flex;align-items:center;gap:6px;white-space:nowrap}.lc-tr b{font-variant-numeric:tabular-nums;font-weight:600}.lc-tr span{color:var(--lc-ink2)}' +
    '.lc-k{display:inline-block;width:12px;height:2px;border-radius:1px;flex:none}.lc-k.lc-k0{background:transparent}' +
    '.lc-tm{color:var(--lc-ink2);margin-top:3px;white-space:normal}.lc-tl{color:var(--lc-muted);margin-top:4px;font-size:11px}' +
    '.lc-table{max-height:320px;overflow:auto;margin-top:8px;border:1px solid var(--lc-grid);border-radius:4px}' +
    '.lc-table table{border-collapse:collapse;width:100%;font-size:12px}' +
    '.lc-table th,.lc-table td{padding:3px 8px;border-bottom:1px solid var(--lc-grid);text-align:right;white-space:nowrap}' +
    '.lc-table th{position:sticky;top:0;background:var(--lc-surface);color:var(--lc-ink2);font-weight:600}' +
    '.lc-table td:nth-child(2),.lc-table th:nth-child(2){text-align:left}';
  var ML = 46, MR = 12, OVH = 40;
  var STEPS = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000, 50000, 100000];
  var uid = 0;

  function injectCss() {
    if (document.getElementById('lc-style')) return;
    var st = document.createElement('style'); st.id = 'lc-style'; st.textContent = CSS;
    var head = document.head || document.documentElement; head.insertBefore(st, head.firstChild);
  }
  function h(tag, cls, parent, text) {
    var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text;
    if (parent) parent.appendChild(n); return n;
  }
  function sv(tag, attrs, parent) {
    var n = document.createElementNS(NS, tag); for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n); return n;
  }
  function color(c) { return typeof c === 'number' ? 'var(--lc-' + c + ')' : String(c).replace(/["<>;]/g, ''); }
  function num(v) {
    if (v === null || v === undefined || v === '') return null;
    var n = typeof v === 'number' ? v : Number(v); return isFinite(n) ? n : null;
  }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function fmt(v, f) {
    if (v === null || v === undefined || v === '' || (typeof v === 'number' && !isFinite(v))) return '–';
    if (typeof v !== 'number') return String(v);
    switch (f) {
      case 'pct': return Math.round(v * 100) + '%';
      case 'pct1': return (v * 100).toFixed(1) + '%';
      case ',d': return Math.round(v).toLocaleString('en-US');
      case 'int': return String(Math.round(v));
      case 'f1': return v.toFixed(1);
      case 'f2': return v.toFixed(2);
      default: return Number.isInteger(v) ? v.toLocaleString('en-US') : String(+v.toFixed(2));
    }
  }
  function niceTicks(lo, hi, n) {
    var raw = (hi - lo) / Math.max(1, n), mag = Math.pow(10, Math.floor(Math.log10(raw || 1)));
    var step = [1, 2, 2.5, 5, 10].map(function (m) { return m * mag; }).filter(function (v) { return v >= raw - 1e-12; })[0] || 10 * mag;
    var a = Math.floor(lo / step + 1e-9) * step, b = Math.ceil(hi / step - 1e-9) * step, out = [];
    for (var v = a; v <= b + step * 1e-6; v += step) out.push(+v.toFixed(10));
    return out;
  }
  function columns(spec) {
    if (spec.data) return spec.data;
    var rows = spec.rows || [], cols = {};
    rows.forEach(function (r, i) {
      for (var k in r) { if (!cols[k]) cols[k] = new Array(rows.length).fill(null); cols[k][i] = r[k]; }
    });
    return cols;
  }

  function mount(root, spec) {
    injectCss();
    var id = ++uid, cols = columns(spec || {});
    var X = (cols[spec.x || 'order'] || []).map(num), N = X.length;
    root.textContent = '';
    if (!N) { root.textContent = 'LevelChart: no rows for x column "' + (spec.x || 'order') + '"'; return null; }
    var xi = new Map(); X.forEach(function (x, i) { if (x !== null && !xi.has(x)) xi.set(x, i); });
    function idxOf(x) {
      if (xi.has(x)) return xi.get(x);
      var best = 0, bd = Infinity; for (var i = 0; i < N; i++) { var d = Math.abs((X[i] == null ? i + 1 : X[i]) - x); if (d < bd) { bd = d; best = i; } }
      return best;
    }
    var PFX = spec.xLabel == null ? 'L' : String(spec.xLabel);
    function xv(i) { return X[i] == null ? i + 1 : X[i]; }
    function xl(i) { return PFX + xv(i); }

    // categories (bar colours)
    var cat = spec.category || null, names = (cat && cat.names) || {}, ccols = (cat && cat.colors) || {};
    var catOf = cat ? (cols[cat.field] || []).map(function (v) { var n = num(v); return v == null ? '' : n !== null ? String(n) : String(v); }) : null;
    var catKeys = Object.keys(names);
    if (catOf) catOf.forEach(function (k) { if (catKeys.indexOf(k) < 0) catKeys.push(k); });
    if (!catKeys.length) catKeys = [''];
    var catIdx = catOf ? catOf.map(function (k) { return catKeys.indexOf(k); }) : null;
    function catName(k) { return names[k] != null ? String(names[k]) : k; }
    function catColor(k) { return color(ccols[k] != null ? ccols[k] : catKeys.indexOf(k) + 1); }

    // panels
    var specPanels = spec.panels && spec.panels.length ? spec.panels :
      [{ type: 'bar', y: Object.keys(cols).filter(function (k) { return k !== (spec.x || 'order'); })[0] }];
    var panels = specPanels.map(function (p, k) {
      var ys = Array.isArray(p.y) ? p.y : [p.y], type = p.type === 'line' ? 'line' : 'bar';
      var series = ys.map(function (y, j) {
        // tier colours own slots 1-3 when a category is set: line series must not reuse them with another meaning
        var lineDef = catOf ? ['var(--lc-ink)', 7, 4, 5, 6, 8][j % 6] : j + 1;
        var c = p.colors && p.colors[j] != null ? p.colors[j] : (type === 'bar' ? (j > 0 ? 'var(--lc-ink2)' : 1) : lineDef);
        var nm = (p.names && p.names[j]) || (type === 'bar' && j === 0 ? p.label : null) || y;
        return { y: y, name: nm, vals: (cols[y] || []).map(num), color: color(c), line: type === 'line' || j > 0 };
      });
      (p.lines || []).forEach(function (l) {
        series.push({ y: l.y, name: l.name || l.y, vals: (cols[l.y] || []).map(num), color: color(l.color != null ? l.color : 'var(--lc-ink2)'), line: true, dash: l.dash });
      });
      var lo = Infinity, hi = -Infinity;
      series.forEach(function (s) { s.vals.forEach(function (v) { if (v !== null) { if (v < lo) lo = v; if (v > hi) hi = v; } }); });
      if (lo === Infinity) { lo = 0; hi = 1; }
      lo = p.min != null ? p.min : Math.min(0, lo);
      hi = p.max != null ? p.max : hi;
      if (hi <= lo) hi = lo + 1;
      var height = p.height || (k === 0 ? 220 : 130);
      var t = niceTicks(lo, hi, height < 140 ? 3 : 4);
      if (p.max == null) hi = t[t.length - 1];
      if (p.min == null) lo = Math.min(lo, t[0]);
      return { type: type, label: p.label || ys.join(', '), format: p.format, series: series, lo: lo, hi: hi, height: height,
        ticks: t.filter(function (v) { return v >= lo - 1e-9 && v <= hi + 1e-9; }) };
    });
    var markers = (spec.markers || []).map(function (m) { return { i: idxOf(num(m.at)), label: String(m.label || '') }; })
      .sort(function (a, b) { return a.i - b.i; });
    var ranges = (spec.ranges || []).map(function (r) { return { i0: idxOf(num(r.from)), i1: idxOf(num(r.to)) + 1, label: String(r.label || '') }; });
    var tipFields = (spec.tooltip || []).map(function (t) {
      return typeof t === 'string' ? { y: t, label: t, vals: cols[t] || [] } : { y: t.y, label: t.label || t.y, format: t.format, vals: cols[t.y] || [] };
    });
    var minSpan = Math.min(N, 8);
    var v0 = 0, v1 = N, hover = -1, W = 0, raf = 0, ptrs = new Map(), pan = null, pinch = null, odrag = null, hintTimer = 0;

    // DOM
    root.classList.add('lc'); root.tabIndex = 0; root.setAttribute('role', 'group');
    root.setAttribute('aria-label', (spec.title ? spec.title + '. ' : '') + 'Zoomable chart of ' + N +
      ' levels. Arrow keys step through levels, plus and minus zoom, 0 shows all' + (spec.link ? ', Enter opens the level.' : '.'));
    var bar = h('div', 'lc-bar', root);
    function btn(text, title, parent) {
      var b = h('button', 'lc-btn', parent || bar, text); b.type = 'button'; b.title = title; b.setAttribute('aria-label', title); return b;
    }
    var bOut = btn('−', 'Zoom out'), bIn = btn('+', 'Zoom in');
    h('span', 'lc-sep', bar);
    var presetBtns = [[xv(0), xv(N - 1), 'All']].concat((spec.presets || []).map(function (p) { return [p[0], p[1], PFX + p[0] + '–' + p[1]]; }))
      .filter(function (p, k) { return k === 0 || idxOf(num(p[0])) < idxOf(num(p[1])); })
      .map(function (p) {
        var b = btn(p[2], p[2] === 'All' ? 'Show all levels' : 'Show ' + p[2]);
        b.setAttribute('aria-pressed', 'false'); b._r = [idxOf(num(p[0])), idxOf(num(p[1])) + 1];
        b.addEventListener('click', function () { setView(b._r[0], b._r[1]); });
        return b;
      });
    var bTable = btn('Table', 'Show the visible levels as a table'); bTable.setAttribute('aria-pressed', 'false');
    var readout = h('span', 'lc-read', bar); readout.setAttribute('aria-live', 'polite');
    var stage = h('div', 'lc-stage', root), tierLegend = false;
    panels.forEach(function (p, k) {
      var head = h('div', 'lc-ph', stage); h('b', null, head, p.label);
      if (p.type === 'bar' && catOf && catKeys.length > 1 && !tierLegend) {  // tier legend once, on the first bar panel
        tierLegend = true;
        catKeys.forEach(function (key) {
          var sw = h('span', 'lc-sw', head); var i = h('i', null, sw); i.style.background = catColor(key); sw.appendChild(document.createTextNode(catName(key)));
        });
      }
      p.series.forEach(function (s) {
        if (!s.line) return;
        var sw = h('span', 'lc-sw', head); var i = h('i', s.line ? 'lc-ln' : null, sw); i.style.background = s.color;
        sw.appendChild(document.createTextNode(s.name));
      });
      p.svg = sv('svg', { height: p.height, 'aria-hidden': 'true' }, stage);
      p.g = sv('g', {}, p.svg); p.hg = sv('g', {}, p.svg);
    });
    var ovWrap = h('div', 'lc-ov', root); var ov = sv('svg', { height: OVH, 'aria-hidden': 'true' }, ovWrap);
    var ovData = sv('g', {}, ov), ovBrush = sv('g', {}, ov);
    var hint = h('div', 'lc-hint', root, 'Zoom: Ctrl + scroll, pinch, the +/− buttons, or drag across the strip above. Pan: drag the chart. ' +
      'Keys: ← → step through levels.' + (spec.link ? ' Click a bar to open the level.' : ''));
    var tip = h('div', 'lc-tip', root); tip.hidden = true; tip.setAttribute('role', 'status');
    var tableWrap = h('div', 'lc-table', root); tableWrap.hidden = true;

    // geometry
    function ppl() { return (W - ML - MR) / (v1 - v0); }
    function pxL(i) { return ML + (i - v0) * ppl(); }
    function fracAt(clientX) { var r = stage.getBoundingClientRect(); return v0 + (clientX - r.left - ML) / ppl(); }
    function idxAt(clientX) { return clamp(Math.floor(fracAt(clientX)), 0, N - 1); }
    function inPlot(clientX) { var r = stage.getBoundingClientRect(), x = clientX - r.left; return x >= ML && x <= W - MR; }
    function panelGeom(p, k) {
      var top = k === 0 ? 34 : 8, bottom = k === panels.length - 1 ? 22 : 6;
      return { top: top, bottom: p.height - bottom, y: function (v) { return top + (p.height - bottom - top) * (1 - (clamp(v, p.lo, p.hi) - p.lo) / (p.hi - p.lo)); } };
    }
    function setView(a, b, keepSpan) {
      var span = clamp(b - a, minSpan, N);
      if (keepSpan) span = clamp(v1 - v0, minSpan, N);
      a = clamp(a, 0, N - span); v0 = a; v1 = a + span; schedule();
    }
    function zoomAt(f, c) {
      var span = v1 - v0, ns = clamp(span / f, minSpan, N), r = (c - v0) / span;
      setView(c - r * ns, c - r * ns + ns);
    }
    function schedule() { if (!raf) raf = requestAnimationFrame(function () { raf = 0; render(); }); }

    function render() {
      W = stage.clientWidth; if (W < 120) return;
      var P = ppl(), i0 = Math.max(0, Math.floor(v0)), i1 = Math.min(N, Math.ceil(v1));
      var plotR = W - MR;
      panels.forEach(function (p, k) {
        var G = panelGeom(p, k), y = G.y, base = y(Math.max(p.lo, 0)), parts = [];
        var clip = 'lcc' + id + '_' + k;
        p.svg.setAttribute('viewBox', '0 0 ' + W + ' ' + p.height); p.svg.setAttribute('width', W);
        parts.push('<defs><clipPath id="' + clip + '"><rect x="' + ML + '" y="' + (G.top - 1) + '" width="' + (W - ML - MR) + '" height="' + (G.bottom - G.top + 2) + '"/></clipPath></defs>');
        // ranges
        ranges.forEach(function (r) {
          var a = Math.max(pxL(r.i0), ML), b = Math.min(pxL(r.i1), plotR);
          if (b > a) parts.push('<rect x="' + a.toFixed(1) + '" y="' + G.top + '" width="' + (b - a).toFixed(1) + '" height="' + (G.bottom - G.top) + '" fill="var(--lc-range)"/>');
        });
        // y grid
        p.ticks.forEach(function (t) {
          var yy = y(t).toFixed(1);
          parts.push('<line x1="' + ML + '" x2="' + plotR + '" y1="' + yy + '" y2="' + yy + '" stroke="' + (t === 0 ? 'var(--lc-axis)' : 'var(--lc-grid)') + '" stroke-width="1"/>');
        });
        parts.push('<g clip-path="url(#' + clip + ')">');
        // bars
        var bs = p.type === 'bar' ? p.series[0] : null;
        if (bs) {
          if (P >= 1.5) {
            var gap = P >= 8 ? 2 : P >= 4 ? 1 : 0, w = P - gap, r = w >= 16 ? 4 : w >= 8 ? 2 : 0;
            for (var i = i0; i < i1; i++) {
              var v = bs.vals[i]; if (v === null || v <= p.lo) continue;
              var x = pxL(i) + gap / 2, yt = y(v), fill = catOf ? catColor(catOf[i]) : bs.color, rr = Math.min(r, (base - yt) / 2);
              if (rr > 0) parts.push('<path fill="' + fill + '" d="M' + x.toFixed(1) + ',' + base.toFixed(1) + 'V' + (yt + rr).toFixed(1) + 'Q' + x.toFixed(1) + ',' + yt.toFixed(1) + ' ' + (x + rr).toFixed(1) + ',' + yt.toFixed(1) +
                'H' + (x + w - rr).toFixed(1) + 'Q' + (x + w).toFixed(1) + ',' + yt.toFixed(1) + ' ' + (x + w).toFixed(1) + ',' + (yt + rr).toFixed(1) + 'V' + base.toFixed(1) + 'Z"/>');
              else parts.push('<rect fill="' + fill + '" x="' + x.toFixed(2) + '" y="' + yt.toFixed(1) + '" width="' + Math.max(0.6, w).toFixed(2) + '" height="' + (base - yt).toFixed(1) + '"/>');
            }
          } else {
            // more than one level per 1.5 px: per 2 px column, the tallest bar of each category, tallest drawn first
            var bpx = 2, nb = Math.ceil((W - ML - MR) / bpx), K = catKeys.length, mx = new Float64Array(nb * K).fill(-Infinity);
            for (var j = i0; j < i1; j++) {
              var vv = bs.vals[j]; if (vv === null) continue;
              var b = Math.floor((pxL(j) + P / 2 - ML) / bpx); if (b < 0 || b >= nb) continue;
              var ci = catIdx ? Math.max(0, catIdx[j]) : 0; if (vv > mx[b * K + ci]) mx[b * K + ci] = vv;
            }
            for (var c = 0; c < nb; c++) {
              var col = []; for (var q = 0; q < K; q++) if (mx[c * K + q] > p.lo) col.push([mx[c * K + q], q]);
              col.sort(function (a, b) { return b[0] - a[0]; });
              col.forEach(function (e) {
                var yt2 = y(e[0]); parts.push('<rect fill="' + (catOf ? catColor(catKeys[e[1]]) : bs.color) + '" x="' + (ML + c * bpx) + '" y="' + yt2.toFixed(1) + '" width="' + bpx + '" height="' + (base - yt2).toFixed(1) + '"/>');
              });
            }
          }
        }
        // lines
        p.series.forEach(function (s) {
          if (!s.line) return;
          var d = '', pen = false;
          for (var i = Math.max(0, i0 - 1); i < Math.min(N, i1 + 1); i++) {
            var v = s.vals[i]; if (v === null) { pen = false; continue; }
            d += (pen ? 'L' : 'M') + (pxL(i) + P / 2).toFixed(1) + ',' + y(v).toFixed(1); pen = true;
          }
          if (d) parts.push('<path d="' + d + '" fill="none" stroke="' + s.color + '" stroke-width="' + (p.type === 'bar' ? 1.5 : 2) + '" stroke-linejoin="round" stroke-linecap="round"' + (s.dash ? ' stroke-dasharray="4 3"' : '') + '/>');
        });
        // markers
        markers.forEach(function (m) {
          if (m.i < i0 || m.i >= i1) return;
          var mx2 = (pxL(m.i) + P / 2).toFixed(1);
          parts.push('<line x1="' + mx2 + '" x2="' + mx2 + '" y1="' + G.top + '" y2="' + G.bottom + '" stroke="var(--lc-ink2)" stroke-opacity=".7" stroke-dasharray="3 3"/>');
        });
        parts.push('</g>');
        p.g.innerHTML = parts.join('');
        // y labels
        p.ticks.forEach(function (t) { var tx = sv('text', { x: ML - 6, y: (y(t) + 4).toFixed(1), 'text-anchor': 'end' }, p.g); tx.textContent = fmt(t, p.format); });
        // marker + range labels on the first panel, two rows, skipped when there is no room (still in the tooltip)
        if (k === 0) {
          var rows = [ML, ML], items = [];
          markers.forEach(function (m) { if (m.i >= i0 && m.i < i1) items.push({ x: pxL(m.i) + P / 2, t: m.label, mk: 1 }); });
          ranges.forEach(function (r) { var a = Math.max(pxL(r.i0), ML); if (a < plotR - 40 && pxL(r.i1) > ML) items.push({ x: a + 3, t: r.label, mk: 0 }); });
          items.forEach(function (it) {
            if (!it.t) return;
            var wdt = it.t.length * 6.7 + 6, anchorEnd = it.x + wdt > plotR, x0 = anchorEnd ? it.x - wdt : it.x, x1 = x0 + wdt;
            if (x0 < ML) return;
            for (var r = 0; r < 2; r++) {
              if (x0 >= rows[r]) {
                rows[r] = x1 + 4;
                var tx = sv('text', { x: (anchorEnd ? it.x - 3 : it.x + (it.mk ? 3 : 0)).toFixed(1), y: 12 + r * 13, 'text-anchor': anchorEnd ? 'end' : 'start', fill: it.mk ? 'var(--lc-ink)' : 'var(--lc-muted)' }, p.g);
                tx.textContent = it.t; return;
              }
            }
          });
        }
        // x ticks on the last panel
        if (k === panels.length - 1) {
          var step = STEPS.filter(function (s) { return s * P >= 56; })[0] || STEPS[STEPS.length - 1], last = -1e9;
          for (var i2 = i0; i2 < i1; i2++) {
            var xv2 = xv(i2);
            if (i2 !== 0 && xv2 % step !== 0) continue;
            var cx = pxL(i2) + P / 2; if (cx < ML || cx > plotR || cx - last < 44) continue;
            last = cx;
            sv('line', { x1: cx.toFixed(1), x2: cx.toFixed(1), y1: G.bottom, y2: G.bottom + 4, stroke: 'var(--lc-axis)' }, p.g);
            var tl = sv('text', { x: cx.toFixed(1), y: p.height - 6, 'text-anchor': 'middle' }, p.g); tl.textContent = xl(i2);
          }
        }
      });
      renderOverview();
      drawHover();
      var a = Math.max(0, Math.ceil(v0 - 1e-9)), b = Math.min(N, Math.floor(v1 + 1e-9)) - 1; if (b < a) b = a;
      readout.textContent = xl(a) + '–' + xl(b) + ' · ' + (b - a + 1) + ' of ' + N + ' levels';
      presetBtns.forEach(function (pb) { pb.setAttribute('aria-pressed', String(Math.abs(pb._r[0] - v0) < .5 && Math.abs(pb._r[1] - v1) < .5)); });
      bIn.disabled = v1 - v0 <= minSpan + 1e-9; bOut.disabled = v1 - v0 >= N - 1e-9;
      if (!tableWrap.hidden) renderTable();
    }

    var ovW = -1;
    function ox(i) { return ML + i * (W - ML - MR) / N; }
    function oi(clientX) { var r = ov.getBoundingClientRect(); return clamp((clientX - r.left - ML) * N / (W - ML - MR), 0, N); }
    function renderOverview() {
      ov.setAttribute('viewBox', '0 0 ' + W + ' ' + OVH); ov.setAttribute('width', W);
      if (ovW !== W) {
        ovW = W; var p = panels[0], s = p.series[0], parts = [], bpx = 2, nb = Math.ceil((W - ML - MR) / bpx), K = catKeys.length;
        var mx = new Float64Array(nb * K).fill(-Infinity), lo = p.lo, hi = p.hi;
        for (var i = 0; i < N; i++) {
          var v = s.vals[i]; if (v === null) continue; var b = Math.min(nb - 1, Math.floor((ox(i + .5) - ML) / bpx));
          var ci = catIdx ? Math.max(0, catIdx[i]) : 0; if (v > mx[b * K + ci]) mx[b * K + ci] = v;
        }
        parts.push('<rect x="' + ML + '" y="0" width="' + (W - ML - MR) + '" height="' + OVH + '" fill="var(--lc-range)" rx="3"/>');
        for (var c = 0; c < nb; c++) {
          var col = []; for (var q = 0; q < K; q++) if (mx[c * K + q] > lo) col.push([mx[c * K + q], q]);
          col.sort(function (a, b) { return b[0] - a[0]; });
          col.forEach(function (e) {
            var hh = (OVH - 6) * (clamp(e[0], lo, hi) - lo) / (hi - lo);
            parts.push('<rect fill="' + (catOf ? catColor(catKeys[e[1]]) : s.color) + '" fill-opacity=".55" x="' + (ML + c * bpx) + '" y="' + (OVH - 2 - hh).toFixed(1) + '" width="' + bpx + '" height="' + hh.toFixed(1) + '"/>');
          });
        }
        ovData.innerHTML = parts.join('');
      }
      var a = ox(v0), b = ox(v1);
      ovBrush.innerHTML = '<rect x="' + ML + '" y="0" width="' + Math.max(0, a - ML).toFixed(1) + '" height="' + OVH + '" fill="var(--lc-dim)"/>' +
        '<rect x="' + b.toFixed(1) + '" y="0" width="' + Math.max(0, W - MR - b).toFixed(1) + '" height="' + OVH + '" fill="var(--lc-dim)"/>' +
        '<rect x="' + a.toFixed(1) + '" y=".75" width="' + Math.max(1, b - a).toFixed(1) + '" height="' + (OVH - 1.5) + '" fill="var(--lc-brush)" stroke="var(--lc-1)" stroke-width="1.5" rx="3"/>' +
        '<rect x="' + (a - 3).toFixed(1) + '" y="' + (OVH / 2 - 9) + '" width="6" height="18" rx="2" fill="var(--lc-surface)" stroke="var(--lc-1)" stroke-width="1.5"/>' +
        '<rect x="' + (b - 3).toFixed(1) + '" y="' + (OVH / 2 - 9) + '" width="6" height="18" rx="2" fill="var(--lc-surface)" stroke="var(--lc-1)" stroke-width="1.5"/>';
    }

    function drawHover() {
      var P = ppl();
      panels.forEach(function (p, k) {
        var G = panelGeom(p, k); p.hg.textContent = '';
        if (hover < 0 || hover + 1 <= v0 || hover >= v1) return;
        var bw = Math.max(P, 3), x = pxL(hover) + P / 2 - bw / 2;
        sv('rect', { x: Math.max(ML, x).toFixed(1), y: G.top, width: Math.max(1, Math.min(x + bw, W - MR) - Math.max(ML, x)).toFixed(1), height: G.bottom - G.top, fill: 'var(--lc-band)' }, p.hg);
        p.series.forEach(function (s) {
          var v = s.vals[hover]; if (!s.line || v === null) return;
          sv('circle', { cx: (pxL(hover) + P / 2).toFixed(1), cy: G.y(v).toFixed(1), r: 4, fill: s.color, stroke: 'var(--lc-surface)', 'stroke-width': 2 }, p.hg);
        });
      });
    }
    function row(parent, key, value, label) {
      var r = h('div', 'lc-tr', parent), k = h('i', 'lc-k' + (key ? '' : ' lc-k0'), r); if (key) k.style.background = key;
      h('b', null, r, value); h('span', null, r, label); return r;
    }
    function placeTip(i, ev) {
      var rr = root.getBoundingClientRect(), sr = stage.getBoundingClientRect(), x, yy;
      if (ev) { x = ev.clientX - rr.left + 14; yy = ev.clientY - rr.top + 14; }
      else { x = sr.left - rr.left + pxL(i) + ppl() / 2 + 12; yy = sr.top - rr.top + 30; }
      if (x + tip.offsetWidth > root.clientWidth - 4) x = Math.max(4, x - tip.offsetWidth - 28);
      if (yy + tip.offsetHeight > root.clientHeight) yy = Math.max(0, root.clientHeight - tip.offsetHeight);
      tip.style.left = x + 'px'; tip.style.top = yy + 'px';
    }
    function setHover(i, ev) {
      if (i >= 0 && i === hover && !tip.hidden) { placeTip(i, ev); return; }
      hover = i; drawHover();
      if (i < 0) { tip.hidden = true; return; }
      tip.textContent = '';
      var head = h('div', 'lc-tt', tip); h('b', null, head, xl(i));
      if (catOf && catKeys.length > 1) { var cs = h('span', 'lc-sw', head), ci = h('i', null, cs); ci.style.background = catColor(catOf[i]); cs.appendChild(document.createTextNode(catName(catOf[i]))); }
      panels.forEach(function (p) {
        p.series.forEach(function (s) {
          row(tip, s.line ? s.color : (catOf ? catColor(catOf[i]) : s.color), fmt(s.vals[i], p.format), s.name);
        });
      });
      tipFields.forEach(function (t) { row(tip, null, fmt(num(t.vals[i]) !== null ? num(t.vals[i]) : t.vals[i], t.format), t.label); });
      markers.forEach(function (m) { if (m.i === i && m.label) h('div', 'lc-tm', tip, '◆ ' + m.label); });
      ranges.forEach(function (r) { if (i >= r.i0 && i < r.i1 && r.label) h('div', 'lc-tm', tip, r.label); });
      if (spec.link && (!ev || ev.pointerType === 'mouse')) h('div', 'lc-tl', tip, ev ? 'click to open ' + xl(i) : 'Enter opens ' + xl(i));
      tip.hidden = false; placeTip(i, ev);
    }
    function openLink(i) {
      if (!spec.link) return;
      var a = document.createElement('a');
      a.href = String(spec.link).replace(/\{x\}/g, encodeURIComponent(xv(i))).replace(/\{i\}/g, String(i));
      a.target = spec.linkTarget || '_blank'; a.rel = 'noopener'; document.body.appendChild(a); a.click(); a.remove();
    }
    function renderTable() {
      tableWrap.textContent = '';
      var a = Math.max(0, Math.ceil(v0 - 1e-9)), b = Math.min(N, Math.floor(v1 + 1e-9)), cap = Math.min(b, a + 1000);
      var t = h('table', null, tableWrap), tr = h('tr', null, h('thead', null, t)), body = h('tbody', null, t);
      var colsT = [];
      panels.forEach(function (p) { p.series.forEach(function (s) { colsT.push({ name: s.name, vals: s.vals, f: p.format }); }); });
      tipFields.forEach(function (f) { colsT.push({ name: f.label, vals: f.vals, f: f.format }); });
      h('th', null, tr, 'level'); h('th', null, tr, catOf ? 'tier' : ''); colsT.forEach(function (c) { h('th', null, tr, c.name); });
      for (var i = a; i < cap; i++) {
        var r = h('tr', null, body); h('td', null, r, xl(i)); h('td', null, r, catOf ? catName(catOf[i]) : '');
        colsT.forEach(function (c) { var v = c.vals[i]; h('td', null, r, fmt(num(v) !== null ? num(v) : v, c.f)); });
      }
      if (cap < b) h('div', 'lc-tl', tableWrap, 'First 1000 of ' + (b - a) + ' visible levels: zoom in to list the rest.');
    }
    function flashHint() {
      hint.classList.add('lc-flash'); clearTimeout(hintTimer);
      hintTimer = setTimeout(function () { hint.classList.remove('lc-flash'); }, 1200);
    }

    // events
    bIn.addEventListener('click', function () { zoomAt(2, hover >= 0 ? hover + .5 : (v0 + v1) / 2); });
    bOut.addEventListener('click', function () { zoomAt(.5, hover >= 0 ? hover + .5 : (v0 + v1) / 2); });
    bTable.addEventListener('click', function () {
      tableWrap.hidden = !tableWrap.hidden; bTable.setAttribute('aria-pressed', String(!tableWrap.hidden)); if (!tableWrap.hidden) renderTable();
    });
    stage.addEventListener('wheel', function (e) {
      var unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 400 : 1, horiz = Math.abs(e.deltaX) > Math.abs(e.deltaY);
      if (e.ctrlKey || e.metaKey) { e.preventDefault(); zoomAt(Math.exp(-e.deltaY * unit * 0.002), fracAt(e.clientX)); }
      else if (horiz || e.shiftKey) { e.preventDefault(); var d = (horiz ? e.deltaX : e.deltaY) * unit; setView(v0 + d / ppl(), v1 + d / ppl(), true); }
      else flashHint();
    }, { passive: false });
    stage.addEventListener('pointerdown', function (e) {
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      ptrs.set(e.pointerId, e.clientX);
      try { stage.setPointerCapture(e.pointerId); } catch (err) { /* synthetic events */ }
      if (ptrs.size === 1) pan = { x0: e.clientX, y0: e.clientY, a: v0, b: v1, moved: false, id: e.pointerId };
      else if (ptrs.size === 2) {
        var xs = Array.from(ptrs.values()); pinch = { d: Math.max(10, Math.abs(xs[0] - xs[1])), a: v0, b: v1, c: fracAt((xs[0] + xs[1]) / 2) }; pan = null;
      }
    });
    stage.addEventListener('pointermove', function (e) {
      if (ptrs.has(e.pointerId)) ptrs.set(e.pointerId, e.clientX);
      if (pinch && ptrs.size >= 2) {
        var xs = Array.from(ptrs.values()), span = (pinch.b - pinch.a) * pinch.d / Math.max(10, Math.abs(xs[0] - xs[1]));
        span = clamp(span, minSpan, N); var r = (pinch.c - pinch.a) / (pinch.b - pinch.a);
        setView(pinch.c - r * span, pinch.c - r * span + span); tip.hidden = true; return;
      }
      if (pan && pan.id === e.pointerId) {
        var dx = e.clientX - pan.x0;
        if (!pan.moved && (Math.abs(dx) > 4 || Math.abs(e.clientY - pan.y0) > 4)) { pan.moved = true; stage.classList.add('lc-grab'); }
        if (pan.moved) { var d = -dx * (pan.b - pan.a) / (W - ML - MR); v0 = pan.a; v1 = pan.b; setView(pan.a + d, pan.b + d, true); hover = -1; tip.hidden = true; }
        return;
      }
      if (e.pointerType === 'mouse') setHover(inPlot(e.clientX) ? idxAt(e.clientX) : -1, e);
    });
    function endPtr(e) {
      ptrs.delete(e.pointerId); stage.classList.remove('lc-grab');
      if (pan && pan.id === e.pointerId && !pan.moved && e.type === 'pointerup' && inPlot(e.clientX)) {
        var i = idxAt(e.clientX);
        if (e.pointerType === 'mouse') openLink(i); else setHover(i, e);
      }
      if (ptrs.size < 2) pinch = null;
      if (!ptrs.size) pan = null;
    }
    stage.addEventListener('pointerup', endPtr); stage.addEventListener('pointercancel', endPtr);
    stage.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse' && !pan) setHover(-1); });
    ov.addEventListener('pointerdown', function (e) {
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      var r = ov.getBoundingClientRect(), x = e.clientX - r.left, a = ox(v0), b = ox(v1), mode;
      var all = v1 - v0 >= N - 1e-6;  // window covers the whole strip: a drag selects a new range
      if (!all && Math.abs(x - a) <= 8 && Math.abs(x - a) <= Math.abs(x - b)) mode = 'l'; else if (!all && Math.abs(x - b) <= 8) mode = 'r';
      else if (!all && x > a && x < b && !e.shiftKey) mode = 'move'; else mode = 'new';
      odrag = { mode: mode, x: e.clientX, a: v0, b: v1, at: oi(e.clientX), moved: false };
      try { ov.setPointerCapture(e.pointerId); } catch (err) { /* synthetic events */ }
      e.preventDefault();
    });
    ov.addEventListener('pointermove', function (e) {
      if (!odrag) {
        var r = ov.getBoundingClientRect(), x = e.clientX - r.left, a = ox(v0), b = ox(v1);
        ovWrap.style.cursor = v1 - v0 >= N - 1e-6 ? 'crosshair' : Math.abs(x - a) <= 8 || Math.abs(x - b) <= 8 ? 'ew-resize' : x > a && x < b ? 'grab' : 'crosshair'; return;
      }
      var i = oi(e.clientX); if (Math.abs(e.clientX - odrag.x) > 3) odrag.moved = true;
      if (odrag.mode === 'l') setView(Math.min(i, v1 - minSpan), v1);
      else if (odrag.mode === 'r') setView(v0, Math.max(i, v0 + minSpan));
      else if (odrag.mode === 'move') { var d = (e.clientX - odrag.x) * N / (W - ML - MR); v0 = odrag.a; v1 = odrag.b; setView(odrag.a + d, odrag.b + d, true); }
      else if (odrag.moved) { var lo = Math.min(odrag.at, i), hi = Math.max(odrag.at, i); if (hi - lo < minSpan) { var m = (lo + hi) / 2; lo = m - minSpan / 2; hi = m + minSpan / 2; } setView(lo, hi); }
    });
    function endO(e) {
      if (odrag && odrag.mode === 'new' && !odrag.moved && e.type === 'pointerup') { var s = v1 - v0, c = oi(e.clientX); setView(c - s / 2, c + s / 2); }
      odrag = null;
    }
    ov.addEventListener('pointerup', endO); ov.addEventListener('pointercancel', endO);
    root.addEventListener('keydown', function (e) {
      if (e.target !== root) return;
      var c = hover >= 0 ? hover : clamp(Math.floor((v0 + v1) / 2), 0, N - 1), k = e.key;
      if (k === 'ArrowRight' || k === 'ArrowLeft' || k === 'Home' || k === 'End') {
        c = k === 'Home' ? 0 : k === 'End' ? N - 1 : clamp(c + (k === 'ArrowRight' ? 1 : -1) * (e.shiftKey ? 10 : 1), 0, N - 1);
        var s = v1 - v0; if (c < v0) setView(c, c + s); else if (c + 1 > v1) setView(c + 1 - s, c + 1);
        setHover(c);
      } else if (k === '+' || k === '=') zoomAt(2, c + .5);
      else if (k === '-' || k === '_') zoomAt(.5, c + .5);
      else if (k === '0') setView(0, N);
      else if (k === 'Enter' && hover >= 0) openLink(hover);
      else if (k === 'Escape') setHover(-1);
      else return;
      e.preventDefault();
    });
    function outside(e) { if (!root.contains(e.target) && hover >= 0) setHover(-1); }
    document.addEventListener('pointerdown', outside);
    var ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(function () { if (stage.clientWidth !== W) schedule(); }) : null;
    if (ro) ro.observe(root); else global.addEventListener('resize', schedule);

    if (spec.view) { var a0 = idxOf(num(spec.view[0])), b0 = idxOf(num(spec.view[1])) + 1; v0 = 0; v1 = N; setView(a0, b0); }
    render();
    return {
      setView: function (a, b) { setView(idxOf(num(a)), idxOf(num(b)) + 1); render(); },
      reset: function () { setView(0, N); render(); },
      render: render,
      hover: function (x) { setHover(x == null ? -1 : idxOf(num(x))); },
      view: function () { return { from: xv(Math.max(0, Math.ceil(v0 - 1e-9))), to: xv(Math.min(N, Math.floor(v1 + 1e-9)) - 1), span: v1 - v0 }; },
      destroy: function () { if (ro) ro.disconnect(); document.removeEventListener('pointerdown', outside); root.textContent = ''; }
    };
  }

  function mountAll(scope) {
    var list = (scope || document).querySelectorAll('script.lc-spec[type="application/json"]');
    Array.prototype.forEach.call(list, function (sc) {
      if (sc.getAttribute('data-mounted')) return; sc.setAttribute('data-mounted', '1');
      var el = sc.getAttribute('data-for') ? document.getElementById(sc.getAttribute('data-for')) : sc.previousElementSibling;
      if (!el) return;
      try { el.levelChart = mount(el, JSON.parse(sc.textContent)); }
      catch (err) { el.textContent = 'Chart failed: ' + err.message; if (global.console) console.error(err); }
    });
  }
  global.LevelChart = { mount: mount, mountAll: mountAll, version: 1 };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { mountAll(); });
  else mountAll();
})(window);
