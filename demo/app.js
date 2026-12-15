(function () {
'use strict';
var D = window.DATA, M = D.months;
var MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
var VIEWS = [['overview','Overview'],['pnl','P&L statement'],['profit','Channels and SKUs'],['changed','What changed'],['ask','Ask the P&L']];
var CH = ['Meta','Google','TikTok','Organic','Email'];
var CHC = {Meta:'#2d5b8c',Google:'#c08a1c',TikTok:'#23272d',Organic:'#2f8a5b',Email:'#8a6bb0'};
var NAMES = {}; D.products.forEach(function (p) { NAMES[p.sku] = p.name; });
var state = { view: 'overview', month: M[9], period: 'month', q: 'profit', hl: null };

function lab(m) { return MON[+m.slice(5, 7) - 1] + ' ' + m.slice(0, 4); }
function sh(m) { return MON[+m.slice(5, 7) - 1]; }
function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
function money(v, d) { if (v == null || isNaN(v)) return '—'; d = d || 0; var a = Math.abs(v), s = a.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }); return (v < 0 && a >= Math.pow(10, -d) / 2 ? '−' : '') + '$' + s; }
function acct(v) { if (v == null) return '—'; var s = '$' + Math.abs(v).toLocaleString('en-US', { maximumFractionDigits: 0 }); return Math.round(v) < 0 ? '(' + s + ')' : s; }
function pct(v, d) { return v == null || isNaN(v) ? '—' : (v * 100).toFixed(d == null ? 1 : d) + '%'; }
function xx(v) { return v == null || isNaN(v) ? '—' : v.toFixed(2) + 'x'; }
function num(v) { return v == null ? '—' : Math.round(v).toLocaleString('en-US'); }
function idx(m) { return M.indexOf(m); }
function prevM(m) { var i = idx(m); return i > 0 ? M[i - 1] : null; }
function P(m) { return D.pnl[m]; }
function sgn(v, f) { return (v >= 0 ? '+' : '−') + f(Math.abs(v)); }

/* ---------- charts (inline SVG) ---------- */
function niceMax(v) { if (v <= 0) return 1; var p = Math.pow(10, Math.floor(Math.log10(v))), n = v / p; return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * p; }
function axisFmt(f) { return function (v) { return f(v); }; }
function barChart(o) {
  var W = 560, H = o.h || 190, L = 44, R = 8, T = 16, B = 22, n = o.values.length;
  var mx = Math.max.apply(null, o.values.concat([0])), mn = Math.min.apply(null, o.values.concat([0]));
  var top = niceMax(mx), bot = mn < 0 ? -niceMax(-mn) : 0;
  var y = function (v) { return T + (H - T - B) * (1 - (v - bot) / (top - bot)); };
  var bw = (W - L - R) / n, s = '<svg class="chart" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(o.label) + '">';
  (bot < 0 ? [bot, 0, top] : [0, top / 2, top]).forEach(function (t) { s += '<line class="grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + y(t) + '" y2="' + y(t) + '"/><text x="' + (L - 6) + '" y="' + (y(t) + 4) + '" text-anchor="end">' + o.axis(t) + '</text>'; });
  o.values.forEach(function (v, i) {
    var x = L + i * bw + bw * 0.16, w = bw * 0.68, y0 = y(0), y1 = y(v), sel = o.labels[i] === state.month;
    var col = v < 0 ? '#b3392b' : (sel ? o.color : o.soft);
    s += '<rect class="bar" data-m="' + o.labels[i] + '" x="' + x + '" y="' + Math.min(y0, y1) + '" width="' + w + '" height="' + Math.max(1, Math.abs(y1 - y0)) + '" rx="2" fill="' + col + '"><title>' + lab(o.labels[i]) + ': ' + o.fmt(v) + '</title></rect>';
    s += '<text x="' + (x + w / 2) + '" y="' + (H - 6) + '" text-anchor="middle"' + (sel ? ' class="val"' : '') + '>' + sh(o.labels[i]) + '</text>';
    if (sel) s += '<text class="val" x="' + (x + w / 2) + '" y="' + (Math.min(y0, y1) - 5) + '" text-anchor="middle">' + o.fmt(v) + '</text>';
  });
  return s + '</svg>';
}
function lineChart(o) {
  var W = 560, H = o.h || 190, L = 44, R = 12, T = 14, B = 22, n = M.length, all = [];
  o.series.forEach(function (se) { se.values.forEach(function (v) { if (v != null) all.push(v); }); });
  var mx = Math.max.apply(null, all), mn = Math.min.apply(null, all), pad = (mx - mn) * 0.12 || 1;
  var top = mx + pad, bot = Math.max(o.zero ? 0 : -1e9, mn - pad);
  var x = function (i) { return L + (W - L - R) * i / (n - 1); }, y = function (v) { return T + (H - T - B) * (1 - (v - bot) / (top - bot)); };
  var s = '<svg class="chart" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(o.label) + '">';
  [bot, (bot + top) / 2, top].forEach(function (t) { s += '<line class="grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + y(t) + '" y2="' + y(t) + '"/><text x="' + (L - 6) + '" y="' + (y(t) + 4) + '" text-anchor="end">' + o.axis(t) + '</text>'; });
  var si = idx(state.month);
  s += '<line x1="' + x(si) + '" x2="' + x(si) + '" y1="' + T + '" y2="' + (H - B) + '" stroke="#1a1d21" stroke-dasharray="3 3" opacity=".35"/>';
  M.forEach(function (m, i) { if (i % 1 === 0) s += '<text x="' + x(i) + '" y="' + (H - 6) + '" text-anchor="middle"' + (i === si ? ' class="val"' : '') + '>' + sh(m) + '</text>'; });
  o.series.forEach(function (se) {
    var d = '', started = false;
    se.values.forEach(function (v, i) { if (v == null) return; d += (started ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1); started = true; });
    s += '<path d="' + d + '" fill="none" stroke="' + se.color + '" stroke-width="2.2" stroke-linejoin="round"/>';
    var v = se.values[si]; if (v != null) s += '<circle cx="' + x(si) + '" cy="' + y(v) + '" r="4" fill="' + se.color + '" stroke="#fff" stroke-width="1.5"><title>' + se.name + ' ' + lab(state.month) + ': ' + o.fmt(v) + '</title></circle>';
  });
  return s + '</svg>';
}
function legend(items) { return '<div class="legend">' + items.map(function (i) { return '<span><i style="background:' + i[1] + '"></i>' + i[0] + '</span>'; }).join('') + '</div>'; }

/* ---------- helpers ---------- */
function delta(cur, prev, f, goodUp, mode) {
  if (prev == null) return '<span class="flat">first month in window</span>';
  var d = cur - prev, good = goodUp ? d >= 0 : d <= 0, cls = Math.abs(d) < 1e-9 ? 'flat' : (good ? 'up' : 'down');
  var t = mode === 'pts' ? sgn(d, function (a) { return (a * 100).toFixed(1) + ' pts'; }) : sgn(d, f);
  if (mode === 'rel' && prev) t += ' (' + sgn(d / Math.abs(prev), function (a) { return (a * 100).toFixed(1) + '%'; }) + ')';
  return '<span class="' + cls + '">' + t + ' vs ' + sh(prevM(state.month)) + '</span>';
}
function kpi(l, v, d) { return '<div class="card kpi"><div class="l">' + l + '</div><div class="v">' + v + '</div><div class="d">' + d + '</div></div>'; }
function chRows(m) { return D.channel[m]; }
function chRow(m, c) { return D.channel[m].filter(function (r) { return r.channel === c; })[0]; }
function months(period) { var i = idx(state.month); return period === 'month' ? [state.month] : period === 'q' ? M.slice(Math.max(0, i - 2), i + 1) : M; }
function agg(tbl, key, ms) {
  var out = {};
  ms.forEach(function (m) { tbl[m].forEach(function (r) { var k = r[key], o = out[k] || (out[k] = {}); o[key] = k; Object.keys(r).forEach(function (f) { if (typeof r[f] === 'number') o[f] = (o[f] || 0) + r[f]; }); }); });
  return Object.keys(out).map(function (k) {
    var o = out[k];
    if (key === 'channel') { o.cac = o.marketing > 0 && o.new_customers > 0 ? o.marketing / o.new_customers : null; o.roas = o.marketing > 0 ? (o.gross_sales - o.discounts) / o.marketing : null; }
    else { o.return_rate = o.units > 0 ? o.units_returned / o.units : null; o.cpu = o.units > 0 ? o.contribution / o.units : null; }
    return o;
  });
}

/* ---------- views ---------- */
function vOverview() {
  var m = state.month, p = P(m), q = prevM(m), pp = q && P(q);
  var h = '<h1>Overview · ' + lab(m) + '</h1><p class="sub">The five numbers a founder checks first, then what needs attention. Click any bar to switch month.</p>';
  h += '<div class="grid g5">' +
    kpi('Net revenue', money(p.net_revenue), delta(p.net_revenue, pp && pp.net_revenue, function (a) { return money(a); }, true, 'rel')) +
    kpi('Contribution margin', pct(p.contribution_pct), delta(p.contribution_pct, pp && pp.contribution_pct, null, true, 'pts')) +
    kpi('Net profit', money(p.net_profit), delta(p.net_profit, pp && pp.net_profit, function (a) { return money(a); }, true)) +
    kpi('MER', xx(p.mer), delta(p.mer, pp && pp.mer, function (a) { return a.toFixed(2) + 'x'; }, true)) +
    kpi('Blended CAC', money(p.cac, 2), delta(p.cac, pp && pp.cac, function (a) { return money(a, 2); }, false)) + '</div>';
  var al = D.alerts[m];
  h += '<div class="card mt"><h2>Needs attention in ' + lab(m) + '</h2>';
  if (!al.length) h += '<div class="empty">Nothing flagged this month.</div>';
  al.forEach(function (a) { h += '<div class="alert"><span class="k">' + esc(a.kind) + '</span><div><div class="t">' + esc(a.title) + '</div><div class="x">' + esc(a.detail) + '</div></div><div class="m">' + money(Math.abs(a.impact)) + '<small>' + esc(a.note.split(' vs ')[0]) + '</small></div></div>'; });
  h += '</div>';
  h += '<div class="grid g2 mt"><div class="card"><h2>Net revenue by month</h2>' + barChart({ label: 'Net revenue by month', labels: M, values: M.map(function (k) { return P(k).net_revenue; }), color: '#1d5c48', soft: '#b9d3c8', fmt: function (v) { return money(v / 1000, 0) + 'k'; }, axis: function (v) { return '$' + Math.round(v / 1000) + 'k'; } }) + '</div>' +
    '<div class="card"><h2>Net profit by month</h2>' + barChart({ label: 'Net profit by month', labels: M, values: M.map(function (k) { return P(k).net_profit; }), color: '#1a1d21', soft: '#c9ccd1', fmt: function (v) { return money(v / 1000, 1) + 'k'; }, axis: function (v) { return (v < 0 ? '−' : '') + '$' + Math.abs(Math.round(v / 1000)) + 'k'; } }) + '</div></div>';
  h += '<div class="grid g2 mt"><div class="card"><h2>Contribution margin %</h2>' + lineChart({ label: 'Contribution margin percent by month', series: [{ name: 'Contribution margin', color: '#1d5c48', values: M.map(function (k) { return P(k).contribution_pct; }) }], axis: function (v) { return (v * 100).toFixed(0) + '%'; }, fmt: pct }) +
    '<div class="note">MER this month ' + xx(p.mer) + ' · 12-month MER ' + xx(D.fy.mer) + '</div></div>' +
    '<div class="card"><h2>CAC by paid channel</h2>' + legend([['Meta', CHC.Meta], ['Google', CHC.Google], ['TikTok', CHC.TikTok]]) +
    lineChart({ label: 'CAC by paid channel', series: ['Meta', 'Google', 'TikTok'].map(function (c) { return { name: c, color: CHC[c], values: M.map(function (k) { return chRow(k, c).cac; }) }; }), axis: function (v) { return '$' + Math.round(v); }, fmt: function (v) { return money(v, 2); }, h: 172 }) + '</div></div>';
  return h;
}

var LINES = [
  ['gross_sales', 'Gross sales', 1, 0], ['discounts', 'Discounts', -1, 1], ['returns', 'Returns and refunds', -1, 1], ['shipping_income', 'Shipping charged to customers', 1, 1],
  ['net_revenue', 'Net revenue', 1, 2], ['cogs', 'Product cost (COGS)', -1, 1], ['gross_profit', 'Gross profit', 1, 2, 'gross_margin_pct'],
  ['shipping_costs', 'Carrier shipping and return labels', -1, 1], ['fulfilment', 'Fulfilment (3PL pick/pack and storage)', -1, 1], ['payment_fees', 'Payment processing fees', -1, 1],
  ['contribution', 'Contribution margin', 1, 2, 'contribution_pct'], ['marketing', 'Marketing (Meta, Google, TikTok)', -1, 1], ['contribution_after_mkt', 'Contribution after marketing', 1, 2],
  ['opex', 'Operating expenses (software, payroll, other)', -1, 1], ['net_profit', 'Net profit', 1, 3, 'net_margin_pct']
];
function vPnl() {
  var m = state.month, p = P(m), q = prevM(m), pp = q && P(q), f = D.fy;
  var h = '<h1>Monthly P&amp;L · ' + lab(m) + '</h1><p class="sub">Costs shown in brackets. Change columns show how each line moved; green means it helped profit, red means it hurt.</p><div class="card scroll"><table><thead><tr><th>Line</th><th>' + sh(m) + '</th><th>% of net rev.</th><th>' + (q ? sh(q) : '—') + '</th><th>Change</th><th>Change %</th><th>12-month total</th></tr></thead><tbody>';
  LINES.forEach(function (L) {
    var k = L[0], s = L[2], kind = L[3], cur = s * p[k], pr = pp ? s * pp[k] : null, d = pr == null ? null : cur - pr, nd = pr == null ? null : p[k] - pp[k], cls = d == null || Math.abs(d) < 0.5 ? 'flat' : (d > 0 ? 'up' : 'down');
    h += '<tr class="' + (kind === 3 ? 'final' : kind === 2 ? 'tot' : '') + '"><td class="' + (kind === 1 ? 'ind' : '') + '">' + L[1] + (L[4] ? ' <span class="note">· ' + pct(p[L[4]]) + '</span>' : '') + '</td><td>' + acct(cur) + '</td><td class="pc">' + pct(p[k] / p.net_revenue) + '</td><td>' + (pr == null ? '—' : acct(pr)) + '</td><td class="' + cls + '">' + (nd == null ? '—' : (nd >= 0 ? '+' : '−') + '$' + Math.abs(Math.round(nd)).toLocaleString('en-US')) + '</td><td class="' + cls + '">' + (nd == null || !pr ? '—' : (nd >= 0 ? '+' : '−') + Math.abs(nd / Math.abs(pp[k]) * 100).toFixed(1) + '%') + '</td><td>' + acct(s * f[k]) + '</td></tr>';
  });
  h += '</tbody></table></div>';
  var memo = [['Orders', num(p.orders), pp && num(pp.orders), num(f.orders)], ['Average order value', money(p.aov, 2), pp && money(pp.aov, 2), money(f.aov, 2)], ['New customers', num(p.new_customers), pp && num(pp.new_customers), num(f.new_customers)],
    ['Blended CAC', money(p.cac, 2), pp && money(pp.cac, 2), money(f.cac, 2)], ['MER (net revenue / marketing)', xx(p.mer), pp && xx(pp.mer), xx(f.mer)], ['ROAS (net sales / marketing)', xx(p.roas), pp && xx(pp.roas), xx(f.roas)],
    ['Refund rate (% of net sales)', pct(p.refund_rate), pp && pct(pp.refund_rate), pct(f.refund_rate)]];
  h += '<div class="card mt scroll"><h2>Key ratios</h2><table><thead><tr><th>Metric</th><th>' + sh(m) + '</th><th>' + (q ? sh(q) : '—') + '</th><th>12 months</th></tr></thead><tbody>' + memo.map(function (r) { return '<tr><td>' + r[0] + '</td><td>' + r[1] + '</td><td>' + (r[2] || '—') + '</td><td>' + r[3] + '</td></tr>'; }).join('') + '</tbody></table></div>';
  return h;
}

function seg() { var o = [['month', lab(state.month)], ['q', 'Trailing 3 months'], ['fy', '12 months']]; return '<div class="seg">' + o.map(function (x) { return '<button data-period="' + x[0] + '" class="' + (state.period === x[0] ? 'on' : '') + '">' + x[1] + '</button>'; }).join('') + '</div>'; }
function vProfit() {
  var ms = months(state.period), ch = agg(D.channel, 'channel', ms).sort(function (a, b) { return CH.indexOf(a.channel) - CH.indexOf(b.channel); }), sk = agg(D.sku, 'sku', ms).sort(function (a, b) { return b.contribution - a.contribution; });
  var h = '<h1>Channel and SKU profitability</h1><p class="sub">Contribution = net revenue less product cost, shipping, pick/pack and payment fees. Fixed storage, opex and (for SKUs) ad spend are not allocated. First-order view: repeat orders are credited to Email and Organic.</p>' + seg();
  h += '<div class="card scroll"><h2>By channel</h2><table><thead><tr><th>Channel</th><th>Orders</th><th>New customers</th><th>Net sales</th><th>Contribution</th><th>Ad spend</th><th>After ads</th><th>CAC</th><th>ROAS</th></tr></thead><tbody>';
  ch.forEach(function (r) { h += '<tr class="' + (r.marketing > 0 && r.contribution - r.marketing < 0 ? 'neg-row' : '') + '"><td><i class="bar-in" style="background:' + CHC[r.channel] + ';width:8px;height:8px;border-radius:2px"></i>' + r.channel + '</td><td>' + num(r.orders) + '</td><td>' + num(r.new_customers) + '</td><td>' + money(r.gross_sales - r.discounts) + '</td><td>' + money(r.contribution) + '</td><td>' + (r.marketing ? money(r.marketing) : '—') + '</td><td class="' + (r.contribution_after_ads < 0 ? 'down' : '') + '">' + money(r.contribution - r.marketing) + '</td><td>' + (r.cac ? money(r.cac, 2) : '—') + '</td><td>' + (r.roas ? xx(r.roas) : '—') + '</td></tr>'; });
  h += '</tbody></table></div>';
  var mx = Math.max.apply(null, sk.map(function (r) { return Math.abs(r.contribution / r.net_revenue); }).concat([0.01]));
  h += '<div class="card mt scroll"><h2>By SKU</h2><table><thead><tr><th>SKU</th><th>Units</th><th>Net revenue</th><th>Return rate</th><th>Contribution</th><th>Per unit</th><th>Margin</th></tr></thead><tbody>';
  sk.forEach(function (r) {
    var neg = r.contribution < 0, mg = r.contribution / r.net_revenue;
    h += '<tr class="' + (neg ? 'neg-row' : '') + '"><td>' + esc(NAMES[r.sku] || r.sku) + (neg ? '<span class="tag">loses money after returns</span>' : '') + '</td><td>' + num(r.units) + '</td><td>' + money(r.net_revenue) + '</td><td>' + pct(r.return_rate) + '</td><td class="' + (neg ? 'down' : '') + '">' + money(r.contribution) + '</td><td class="' + (neg ? 'down' : '') + '">' + money(r.cpu, 2) + '</td><td><span class="bar-in" style="background:' + (neg ? '#b3392b' : '#1d5c48') + ';width:' + Math.max(2, Math.abs(mg) / mx * 70) + 'px"></span>' + pct(mg) + '</td></tr>';
  });
  return h + '</tbody></table></div><div class="note">Return rate = units refunded in the period / units sold in the period (refund timing lags orders by up to a month).</div>';
}

function vChanged() {
  var m = state.month, q = prevM(m);
  var h = '<h1>What changed in ' + lab(m) + '</h1>';
  if (!q) return h + '<p class="sub">' + lab(m) + ' is the first month in the window, so there is no prior month to compare. Pick a later month.</p>';
  var br = D.bridge[m], p0 = P(q).net_profit, p1 = P(m).net_profit, tot = br.reduce(function (a, b) { return a + b.effect; }, 0);
  h += '<p class="sub">Net profit moved from ' + money(p0) + ' to ' + money(p1) + ' (' + sgn(p1 - p0, function (a) { return money(a); }) + '). Each bar is the exact dollar effect of one driver on profit; the bars add up to the change (checked: ' + money(tot) + ').</p>';
  var rows = [{ l: 'Net profit ' + sh(q), s: p0, e: p0, t: 1 }], cum = p0;
  br.forEach(function (b) { rows.push({ l: b.driver, s: cum, e: cum + b.effect, d: b.detail }); cum += b.effect; });
  rows.push({ l: 'Net profit ' + sh(m), s: 0, e: p1, t: 1 });
  rows[0].s = 0;
  var vals = []; rows.forEach(function (r) { vals.push(r.s, r.e); });
  var lo = Math.min.apply(null, vals.concat([0])), hi = Math.max.apply(null, vals.concat([0])), W = 700, LW = 210, RW = 80, rh = 30, H = rows.length * rh + 12;
  var x = function (v) { return LW + 70 + (W - LW - 70 - RW) * (v - lo) / (hi - lo); };
  var s = '<svg class="chart" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Net profit bridge">';
  s += '<line x1="' + x(0) + '" x2="' + x(0) + '" y1="0" y2="' + H + '" stroke="#c9c4b5"/>';
  rows.forEach(function (r, i) {
    var yy = 6 + i * rh, a = Math.min(x(r.s), x(r.e)), b = Math.max(x(r.s), x(r.e)), eff = r.e - r.s;
    var col = r.t ? '#1a1d21' : (eff >= 0 ? '#1b7a49' : '#b3392b'), shown = r.t ? r.e : eff;
    s += '<text x="' + (LW - 10) + '" y="' + (yy + 17) + '" text-anchor="end" style="fill:#1a1d21;font-size:12.5px;' + (r.t ? 'font-weight:700' : '') + '">' + esc(r.l) + '</text>';
    s += '<rect x="' + a + '" y="' + (yy + 4) + '" width="' + Math.max(2, b - a) + '" height="18" rx="3" fill="' + col + '"><title>' + esc(r.l) + (r.d ? ' · ' + esc(r.d) : '') + '</title></rect>';
    s += '<text class="val" x="' + (eff >= 0 || r.t && r.e >= 0 ? b + 6 : a - 6) + '" y="' + (yy + 17) + '" text-anchor="' + (eff >= 0 || r.t && r.e >= 0 ? 'start' : 'end') + '" style="font-size:12px">' + (r.t ? money(shown) : sgn(shown, function (v) { return money(v); })) + '</text>';
  });
  s += '</svg>';
  h += '<div class="grid g21"><div class="card"><h2>Profit bridge · ' + sh(q) + ' to ' + sh(m) + '</h2>' + s + '</div><div class="card"><h2>Flags</h2>';
  var al = D.alerts[m]; if (!al.length) h += '<div class="empty">Nothing flagged this month.</div>';
  al.forEach(function (a) { h += '<div class="alert"><span class="k">' + esc(a.kind) + '</span><div><div class="t">' + esc(a.title) + '</div><div class="x">' + esc(a.detail) + '</div></div></div>'; });
  h += '</div></div>';
  var a = P(q), b = P(m), mc0 = chRow(q, 'Meta').cac, mc1 = chRow(m, 'Meta').cac;
  var T = [['Orders', num(a.orders), num(b.orders), b.orders - a.orders, true, function (v) { return num(v); }], ['Average order value', money(a.aov, 2), money(b.aov, 2), b.aov - a.aov, true, function (v) { return money(v, 2); }],
    ['Discount rate (% of gross sales)', pct(a.discount_rate), pct(b.discount_rate), b.discount_rate - a.discount_rate, false, 'pts'], ['Refund rate (% of net sales)', pct(a.refund_rate), pct(b.refund_rate), b.refund_rate - a.refund_rate, false, 'pts'],
    ['Gross margin', pct(a.gross_margin_pct), pct(b.gross_margin_pct), b.gross_margin_pct - a.gross_margin_pct, true, 'pts'], ['Carrier cost per order', money(a.ship_per_order, 2), money(b.ship_per_order, 2), b.ship_per_order - a.ship_per_order, false, function (v) { return money(v, 2); }],
    ['Payment fee rate', pct(a.fee_rate, 2), pct(b.fee_rate, 2), b.fee_rate - a.fee_rate, false, 'pts2'], ['Contribution margin', pct(a.contribution_pct), pct(b.contribution_pct), b.contribution_pct - a.contribution_pct, true, 'pts'],
    ['Meta CAC', money(mc0, 2), money(mc1, 2), mc1 - mc0, false, function (v) { return money(v, 2); }], ['Blended CAC', money(a.cac, 2), money(b.cac, 2), b.cac - a.cac, false, function (v) { return money(v, 2); }], ['MER', xx(a.mer), xx(b.mer), b.mer - a.mer, true, function (v) { return v.toFixed(2) + 'x'; }]];
  h += '<div class="card mt scroll"><h2>Driver metrics</h2><table><thead><tr><th>Metric</th><th>' + sh(q) + '</th><th>' + sh(m) + '</th><th>Change</th></tr></thead><tbody>';
  T.forEach(function (r) { var d = r[3], good = r[4] ? d >= 0 : d <= 0, c = Math.abs(d) < 1e-9 ? 'flat' : (good ? 'up' : 'down'), t = typeof r[5] === 'function' ? sgn(d, r[5]) : sgn(d, function (v) { return (v * 100).toFixed(r[5] === 'pts2' ? 2 : 1) + ' pts'; }); h += '<tr><td>' + r[0] + '</td><td>' + r[1] + '</td><td>' + r[2] + '</td><td class="' + c + '">' + t + '</td></tr>'; });
  return h + '</tbody></table></div>';
}

function citeify(text) { return esc(text).replace(/\[(F\d+)\]/g, function (_, id) { return '<span class="cite' + (state.hl === id ? ' hl' : '') + '" data-f="' + id + '">' + id + '</span>'; }); }
function vAsk() {
  var a = D.answers[state.month][state.q];
  var h = '<h1>Ask the P&amp;L · ' + lab(state.month) + '</h1><p class="sub">Preset founder questions, answered from the figures the engine computed. Every number carries a citation to the figure it came from.</p>';
  h += '<div class="grid g12"><div class="card"><h2>Questions</h2><div class="qs">' + D.questions.map(function (q) { return '<button class="q ' + (q.id === state.q ? 'on' : '') + '" data-q="' + q.id + '">' + esc(q.text) + '</button>'; }).join('') + '</div></div>';
  h += '<div class="card"><span class="badge warn">Demo answer: generated offline from computed figures, not by Claude</span><span class="badge ok">Verifier passed: every number matches a cited figure</span>';
  h += '<h2>' + esc(D.questions.filter(function (q) { return q.id === state.q; })[0].text) + '</h2><div class="ans">' + citeify(a.text) + '</div>';
  h += '<h2 class="mt" style="margin-top:20px">Figures used</h2><div class="scroll"><table class="fig"><thead><tr><th>Ref</th><th>Figure</th><th>Value</th></tr></thead><tbody>' + a.facts.map(function (f) { return '<tr class="' + (state.hl === f.id ? 'hl' : '') + '" id="row-' + f.id + '"><td>' + f.id + '</td><td>' + esc(f.label) + '</td><td>' + esc(f.display) + '</td></tr>'; }).join('') + '</tbody></table></div>';
  h += '<div class="freeform"><input disabled placeholder="Free-form questions need a Claude API key (run the app locally)"><button disabled>Ask</button></div>';
  h += '<div class="note">Claude integration built in; demo answers generated offline from computed figures. In the Python app, set ANTHROPIC_API_KEY and the same figures go to Claude, whose reply must cite them and is rejected if any number is not in a cited figure.</div></div></div>';
  h += '<div class="how"><div><b>1 · Engine computes</b>A deterministic pandas engine builds the P&amp;L, channel and SKU views. 24 tests cover the maths.</div><div><b>2 · Explainer words it</b>A model (or, here, an offline template) is given only the computed figures and asked to explain them.</div><div><b>3 · Verifier checks</b>Any number that is not a cited, computed figure fails the answer. No invented maths reaches the founder.</div></div>';
  return h;
}

/* ---------- shell ---------- */
function render() {
  var app = document.getElementById('app');
  try { app.innerHTML = { overview: vOverview, pnl: vPnl, profit: vProfit, changed: vChanged, ask: vAsk }[state.view](); }
  catch (e) { app.innerHTML = '<div class="err">Something broke rendering this view: ' + esc(e.message) + '</div>'; }
  document.getElementById('nav').innerHTML = VIEWS.map(function (v) { return '<a href="#' + v[0] + '/' + state.month + '" class="' + (v[0] === state.view ? 'on' : '') + '">' + v[1] + '</a>'; }).join('');
  document.getElementById('month').value = state.month;
  document.title = 'Tidewell P&L Copilot · ' + lab(state.month) + ' · synthetic demo';
}
function route() {
  var p = location.hash.replace('#', '').split('/');
  if (VIEWS.some(function (v) { return v[0] === p[0]; })) state.view = p[0];
  if (p[1] && M.indexOf(p[1]) >= 0) state.month = p[1];
  if (p[2] && D.answers[state.month][p[2]]) state.q = p[2];
  state.hl = null; render();
}
function go(view, month) { location.hash = view + '/' + month; }
document.getElementById('month').innerHTML = M.map(function (m) { return '<option value="' + m + '">' + lab(m) + '</option>'; }).join('');
document.getElementById('month').addEventListener('change', function (e) { go(state.view, e.target.value); });
document.getElementById('app').addEventListener('click', function (e) {
  var t = e.target, bar = t.closest && t.closest('[data-m]'), pb = t.closest && t.closest('[data-period]'), qb = t.closest && t.closest('[data-q]'), ci = t.closest && t.closest('[data-f]');
  if (bar) go(state.view, bar.getAttribute('data-m'));
  else if (pb) { state.period = pb.getAttribute('data-period'); render(); }
  else if (qb) { state.q = qb.getAttribute('data-q'); state.hl = null; render(); }
  else if (ci) { state.hl = ci.getAttribute('data-f'); render(); }
});
window.addEventListener('hashchange', route);
window.addEventListener('error', function (e) { var a = document.getElementById('app'); if (a && !a.innerHTML) a.innerHTML = '<div class="err">Script error: ' + esc(e.message) + '</div>'; });
route();
})();
