/* ============================================================
   charts.js — REAL-data visualizations + cleaning actions.
   Every chart pulls live data from the Flask /api/chart/* endpoints,
   which read the actual working dataset (no random simulation).
   ============================================================ */

let COLS = { numeric: [], categorical: [], datetime: [] };
const PALETTE = ['#6366f1', '#3b82f6', '#06b6d4', '#22c55e', '#f59e0b',
                 '#ef4444', '#ec4899', '#8b5cf6', '#14b8a6', '#f97316',
                 '#0ea5e9', '#a855f7'];

function toast(msg, ok = true, duration = 3500) {
    const t = document.getElementById('toast');
    if (!t) return;
    t.className = ok ? 'toast-ok' : 'toast-err';
    t.innerHTML =
        '<div class="toast-ic"><i class="fa-solid ' + (ok ? 'fa-circle-check' : 'fa-circle-exclamation') + '"></i></div>' +
        '<div class="toast-msg">' + msg + '</div>' +
        '<div class="toast-bar"></div>';
    t.style.display = 'flex';
    // restart entrance + progress animation
    t.classList.remove('toast-in');
    void t.offsetWidth;
    t.classList.add('toast-in');
    const bar = t.querySelector('.toast-bar');
    if (bar) { bar.style.animation = 'none'; void bar.offsetWidth; bar.style.animation = 'toastBar ' + duration + 'ms linear forwards'; }
    clearTimeout(window._toastTimer);
    window._toastTimer = setTimeout(() => {
        t.classList.remove('toast-in');
        t.classList.add('toast-out');
        setTimeout(() => { t.style.display = 'none'; t.classList.remove('toast-out'); }, 280);
    }, duration);
}

function themeColors() {
    const dark = !document.body.classList.contains('light-mode');
    return {
        dark,
        // brighter text in dark mode, darker text in light mode = comfortable contrast in both themes
        text: dark ? '#cbd5e1' : '#475569',
        grid: dark ? 'rgba(255,255,255,0.07)' : 'rgba(0,0,0,0.08)'
    };
}

function baseLayout(extra = {}) {
    const c = themeColors();
    const hoverBg = c.dark ? 'rgba(30,41,59,0.96)' : 'rgba(255,255,255,0.98)';
    const hoverBd = c.dark ? 'rgba(99,102,241,0.5)' : 'rgba(99,102,241,0.35)';
    return Object.assign({
        paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
        font: { color: c.text, size: 12, family: 'Inter, sans-serif' },
        autosize: true,
        // a touch more breathing room so titles, ticks & legends never crowd the card edges
        margin: { t: 28, b: 58, l: 60, r: 26 },
        xaxis: { gridcolor: c.grid, zerolinecolor: c.grid, showspikes: true,
                 spikethickness: 1, spikedash: 'dot', spikecolor: 'rgba(99,102,241,0.5)', spikemode: 'across' },
        yaxis: { gridcolor: c.grid, zerolinecolor: c.grid },
        legend: { font: { color: c.text }, bgcolor: 'rgba(0,0,0,0)' },
        showlegend: false,
        hoverlabel: {
            bgcolor: hoverBg, bordercolor: hoverBd,
            font: { color: c.text, size: 12, family: 'Inter, sans-serif' },
            align: 'left'
        },
        hovermode: 'closest',
        transition: { duration: 320, easing: 'cubic-in-out' }
    }, extra);
}

/* Pie / donut charts need their own layout: a big, centred circle with a
   tidy horizontal legend underneath instead of a cramped corner chart. */
function pieLayout(extra = {}) {
    const c = themeColors();
    return Object.assign({
        paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
        font: { color: c.text, size: 12 },
        autosize: true,
        margin: { t: 16, b: 56, l: 16, r: 16 },
        showlegend: true,
        legend: {
            orientation: 'h', x: 0.5, xanchor: 'center', y: -0.04, yanchor: 'top',
            font: { color: c.text, size: 12 }, bgcolor: 'rgba(0,0,0,0)'
        }
    }, extra);
}

function pieTrace(labels, values, hole = 0) {
    return {
        labels: labels, values: values, type: 'pie', hole: hole, sort: true,
        // fill the whole plot area so the pie is large and perfectly centred
        domain: { x: [0, 1], y: [0, 1] }, automargin: true,
        marker: { colors: PALETTE, line: { color: 'rgba(0,0,0,0.18)', width: 1 } },
        textinfo: 'percent', textposition: 'inside', insidetextorientation: 'horizontal',
        textfont: { size: 13 },
        hovertemplate: '%{label}: %{value} (%{percent})<extra></extra>'
    };
}


/* Re-theme every rendered Plotly chart when the user toggles dark/light mode
   so axis labels, legends and titles always follow the active theme. */
function applyChartTheme() {
    if (typeof Plotly === 'undefined') return;
    const c = themeColors();
    document.querySelectorAll('.js-plotly-plot').forEach(function (gd) {
        try {
            Plotly.relayout(gd, {
                'font.color': c.text,
                'legend.font.color': c.text,
                'xaxis.gridcolor': c.grid, 'xaxis.zerolinecolor': c.grid,
                'yaxis.gridcolor': c.grid, 'yaxis.zerolinecolor': c.grid
            });
        } catch (e) { /* charts without standard axes (pie, splom) just keep font.color */ }
    });
}
window.applyChartTheme = applyChartTheme;
const CONFIG = { responsive: true, displaylogo: false };

function empty(id, msg) {
    const el = document.getElementById(id);
    if (el) el.innerHTML = `<div class="empty-state" style="padding:30px;"><i class="fa-solid fa-chart-area"></i><p>${msg || 'Not enough data for this chart.'}</p></div>`;
}

function fill(id, items, selectedIndex = 0) {
    const el = document.getElementById(id);
    if (!el) return;
    el.innerHTML = (items || []).map((c, i) =>
        `<option value="${c}" ${i === selectedIndex ? 'selected' : ''}>${c}</option>`).join('');
}

async function getJSON(url) {
    const r = await fetch(url);
    return r.json();
}

async function initCharts() {
    try { COLS = await getJSON('/api/columns'); } catch (e) { return; }

    fill('uni-col-select', COLS.numeric);
    fill('uni-cat-select', COLS.categorical);
    fill('conv-col', [...COLS.numeric, ...COLS.categorical, ...COLS.datetime]);
    fill('biv-x-select', COLS.numeric, 0);
    fill('biv-y-select', COLS.numeric, COLS.numeric.length > 1 ? 1 : 0);
    fill('cn-cat-select', COLS.categorical, 0);
    fill('cn-num-select', COLS.numeric, 0);
    fill('cc-a-select', COLS.categorical, 0);
    fill('cc-b-select', COLS.categorical, COLS.categorical.length > 1 ? 1 : 0);
    fill('ts-date-select', COLS.datetime.length ? COLS.datetime : COLS.categorical);
    fill('ts-value-select', COLS.numeric);

    renderDashboardPreview();

    const triggers = {
        'overview-viz-page': renderOverviewViz,
        'univariate-page': () => { renderUnivariate(); renderCatCharts(); },
        'bivariate-page': () => { renderBivariate(); renderCatNum(); renderCatCat(); },
        'multivariate-page': renderMultivariate,
        'timeseries-page': renderTimeSeries
    };
    document.querySelectorAll('[data-page]').forEach(el => {
        const pg = el.getAttribute('data-page');
        if (triggers[pg]) el.addEventListener('click', () => setTimeout(triggers[pg], 120));
    });
    window.renderForPage = (pageId) => { if (triggers[pageId]) triggers[pageId](); };

    const active = document.querySelector('.page-content.active-page');
    if (active && triggers[active.id]) setTimeout(triggers[active.id], 200);
}

/* ---------------- DASHBOARD PREVIEW ---------------- */
async function renderDashboardPreview() {
    const el = document.getElementById('dash-preview-chart');
    if (!el) return;
    try {
        if (COLS.numeric && COLS.numeric.length) {
            const col = COLS.numeric[0];
            const d = await getJSON(`/api/chart/univariate?col=${encodeURIComponent(col)}`);
            const v = d.values || [];
            if (v.length) {
                Plotly.newPlot(el, [{ x: v, type: 'histogram', marker: { color: '#3b82f6', opacity: .85 } }],
                    baseLayout({ margin: { t: 16, b: 40, l: 48, r: 16 }, xaxis: { title: col } }), CONFIG);
                return;
            }
        }
        if (COLS.categorical && COLS.categorical.length) {
            const col = COLS.categorical[0];
            const d = await getJSON(`/api/chart/categorical?col=${encodeURIComponent(col)}`);
            if (d.labels && d.labels.length) {
                Plotly.newPlot(el, [{ x: d.labels, y: d.values, type: 'bar', marker: { color: '#06b6d4' } }],
                    baseLayout({ margin: { t: 16, b: 70, l: 48, r: 16 }, xaxis: { tickangle: -30 } }), CONFIG);
                return;
            }
        }
        empty('dash-preview-chart', 'No chartable columns yet.');
    } catch (e) { empty('dash-preview-chart', 'Preview unavailable.'); }
}

/* ================= UNIVARIATE ================= */
async function renderUnivariate() {
    const col = document.getElementById('uni-col-select')?.value;
    if (!col) return;
    const d = await getJSON(`/api/chart/univariate?col=${encodeURIComponent(col)}`);
    const v = d.values || [];
    if (!v.length) { ['hist-chart','box-chart','density-chart','violin-chart','qq-chart'].forEach(id => empty(id)); return; }

    Plotly.newPlot('hist-chart', [{ x: v, type: 'histogram', marker: { color: '#3b82f6', opacity: .85 } }], baseLayout({ xaxis: { title: col } }), CONFIG);
    Plotly.newPlot('box-chart', [{ y: v, type: 'box', boxpoints: 'outliers', marker: { color: '#8b5cf6' }, line: { color: '#a78bfa' } }], baseLayout(), CONFIG);
    Plotly.newPlot('density-chart', [{ x: v, type: 'violin', orientation: 'h', side: 'positive', points: false, line: { color: '#22c55e' }, fillcolor: 'rgba(34,197,94,.3)' }], baseLayout(), CONFIG);
    Plotly.newPlot('violin-chart', [{ y: v, type: 'violin', box: { visible: true }, meanline: { visible: true }, line: { color: '#3b82f6' }, fillcolor: 'rgba(59,130,246,.3)' }], baseLayout(), CONFIG);

    // QQ plot
    const q = await getJSON(`/api/chart/qq?col=${encodeURIComponent(col)}`);
    if (q.theoretical && q.theoretical.length) {
        Plotly.newPlot('qq-chart', [
            { x: q.theoretical, y: q.sample, mode: 'markers', marker: { color: '#3b82f6', size: 6, opacity: .6 }, name: 'Data' },
            { x: q.line_x, y: q.line_y, mode: 'lines', line: { color: '#ef4444', width: 2 }, name: 'Normal' }
        ], baseLayout({ xaxis: { title: 'Theoretical Quantiles' }, yaxis: { title: 'Sample Quantiles' }, showlegend: true }), CONFIG);
    } else empty('qq-chart');

    if (typeof applyUnivariateFilter === 'function') applyUnivariateFilter();
}

async function renderCatCharts() {
    const col = document.getElementById('uni-cat-select')?.value;
    // Pareto uses the categorical column too
    if (col) {
        const p = await getJSON(`/api/chart/pareto?col=${encodeURIComponent(col)}`);
        if (p.labels && p.labels.length) {
            Plotly.newPlot('pareto-chart', [
                { x: p.labels, y: p.counts, type: 'bar', marker: { color: '#3b82f6' }, name: 'Count' },
                { x: p.labels, y: p.cumulative, type: 'scatter', mode: 'lines+markers', yaxis: 'y2', line: { color: '#f59e0b', width: 2 }, name: 'Cumulative %' }
            ], baseLayout({
                margin: { t: 20, b: 90, l: 55, r: 55 }, xaxis: { tickangle: -35 }, showlegend: true,
                yaxis2: { overlaying: 'y', side: 'right', range: [0, 105], ticksuffix: '%', gridcolor: 'rgba(0,0,0,0)' }
            }), CONFIG);
        } else empty('pareto-chart');
    }

    if (!col) { ['catbar-chart','pie-chart','donut-chart'].forEach(empty); return; }
    const d = await getJSON(`/api/chart/categorical?col=${encodeURIComponent(col)}`);
    if (!d.labels || !d.labels.length) { ['catbar-chart','pie-chart','donut-chart'].forEach(empty); return; }

    Plotly.newPlot('catbar-chart', [{ x: d.labels, y: d.values, type: 'bar', marker: { color: d.labels.map((_, i) => PALETTE[i % PALETTE.length]) } }],
        baseLayout({ margin: { t: 20, b: 90, l: 55, r: 20 }, xaxis: { tickangle: -35 } }), CONFIG);
    Plotly.newPlot('pie-chart', [pieTrace(d.labels, d.values, 0)], pieLayout(), CONFIG);
    Plotly.newPlot('donut-chart', [pieTrace(d.labels, d.values, 0.55)], pieLayout(), CONFIG);

    if (typeof applyUnivariateFilter === 'function') applyUnivariateFilter();
}

/* ================= BIVARIATE: num vs num ================= */
async function renderBivariate() {
    const x = document.getElementById('biv-x-select')?.value;
    const y = document.getElementById('biv-y-select')?.value;
    if (!x || !y) return;
    const d = await getJSON(`/api/chart/bivariate?x=${encodeURIComponent(x)}&y=${encodeURIComponent(y)}`);
    const xs = d.x || [], ys = d.y || [];
    if (!xs.length) { ['scatter-chart','regression-chart','joint-chart'].forEach(empty); return; }

    Plotly.newPlot('scatter-chart', [{ x: xs, y: ys, mode: 'markers', marker: { color: '#3b82f6', opacity: .6, size: 7 } }],
        baseLayout({ xaxis: { title: x }, yaxis: { title: y } }), CONFIG);

    // least-squares regression on REAL points
    const n = xs.length;
    const mx = xs.reduce((a, b) => a + b, 0) / n;
    const my = ys.reduce((a, b) => a + b, 0) / n;
    const slope = xs.reduce((s, xi, i) => s + (xi - mx) * (ys[i] - my), 0) /
                  (xs.reduce((s, xi) => s + (xi - mx) ** 2, 0) || 1);
    const intercept = my - slope * mx;
    const xr = [Math.min(...xs), Math.max(...xs)];
    Plotly.newPlot('regression-chart', [
        { x: xs, y: ys, mode: 'markers', marker: { color: '#8b5cf6', opacity: .5, size: 7 }, name: 'Data' },
        { x: xr, y: xr.map(v => slope * v + intercept), mode: 'lines', line: { color: '#ef4444', width: 2.5 }, name: 'Fit' }
    ], baseLayout({ xaxis: { title: x }, yaxis: { title: y }, showlegend: true }), CONFIG);

    // Joint plot: scatter + marginal histograms
    Plotly.newPlot('joint-chart', [
        { x: xs, y: ys, mode: 'markers', marker: { color: '#06b6d4', opacity: .55, size: 6 }, xaxis: 'x', yaxis: 'y' },
        { x: xs, type: 'histogram', marker: { color: '#3b82f6', opacity: .7 }, yaxis: 'y2' },
        { y: ys, type: 'histogram', marker: { color: '#22c55e', opacity: .7 }, xaxis: 'x2' }
    ], baseLayout({
        showlegend: false,
        xaxis: { domain: [0, 0.82], title: x }, yaxis: { domain: [0, 0.82], title: y },
        xaxis2: { domain: [0.84, 1], showticklabels: false },
        yaxis2: { domain: [0.84, 1], showticklabels: false }, bargap: .05
    }), CONFIG);

    // correlation heatmap (shared)
    const c = await getJSON('/api/chart/correlation');
    if (c.labels && c.labels.length) {
        Plotly.newPlot('biv-heatmap-chart', [{
            z: c.matrix, x: c.labels, y: c.labels, type: 'heatmap', colorscale: 'RdBu', zmid: 0
        }], baseLayout({ margin: { t: 20, b: 100, l: 100, r: 20 } }), CONFIG);
    }
}

/* ================= BIVARIATE: cat vs num ================= */
async function renderCatNum() {
    const cat = document.getElementById('cn-cat-select')?.value;
    const num = document.getElementById('cn-num-select')?.value;
    const ids = ['box-by-cat','violin-by-cat','grouped-bar','strip-chart','swarm-chart'];
    if (!cat || !num) { ids.forEach(empty); return; }
    const d = await getJSON(`/api/chart/cat_num?cat=${encodeURIComponent(cat)}&num=${encodeURIComponent(num)}`);
    if (!d.groups || !d.groups.length) { ids.forEach(empty); return; }

    const box = d.groups.map((g, i) => ({ y: g.values, type: 'box', name: g.name, marker: { color: PALETTE[i % PALETTE.length] }, boxpoints: 'outliers' }));
    Plotly.newPlot('box-by-cat', box, baseLayout({ margin: { t: 20, b: 80, l: 55, r: 20 }, yaxis: { title: num } }), CONFIG);

    const violin = d.groups.map((g, i) => ({ y: g.values, type: 'violin', name: g.name, box: { visible: true }, meanline: { visible: true }, line: { color: PALETTE[i % PALETTE.length] } }));
    Plotly.newPlot('violin-by-cat', violin, baseLayout({ margin: { t: 20, b: 80, l: 55, r: 20 }, yaxis: { title: num } }), CONFIG);

    Plotly.newPlot('grouped-bar', [{ x: d.means.map(m => m.name), y: d.means.map(m => m.mean), type: 'bar', marker: { color: d.means.map((_, i) => PALETTE[i % PALETTE.length]) } }],
        baseLayout({ margin: { t: 20, b: 80, l: 55, r: 20 }, xaxis: { tickangle: -25 }, yaxis: { title: 'Mean ' + num } }), CONFIG);

    // Strip plot — jittered points per category
    const strip = d.groups.map((g, i) => ({
        x: g.values.map(() => i + (Math.random() - 0.5) * 0.35), y: g.values, mode: 'markers',
        type: 'scatter', name: g.name, marker: { color: PALETTE[i % PALETTE.length], size: 6, opacity: .55 }
    }));
    Plotly.newPlot('strip-chart', strip, baseLayout({
        margin: { t: 20, b: 80, l: 55, r: 20 }, showlegend: false,
        xaxis: { tickmode: 'array', tickvals: d.groups.map((_, i) => i), ticktext: d.groups.map(g => g.name), tickangle: -25 },
        yaxis: { title: num }
    }), CONFIG);

    // Swarm-style — beeswarm approximation via density-based jitter
    const swarm = d.groups.map((g, i) => {
        const sorted = [...g.values].sort((a, b) => a - b);
        return {
            x: sorted.map((_, k) => i + (((k % 11) - 5) / 5) * 0.32 * Math.sqrt(1 - Math.abs((k / sorted.length) - 0.5) * 2 * 0.6)),
            y: sorted, mode: 'markers', type: 'scatter', name: g.name,
            marker: { color: PALETTE[i % PALETTE.length], size: 5, opacity: .7 }
        };
    });
    Plotly.newPlot('swarm-chart', swarm, baseLayout({
        margin: { t: 20, b: 80, l: 55, r: 20 }, showlegend: false,
        xaxis: { tickmode: 'array', tickvals: d.groups.map((_, i) => i), ticktext: d.groups.map(g => g.name), tickangle: -25 },
        yaxis: { title: num }
    }), CONFIG);
}

/* ================= BIVARIATE: cat vs cat ================= */
async function renderCatCat() {
    const a = document.getElementById('cc-a-select')?.value;
    const b = document.getElementById('cc-b-select')?.value;
    const ids = ['grouped-count','stacked-bar','crosstab-heatmap','mosaic-chart'];
    if (!a || !b) { ids.forEach(empty); return; }
    const d = await getJSON(`/api/chart/crosstab?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`);
    if (!d.rows || !d.rows.length || !d.cols.length) { ids.forEach(empty); return; }

    // Grouped + stacked bars: one trace per column-category
    const groupTraces = d.cols.map((c, j) => ({
        x: d.rows, y: d.matrix.map(row => row[j]), type: 'bar', name: c, marker: { color: PALETTE[j % PALETTE.length] }
    }));
    Plotly.newPlot('grouped-count', groupTraces, baseLayout({ barmode: 'group', showlegend: true, margin: { t: 20, b: 80, l: 55, r: 20 }, xaxis: { tickangle: -25 } }), CONFIG);
    Plotly.newPlot('stacked-bar', groupTraces.map(t => ({ ...t })), baseLayout({ barmode: 'stack', showlegend: true, margin: { t: 20, b: 80, l: 55, r: 20 }, xaxis: { tickangle: -25 } }), CONFIG);

    Plotly.newPlot('crosstab-heatmap', [{
        z: d.matrix, x: d.cols, y: d.rows, type: 'heatmap', colorscale: 'Blues',
        text: d.matrix, texttemplate: '%{text}', textfont: { size: 11 }
    }], baseLayout({ margin: { t: 20, b: 80, l: 110, r: 20 } }), CONFIG);

    // Mosaic — 100% stacked (proportion within each row)
    const mosaic = d.cols.map((c, j) => ({
        x: d.rows,
        y: d.matrix.map(row => { const tot = row.reduce((s, v) => s + v, 0) || 1; return row[j] / tot * 100; }),
        type: 'bar', name: c, marker: { color: PALETTE[j % PALETTE.length] }
    }));
    Plotly.newPlot('mosaic-chart', mosaic, baseLayout({ barmode: 'stack', showlegend: true, margin: { t: 20, b: 80, l: 55, r: 20 }, xaxis: { tickangle: -25 }, yaxis: { title: '% within category', ticksuffix: '%' } }), CONFIG);
}

/* ================= MULTIVARIATE ================= */
async function renderMultivariate() {
    // Each block is isolated so a failure in one chart can never prevent the
    // others (notably PCA & KMeans) from rendering. REVISI 4.
    try {
        const c = await getJSON('/api/chart/correlation');
        if (c.labels && c.labels.length) {
            Plotly.newPlot('heatmap-chart', [{
                z: c.matrix, x: c.labels, y: c.labels, type: 'heatmap', colorscale: 'RdBu', zmid: 0,
                text: c.matrix.map(r => r.map(v => v.toFixed(2))), texttemplate: '%{text}', textfont: { size: 9 }
            }], baseLayout({ margin: { t: 20, b: 110, l: 110, r: 20 } }), CONFIG);
        } else empty('heatmap-chart', 'Need at least 2 numeric columns.');
    } catch (e) { empty('heatmap-chart', 'Correlation heatmap unavailable.'); }

    // Bubble (4 real variables)
    try {
        if (COLS.numeric.length >= 2) {
            const bx = COLS.numeric[0], by = COLS.numeric[1];
            const bub = await getJSON(`/api/chart/bubble?x=${encodeURIComponent(bx)}&y=${encodeURIComponent(by)}`);
            if (bub.x && bub.x.length) {
                const smin = Math.min(...bub.size), smax = Math.max(...bub.size) || 1;
                const sizes = bub.size.map(s => 8 + (smax === smin ? 8 : (s - smin) / (smax - smin) * 30));
                Plotly.newPlot('bubble-chart', [{
                    x: bub.x, y: bub.y, mode: 'markers',
                    marker: { size: sizes, color: bub.color, colorscale: 'Viridis', showscale: true, opacity: .75,
                              colorbar: { title: bub.color_col, thickness: 12 } },
                    text: bub.size.map(s => `${bub.size_col}: ${s}`)
                }], baseLayout({ xaxis: { title: bx }, yaxis: { title: by }, margin: { t: 20, b: 50, l: 55, r: 20 } }), CONFIG);
            } else empty('bubble-chart');
        } else empty('bubble-chart', 'Need at least 2 numeric columns.');
    } catch (e) { empty('bubble-chart', 'Bubble chart unavailable.'); }

    try {
        const p = await getJSON('/api/chart/pairplot');
        const cols = Object.keys(p.data || {});
        if (cols.length >= 2) {
            Plotly.newPlot('pairplot-chart', [{
                type: 'splom', dimensions: cols.map(c => ({ label: c, values: p.data[c] })),
                marker: { color: '#3b82f6', size: 4, opacity: .55 }
            }], baseLayout({ margin: { t: 20, b: 30, l: 40, r: 20 } }), CONFIG);
        } else empty('pairplot-chart', 'Need at least 2 numeric columns.');
    } catch (e) { empty('pairplot-chart', 'Pair plot unavailable.'); }

    // Parallel coordinates
    try {
        const par = await getJSON('/api/chart/parallel');
        if (par.dimensions && par.dimensions.length >= 2) {
            Plotly.newPlot('parallel-chart', [{
                type: 'parcoords',
                line: { color: par.color, colorscale: 'Viridis', showscale: true, colorbar: { title: par.color_label, thickness: 12 } },
                dimensions: par.dimensions.map(dm => ({ label: dm.label, values: dm.values }))
            }], baseLayout({ margin: { t: 40, b: 30, l: 60, r: 40 } }), CONFIG);
        } else empty('parallel-chart', 'Need at least 2 numeric columns.');
    } catch (e) { empty('parallel-chart', 'Parallel coordinates unavailable.'); }

    // REVISI 18 — PCA & KMeans cluster visualizations removed.
    // The freed space now shows more relevant feature-relationship charts.
    await renderFeatureRelationships();
}

/* Top feature correlations + strongest-pair scatter — reuses the existing
   /api/chart/correlation endpoint, no clustering. (REVISI 18) */
async function renderFeatureRelationships() {
    let c;
    try { c = await getJSON('/api/chart/correlation'); }
    catch (e) {
        empty('topcorr-chart', 'Correlation data unavailable.');
        empty('relscatter-chart', 'Scatter unavailable.');
        return;
    }
    if (!c || !c.labels || c.labels.length < 2) {
        empty('topcorr-chart', 'Need at least 2 numeric columns.');
        empty('relscatter-chart', 'Need at least 2 numeric columns.');
        return;
    }

    // Collect unique pairs by absolute correlation
    const pairs = [];
    for (let i = 0; i < c.labels.length; i++) {
        for (let j = i + 1; j < c.labels.length; j++) {
            const v = (c.matrix[i] && typeof c.matrix[i][j] === 'number') ? c.matrix[i][j] : 0;
            pairs.push({ a: c.labels[i], b: c.labels[j], v: v, abs: Math.abs(v) });
        }
    }
    pairs.sort((p, q) => q.abs - p.abs);
    const top = pairs.slice(0, 10).reverse(); // reverse -> strongest on top of horizontal bar

    // 1) Top correlations — horizontal bar
    try {
        Plotly.newPlot('topcorr-chart', [{
            type: 'bar', orientation: 'h',
            x: top.map(p => p.v),
            y: top.map(p => p.a + ' × ' + p.b),
            marker: {
                color: top.map(p => p.v),
                colorscale: 'RdBu', cmin: -1, cmax: 1,
                line: { color: 'rgba(255,255,255,0.15)', width: 1 }
            },
            text: top.map(p => p.v.toFixed(2)), textposition: 'auto',
            hovertemplate: '%{y}<br>r = %{x:.3f}<extra></extra>'
        }], baseLayout({ margin: { t: 16, b: 40, l: 160, r: 24 }, xaxis: { title: 'Correlation (r)', range: [-1, 1] } }), CONFIG);
    } catch (e) { empty('topcorr-chart', 'Top correlations unavailable.'); }

    // 2) Strongest pair scatter
    try {
        const best = pairs[0];
        if (best && best.a && best.b) {
            const sc = await getJSON('/api/chart/bivariate?x=' + encodeURIComponent(best.a) + '&y=' + encodeURIComponent(best.b));
            if (sc && sc.x && sc.x.length) {
                Plotly.newPlot('relscatter-chart', [{
                    x: sc.x, y: sc.y, mode: 'markers', type: 'scatter',
                    marker: { color: '#6366f1', size: 6, opacity: .6 },
                    hovertemplate: best.a + ': %{x}<br>' + best.b + ': %{y}<extra></extra>'
                }], baseLayout({
                    xaxis: { title: best.a }, yaxis: { title: best.b },
                    annotations: [{
                        xref: 'paper', yref: 'paper', x: 0.02, y: 0.98, showarrow: false,
                        text: 'r = ' + best.v.toFixed(2), font: { size: 12, color: '#6366f1' },
                        bgcolor: 'rgba(99,102,241,0.10)', bordercolor: 'rgba(99,102,241,0.35)', borderpad: 4
                    }]
                }), CONFIG);
            } else empty('relscatter-chart', 'Scatter unavailable for the strongest pair.');
        } else empty('relscatter-chart', 'No correlated pair found.');
    } catch (e) { empty('relscatter-chart', 'Scatter unavailable.'); }
}
window.renderFeatureRelationships = renderFeatureRelationships;

/* ================= TIME SERIES ================= */
async function renderTimeSeries() {
    const date = document.getElementById('ts-date-select')?.value || '';
    const value = document.getElementById('ts-value-select')?.value || '';
    const d = await getJSON(`/api/chart/timeseries?date=${encodeURIComponent(date)}&value=${encodeURIComponent(value)}`);
    if (!d.dates || !d.dates.length) {
        empty('timeseries-chart', 'Pick a date column and a numeric value column.');
        empty('season-month-chart'); empty('season-weekday-chart');
        return;
    }
    // Trend line (least squares over index)
    const idx = d.values.map((_, i) => i);
    const n = idx.length, mx = (n - 1) / 2, my = d.values.reduce((a, b) => a + b, 0) / n;
    const slope = idx.reduce((s, xi, i) => s + (xi - mx) * (d.values[i] - my), 0) / (idx.reduce((s, xi) => s + (xi - mx) ** 2, 0) || 1);
    const intercept = my - slope * mx;
    const trend = idx.map(i => slope * i + intercept);

    Plotly.newPlot('timeseries-chart', [
        { x: d.dates, y: d.values, mode: 'lines', name: d.value_col, line: { color: '#3b82f6', width: 2 } },
        { x: d.dates, y: d.rolling, mode: 'lines', name: 'Moving Avg', line: { color: '#f59e0b', width: 2, dash: 'dot' } },
        { x: d.dates, y: trend, mode: 'lines', name: 'Trend', line: { color: '#ef4444', width: 2, dash: 'dash' } }
    ], baseLayout({ xaxis: { title: d.date_col }, yaxis: { title: d.value_col }, showlegend: true }), CONFIG);

    // Seasonal
    const s = await getJSON(`/api/chart/seasonal?date=${encodeURIComponent(date)}&value=${encodeURIComponent(value)}`);
    if (s.month_labels && s.month_labels.length) {
        Plotly.newPlot('season-month-chart', [{ x: s.month_labels, y: s.month_values, type: 'bar', marker: { color: '#8b5cf6' } }],
            baseLayout({ yaxis: { title: 'Avg ' + value } }), CONFIG);
    } else empty('season-month-chart', 'No monthly seasonality (single period).');
    if (s.weekday_labels && s.weekday_labels.length) {
        Plotly.newPlot('season-weekday-chart', [{ x: s.weekday_labels, y: s.weekday_values, type: 'bar', marker: { color: '#22c55e' } }],
            baseLayout({ yaxis: { title: 'Avg ' + value } }), CONFIG);
    } else empty('season-weekday-chart', 'No weekday seasonality available.');
}

/* ================= CLEANING ACTIONS ================= */
function logClean(msg) {
    const log = document.getElementById('clean-log');
    if (!log) return;
    if (log.dataset.empty !== '1') { log.innerHTML = ''; log.dataset.empty = '1'; }
    const li = document.createElement('li');
    const time = new Date().toLocaleTimeString();
    li.innerHTML = `<i class="fa-solid fa-circle-check"></i> <span style="color:var(--text-secondary);font-size:12px;">[${time}]</span> ${msg}`;
    log.prepend(li);
}

function updateKpis(info) {
    const map = {
        'clean-rows': info.rows, 'clean-missing': info.missing,
        'clean-dup': info.duplicates, 'clean-colcount': info.columns,
        'kpi-rows': info.rows, 'kpi-cols': info.columns,
        'kpi-missing': info.missing, 'kpi-dup': info.duplicates
    };
    Object.entries(map).forEach(([id, v]) => {
        const el = document.getElementById(id);
        if (el && v !== undefined) el.textContent = v;
    });
}

async function postClean(body) {
    const r = await fetch('/api/clean', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
    });
    return r.json();
}

async function runClean(op) {
    try {
        const d = await postClean({ operation: op });
        if (d.ok) {
            toast(d.message); logClean(d.message);
            if (typeof window.afterDataChange === 'function') window.afterDataChange(d.dataset_info || {}, d.message, d.quality);
            else { updateKpis(d.dataset_info); refreshColumns(); }
        } else toast(d.message, false);
    } catch (e) { toast('Operation failed.', false); }
}

async function runConvert() {
    const column = document.getElementById('conv-col')?.value;
    const target_type = document.getElementById('conv-type')?.value;
    if (!column) return;
    try {
        const d = await postClean({ operation: 'convert_dtype', column, target_type });
        if (d.ok) {
            toast(d.message); logClean(d.message);
            if (typeof window.afterDataChange === 'function') window.afterDataChange(d.dataset_info || {}, d.message, d.quality);
            else { updateKpis(d.dataset_info); refreshColumns(); }
        } else toast(d.message, false);
    } catch (e) { toast('Conversion failed.', false); }
}

async function refreshColumns() {
    try { COLS = await getJSON('/api/columns'); } catch (e) {}
    _overviewLoaded = false;   // force overview charts to rebuild with new data
    renderDashboardPreview();
}

/* ================= OVERVIEW VISUALIZATION (MODE 2 — automatic) ================= */
let _overviewLoaded = false;
async function renderOverviewViz(force) {
    if (_overviewLoaded && !force) return;        // render once per session
    _overviewLoaded = true;

    renderOverviewExtras();   // boxplot, QQ, scatter, pie, pareto & time series previews

    /* --- Histograms for every numeric column (small multiples) --- */
    const histWrap = document.getElementById('ov-histograms');
    if (histWrap) {
        histWrap.innerHTML = '';
        try {
            const nd = await getJSON('/api/overview/numeric');
            if (nd.series && nd.series.length) {
                nd.series.forEach((s, i) => {
                    const cell = document.createElement('div');
                    cell.className = 'ov-mini';
                    cell.innerHTML = `<div class="ovt" title="${s.column}">${s.column}</div><div class="ov-chart" id="ovh-${i}"></div>`;
                    histWrap.appendChild(cell);
                    Plotly.newPlot(`ovh-${i}`, [{ x: s.values, type: 'histogram',
                        marker: { color: PALETTE[i % PALETTE.length], opacity: .85 } }],
                        baseLayout({ height: 200, margin: { t: 10, b: 30, l: 40, r: 12 } }), CONFIG);
                });
            } else {
                histWrap.innerHTML = '<div class="empty-state" style="padding:24px;"><i class="fa-solid fa-chart-column"></i><p>No numeric columns to plot.</p></div>';
            }
        } catch (e) {
            histWrap.innerHTML = '<div class="empty-state" style="padding:24px;"><p>Histograms unavailable.</p></div>';
        }
    }

    /* --- Correlation heatmap --- */
    try {
        const c = await getJSON('/api/chart/correlation');
        if (c.labels && c.labels.length) {
            Plotly.newPlot('ov-correlation', [{
                z: c.matrix, x: c.labels, y: c.labels, type: 'heatmap', colorscale: 'RdBu', zmid: 0,
                text: c.matrix.map(r => r.map(v => v.toFixed(2))), texttemplate: '%{text}', textfont: { size: 9 }
            }], baseLayout({ margin: { t: 20, b: 110, l: 110, r: 20 } }), CONFIG);
        } else empty('ov-correlation', 'Need at least 2 numeric columns.');
    } catch (e) { empty('ov-correlation', 'Correlation unavailable.'); }

    /* --- Missing value visualization --- */
    try {
        const m = await getJSON('/api/overview/missing');
        if (m.columns && m.columns.length) {
            Plotly.newPlot('ov-missing', [{
                x: m.missing, y: m.columns, type: 'bar', orientation: 'h',
                marker: { color: '#ef4444', opacity: .85 },
                text: m.pct.map(p => p + '%'), textposition: 'auto'
            }], baseLayout({ margin: { t: 20, b: 40, l: 130, r: 20 },
                xaxis: { title: 'Missing cells' }, yaxis: { automargin: true } }), CONFIG);
        } else {
            empty('ov-missing', 'No missing values — dataset is complete. ✓');
        }
    } catch (e) { empty('ov-missing', 'Missing-value chart unavailable.'); }

    /* --- Outlier overview --- */
    try {
        const o = await getJSON('/api/overview/outliers');
        if (o.columns && o.columns.length) {
            Plotly.newPlot('ov-outliers', [{
                x: o.columns, y: o.counts, type: 'bar',
                marker: { color: o.columns.map((_, i) => PALETTE[i % PALETTE.length]) },
                text: o.counts, textposition: 'auto'
            }], baseLayout({ margin: { t: 20, b: 90, l: 50, r: 20 },
                xaxis: { tickangle: -35 }, yaxis: { title: 'Outliers (IQR)' } }), CONFIG);
        } else empty('ov-outliers', 'No numeric columns to scan.');
    } catch (e) { empty('ov-outliers', 'Outlier chart unavailable.'); }

    /* --- Distribution summary (standardized box plots) --- */
    try {
        const d = await getJSON('/api/overview/distribution');
        if (d.series && d.series.length) {
            const traces = d.series.map((s, i) => ({
                y: s.values, type: 'box', name: s.column,
                marker: { color: PALETTE[i % PALETTE.length] }, boxpoints: false
            }));
            Plotly.newPlot('ov-distribution', traces, baseLayout({
                margin: { t: 20, b: 90, l: 50, r: 20 }, showlegend: false,
                xaxis: { tickangle: -35 }, yaxis: { title: 'z-score' }
            }), CONFIG);
        } else empty('ov-distribution', 'Need numeric columns with variance.');
    } catch (e) { empty('ov-distribution', 'Distribution chart unavailable.'); }

    /* --- Pairplot --- */
    try {
        const p = await getJSON('/api/chart/pairplot');
        const cols = Object.keys(p.data || {});
        if (cols.length >= 2) {
            Plotly.newPlot('ov-pairplot', [{
                type: 'splom', dimensions: cols.map(c => ({ label: c, values: p.data[c] })),
                marker: { color: '#3b82f6', size: 4, opacity: .55 }
            }], baseLayout({ margin: { t: 20, b: 30, l: 40, r: 20 } }), CONFIG);
        } else empty('ov-pairplot', 'Need at least 2 numeric columns.');
    } catch (e) { empty('ov-pairplot', 'Pairplot unavailable.'); }

    /* --- Category distribution (small multiples) --- */
    const catWrap = document.getElementById('ov-categories');
    if (catWrap) {
        catWrap.innerHTML = '';
        try {
            const cd = await getJSON('/api/overview/categorical');
            if (cd.series && cd.series.length) {
                cd.series.forEach((s, i) => {
                    const cell = document.createElement('div');
                    cell.className = 'ov-mini';
                    cell.innerHTML = `<div class="ovt" title="${s.column}">${s.column} <small>${s.unique} unique</small></div><div class="ov-chart" id="ovc-${i}"></div>`;
                    catWrap.appendChild(cell);
                    Plotly.newPlot(`ovc-${i}`, [{
                        x: s.labels, y: s.values, type: 'bar',
                        marker: { color: s.labels.map((_, k) => PALETTE[k % PALETTE.length]) }
                    }], baseLayout({ height: 220, margin: { t: 10, b: 70, l: 40, r: 12 },
                        xaxis: { tickangle: -35 } }), CONFIG);
                });
            } else {
                catWrap.innerHTML = '<div class="empty-state" style="padding:24px;"><i class="fa-solid fa-tags"></i><p>No categorical columns to plot.</p></div>';
            }
        } catch (e) {
            catWrap.innerHTML = '<div class="empty-state" style="padding:24px;"><p>Category charts unavailable.</p></div>';
        }
    }
}

/* ================= FULL DATASET MODAL (no page redirect) ================= */
function closeDatasetModal() {
    const ov = document.getElementById('datasetModal');
    if (ov) ov.classList.remove('show');
    document.body.style.overflow = '';
}

async function openDatasetModal() {
    const ov = document.getElementById('datasetModal');
    const body = document.getElementById('datasetModalBody');
    if (!ov || !body) return;
    ov.classList.add('show');
    document.body.style.overflow = 'hidden';
    body.innerHTML = '<div class="modal-loading"><i class="fa-solid fa-spinner fa-spin"></i><span>Loading dataset…</span></div>';

    // tear down a previous instance so re-opening is clean
    if (window._fullDT) { try { window._fullDT.destroy(); } catch (e) {} window._fullDT = null; }

    let d;
    try { d = await getJSON('/api/full_dataset'); }
    catch (e) {
        body.innerHTML = '<div class="empty-state" style="padding:40px;"><i class="fa-solid fa-triangle-exclamation"></i><h3>Could not load dataset</h3><p>Please upload a dataset first.</p></div>';
        return;
    }
    if (!d.columns || !d.columns.length) {
        body.innerHTML = '<div class="empty-state" style="padding:40px;"><i class="fa-solid fa-table"></i><h3>No Dataset Loaded</h3><p>Upload a dataset to view it here.</p></div>';
        return;
    }

    // Build the table shell
    const thead = '<thead><tr>' + d.columns.map(c => `<th>${escapeHtml(c)}</th>`).join('') + '</tr></thead>';
    body.innerHTML = `<table id="full-dataset-table" class="display" style="width:100%">${thead}<tbody></tbody></table>`;

    const sub = document.getElementById('datasetModalSub');
    const count = document.getElementById('datasetModalCount');
    if (sub) sub.textContent = `${d.filename} · ${d.total} rows × ${d.columns.length} columns`;
    if (count) count.textContent = d.shown < d.total
        ? `Showing first ${d.shown} of ${d.total} rows · search, sort & export available`
        : `${d.total} rows loaded · search, sort & export available`;

    // Initialise DataTables: search + sort + pagination + export buttons
    window._fullDT = $('#full-dataset-table').DataTable({
        data: d.rows,
        scrollX: true,
        scrollY: '52vh',
        scrollCollapse: true,
        pageLength: 25,
        lengthMenu: [[10, 25, 50, 100], [10, 25, 50, 100]],
        deferRender: true,
        dom: 'Bfrtip',
        buttons: [
            { extend: 'copyHtml5', text: '<i class="fa-solid fa-copy"></i> Copy' },
            { extend: 'csvHtml5', text: '<i class="fa-solid fa-file-csv"></i> CSV',
              filename: (d.filename || 'dataset').replace(/\.[^.]+$/, '') },
            { extend: 'excelHtml5', text: '<i class="fa-solid fa-file-excel"></i> Excel',
              filename: (d.filename || 'dataset').replace(/\.[^.]+$/, '') },
            { extend: 'print', text: '<i class="fa-solid fa-print"></i> Print' }
        ]
    });
    setTimeout(() => { try { window._fullDT.columns.adjust(); } catch (e) {} }, 80);
}

function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, m => (
        { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
}

// Close modal on Esc / click outside
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeDatasetModal(); });
document.addEventListener('click', (e) => {
    const ov = document.getElementById('datasetModal');
    if (ov && e.target === ov) closeDatasetModal();
});

/* ============================================================
   REVISI — Overview representative charts (one per type) so the
   Visualization Filter has a chart for every chip, plus the
   filter logic itself.
   ============================================================ */
async function renderOverviewExtras() {
    const num = (COLS.numeric || []);
    const cat = (COLS.categorical || []);
    const dt  = (COLS.datetime || []);

    /* --- Boxplot: first numeric column --- */
    try {
        if (num.length) {
            const d = await getJSON(`/api/chart/univariate?col=${encodeURIComponent(num[0])}`);
            const v = d.values || [];
            if (v.length) {
                Plotly.newPlot('ov-boxplot', [{ y: v, type: 'box', boxpoints: 'outliers',
                    marker: { color: '#8b5cf6' }, line: { color: '#a78bfa' }, name: num[0] }],
                    baseLayout({ yaxis: { title: num[0] } }), CONFIG);
            } else empty('ov-boxplot', 'No data in the first numeric column.');
        } else empty('ov-boxplot', 'No numeric columns to plot.');
    } catch (e) { empty('ov-boxplot', 'Boxplot unavailable.'); }

    /* --- QQ plot: first numeric column --- */
    try {
        if (num.length) {
            const q = await getJSON(`/api/chart/qq?col=${encodeURIComponent(num[0])}`);
            if (q.theoretical && q.theoretical.length) {
                Plotly.newPlot('ov-qq', [
                    { x: q.theoretical, y: q.sample, mode: 'markers', marker: { color: '#3b82f6', size: 6, opacity: .6 }, name: 'Data' },
                    { x: q.line_x, y: q.line_y, mode: 'lines', line: { color: '#ef4444', width: 2 }, name: 'Normal' }
                ], baseLayout({ xaxis: { title: 'Theoretical Quantiles' }, yaxis: { title: 'Sample Quantiles' }, showlegend: true }), CONFIG);
            } else empty('ov-qq', 'Not enough data for a QQ plot.');
        } else empty('ov-qq', 'No numeric columns to plot.');
    } catch (e) { empty('ov-qq', 'QQ plot unavailable.'); }

    /* --- Scatter: first two numeric columns --- */
    try {
        if (num.length >= 2) {
            const x = num[0], y = num[1];
            const d = await getJSON(`/api/chart/bivariate?x=${encodeURIComponent(x)}&y=${encodeURIComponent(y)}`);
            const xs = d.x || [], ys = d.y || [];
            if (xs.length) {
                Plotly.newPlot('ov-scatter', [{ x: xs, y: ys, mode: 'markers', marker: { color: '#3b82f6', opacity: .6, size: 7 } }],
                    baseLayout({ xaxis: { title: x }, yaxis: { title: y } }), CONFIG);
            } else empty('ov-scatter', 'Not enough paired data for a scatter plot.');
        } else empty('ov-scatter', 'Need at least 2 numeric columns.');
    } catch (e) { empty('ov-scatter', 'Scatter plot unavailable.'); }

    /* --- Pie: first categorical column --- */
    try {
        if (cat.length) {
            const d = await getJSON(`/api/chart/categorical?col=${encodeURIComponent(cat[0])}`);
            if (d.labels && d.labels.length) {
                Plotly.newPlot('ov-pie', [pieTrace(d.labels, d.values, 0)], pieLayout(), CONFIG);
            } else empty('ov-pie', 'No categories to plot.');
        } else empty('ov-pie', 'No categorical columns to plot.');
    } catch (e) { empty('ov-pie', 'Pie chart unavailable.'); }

    /* --- Pareto: first categorical column --- */
    try {
        if (cat.length) {
            const p = await getJSON(`/api/chart/pareto?col=${encodeURIComponent(cat[0])}`);
            if (p.labels && p.labels.length) {
                Plotly.newPlot('ov-pareto', [
                    { x: p.labels, y: p.counts, type: 'bar', marker: { color: '#3b82f6' }, name: 'Count' },
                    { x: p.labels, y: p.cumulative, type: 'scatter', mode: 'lines+markers', yaxis: 'y2', line: { color: '#f59e0b', width: 2 }, name: 'Cumulative %' }
                ], baseLayout({
                    margin: { t: 28, b: 95, l: 60, r: 60 }, xaxis: { tickangle: -35 }, showlegend: true,
                    yaxis2: { overlaying: 'y', side: 'right', range: [0, 105], ticksuffix: '%', gridcolor: 'rgba(0,0,0,0)' }
                }), CONFIG);
            } else empty('ov-pareto', 'No categories to plot.');
        } else empty('ov-pareto', 'No categorical columns to plot.');
    } catch (e) { empty('ov-pareto', 'Pareto chart unavailable.'); }

    /* --- Time series: auto-detected date + first numeric --- */
    try {
        const dateCol = dt.length ? dt[0] : (cat.length ? cat[0] : '');
        const valCol = num.length ? num[0] : '';
        if (dateCol && valCol) {
            const d = await getJSON(`/api/chart/timeseries?date=${encodeURIComponent(dateCol)}&value=${encodeURIComponent(valCol)}`);
            if (d.dates && d.dates.length) {
                Plotly.newPlot('ov-timeseries-mini', [
                    { x: d.dates, y: d.values, mode: 'lines', name: d.value_col, line: { color: '#3b82f6', width: 2 } },
                    { x: d.dates, y: d.rolling, mode: 'lines', name: 'Moving Avg', line: { color: '#f59e0b', width: 2, dash: 'dot' } }
                ], baseLayout({ xaxis: { title: d.date_col }, yaxis: { title: d.value_col }, showlegend: true }), CONFIG);
            } else empty('ov-timeseries-mini', 'No date-like column detected for a time series.');
        } else empty('ov-timeseries-mini', 'Need a date column and a numeric column.');
    } catch (e) { empty('ov-timeseries-mini', 'Time series unavailable.'); }
}

/* ---- Visualization Filter ---- */
function applyVizFilter(type, btn) {
    document.querySelectorAll('#vizFilter .viz-chip').forEach(function (c) {
        c.classList.toggle('active', c === btn);
    });
    const items = document.querySelectorAll('#vizGrid .viz-item');
    let shown = 0;
    items.forEach(function (it) {
        if (it.id === 'viz-no-match') return;
        const t = it.getAttribute('data-viz');
        const show = (type === 'all') || (t === type);
        it.style.display = show ? '' : 'none';
        if (show) shown++;
    });
    const noMatch = document.getElementById('viz-no-match');
    if (noMatch) noMatch.style.display = shown ? 'none' : '';

    // resize the charts that just became visible so Plotly fills the card
    setTimeout(function () {
        items.forEach(function (it) {
            if (it.style.display !== 'none') {
                it.querySelectorAll('.js-plotly-plot').forEach(function (gd) {
                    try { Plotly.Plots.resize(gd); } catch (e) {}
                });
            }
        });
    }, 90);
}
window.applyVizFilter = applyVizFilter;

/* ---- Per-Variable (Univariate) Visualization Filter ----
   Variable is chosen by the column selectors; this picks the chart type.
   Selecting a type shows ONLY that chart (and its relevant variable picker);
   "All Visualization" shows every chart again. */
function applyUnivariateFilter() {
    const sel = document.getElementById('uni-viz-type');
    const type = sel ? sel.value : 'all';
    const NUMERIC = ['histogram', 'boxplot', 'density', 'violin', 'qq'];
    const CATEG = ['pareto', 'count', 'pie', 'donut'];
    const showNumericVar = (type === 'all') || NUMERIC.indexOf(type) !== -1;
    const showCatVar = (type === 'all') || CATEG.indexOf(type) !== -1;

    // Show/hide the relevant column pickers
    document.querySelectorAll('#univariate-page [data-uvar]').forEach(function (el) {
        const g = el.getAttribute('data-uvar');
        const show = (g === 'numeric' && showNumericVar) || (g === 'categorical' && showCatVar);
        el.style.display = show ? '' : 'none';
    });
    // Show/hide each chart card
    document.querySelectorAll('#univariate-page [data-uviz]').forEach(function (el) {
        const t = el.getAttribute('data-uviz');
        el.style.display = (type === 'all' || t === type) ? '' : 'none';
    });
    // Resize charts that just became visible so Plotly fills the card
    setTimeout(function () {
        document.querySelectorAll('#univariate-page .js-plotly-plot').forEach(function (gd) {
            if (gd.offsetParent !== null) { try { Plotly.Plots.resize(gd); } catch (e) {} }
        });
    }, 90);
}
window.applyUnivariateFilter = applyUnivariateFilter;
