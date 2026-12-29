// ui/app.js is generated. Edit ui/app.ts and run npm run build.
function $(selector) {
    const el = document.querySelector(selector);
    if (!el)
        throw new Error(`Missing dashboard element: ${selector}`);
    return el;
}
async function readResponse(res) {
    const data = await res.json();
    if ('error' in data)
        throw new Error(data.error || res.statusText);
    if (!res.ok)
        throw new Error(res.statusText);
    return data;
}
const cssVar = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const C = Object.fromEntries(Object.entries({ accent: '--accent', blue: '--fg-line', orange: '--price-line', up: '--up',
    down: '--down', warn: '--warn', soft: '--text-soft', text: '--text', grid: '--grid', border: '--border', panel: '--panel',
    bg: '--bg' }).map(([k, v]) => [k, cssVar(v)]));
const alpha = (hex, a) => hex + Math.round(a * 255).toString(16).padStart(2, '0');
const MINUS = '−';
const sign = (v, d) => (Math.abs(v) < 0.5 * 10 ** -d ? '' : v < 0 ? MINUS : '+') + Math.abs(v).toFixed(d);
const fmtR = (v, d = 1) => (v == null ? '—' : sign(v, d) + 'R');
const fmt = (v, d = 2) => (v == null ? '—' : Number(v).toFixed(d).replace('-', MINUS));
const pct = (v) => (v == null ? '—' : (v * 100).toFixed(1) + '%');
const esc = (s) => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c] ?? c));
const cls = (v) => (v == null ? '' : v > 0 ? 'bt-positive' : v < 0 ? 'bt-negative' : '');
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const niceDate = (s) => { const [y, m, d] = s.slice(0, 10).split('-').map(Number); return `${d} ${MONTHS[m - 1]} ${y}`; };
const toMs = (s) => Date.parse(s.replace(' ', 'T') + 'Z'); // naive New York times kept as-is (UTC used as a label only)
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
Chart.defaults.color = C.soft;
Chart.defaults.borderColor = C.grid;
Chart.defaults.font.family = 'Inter, -apple-system, "Segoe UI", sans-serif';
Chart.defaults.font.size = 11;
Chart.defaults.animation = reduceMotion ? false : { duration: 350 };
Chart.defaults.maintainAspectRatio = false;
Chart.defaults.plugins.legend.display = false;
Object.assign(Chart.defaults.plugins.tooltip, { backgroundColor: C.panel, borderColor: C.border, borderWidth: 1,
    titleColor: C.text, bodyColor: C.text, padding: 10, cornerRadius: 6, displayColors: true, boxPadding: 4 });
const PERIOD_NAMES = { sel: '2020–2023 selection', val: '2024–2025 validation', dev: '2020–2025 combined', oos: '2026 out of sample', post: 'After the video (from 26 Nov 2026)' };
let R, variant = null;
const charts = {};
/* ---------- small chart plugins ---------- */
const bandsPlugin = {
    id: 'bands',
    beforeDatasetsDraw(chart, _a, opts) {
        const { ctx, chartArea: a, scales: { x } } = chart;
        for (const b of opts.items || []) {
            const x0 = Math.max(a.left, x.getPixelForValue(b.from)), x1 = Math.min(a.right, x.getPixelForValue(b.to));
            if (x1 <= x0)
                continue;
            ctx.save();
            ctx.fillStyle = b.color;
            ctx.fillRect(x0, a.top, x1 - x0, a.bottom - a.top);
            if (b.label) {
                ctx.fillStyle = b.labelColor || C.soft;
                ctx.font = '600 10px Inter, sans-serif';
                ctx.fillText(b.label, x0 + 6, a.top + (b.labelY || 14));
            }
            ctx.restore();
        }
    },
};
const vlinesPlugin = {
    id: 'vlines',
    afterDatasetsDraw(chart, _a, opts) {
        const { ctx, chartArea: a, scales: { x } } = chart;
        for (const l of opts.items || []) {
            const px = x.getPixelForValue(l.x);
            if (px < a.left - 1 || px > a.right + 1)
                continue;
            ctx.save();
            ctx.strokeStyle = l.color;
            ctx.lineWidth = l.width || 2;
            ctx.setLineDash(l.dash || []);
            ctx.beginPath();
            ctx.moveTo(px, a.top);
            ctx.lineTo(px, a.bottom);
            ctx.stroke();
            if (l.label) {
                ctx.setLineDash([]);
                ctx.fillStyle = l.color;
                ctx.font = '600 11px Inter, sans-serif';
                const w = ctx.measureText(l.label).width;
                const lx = px + 6 + w > a.right ? px - 6 - w : px + 6;
                ctx.fillText(l.label, lx, a.top + (l.y || 14));
            }
            ctx.restore();
        }
    },
};
function makeChart(id, config) {
    charts[id]?.destroy();
    charts[id] = new Chart($('#' + id), config);
}
const legendHtml = (items) => items.map(([color, label, kind]) => `<span><i class="${kind || ''}" style="${kind === 'dash' ? 'color' : 'background'}:${color}"></i>${esc(label)}</span>`).join('');
/* ---------- header, notice, data ---------- */
const exList = (ex) => Object.entries(ex).filter(([, v]) => v).map(([y, v]) => `${y}: ${v}`).join(', ');
function renderHeader() {
    const checks = R.checks;
    const n = (s) => checks.filter(c => c.status === s).length;
    const extra = [n('partial') && `${n('partial')} partial`, n('failed') && `${n('failed')} failed`].filter(Boolean).join(' · ');
    $('#verdict-pill').innerHTML = `<b>${n('confirmed')}</b><span>of ${checks.length} claims confirmed${extra ? ' · ' + extra : ''}</span>`;
    const runs = Object.values(R.robustness).reduce((s, f) => s + f.length, 0) + R.neighborhood.grid.length + R.random.n + 2 + (R.search?.n || 0);
    $('#engine-status').textContent = `${runs.toLocaleString()} backtests · ${R.meta.runtime_s}s · generated ${R.meta.generated}`;
    const ex = R.meta.excluded_days;
    const lastBar = R.meta.last_bar.slice(0, 10);
    const totalEx = Object.values(ex).reduce((a, b) => a + b, 0);
    const src = R.meta.sources || {}, filled = (src.dukascopy_sessions || []).length;
    const hdEnd = src.histdata_last_bar ? niceDate(src.histdata_last_bar) : niceDate(lastBar);
    const hdDay = (src.histdata_last_bar || lastBar).slice(0, 10);
    const after = (src.dukascopy_sessions || []).filter(d => d >= hdDay).length;
    const shortN = (src.dukascopy_short_sessions || []).filter(d => d >= '2020').length, pendN = Math.max(totalEx - shortN, 0);
    const tailPending = (src.pending_dukascopy || []).some(d => d > hdDay);
    const exText = totalEx ? `<strong>${totalEx} sessions</strong> are still not traded (${exList(ex)}): `
        + (src.dukascopy_short_sessions && pendN ? `${shortN} have no full cash session in either feed, and ${pendN} wait on Dukascopy’s throttled feed.` : 'neither feed has a full cash session on those days.')
        : 'Every full NYSE session is traded.';
    $('#notice').innerHTML = `Independent data: <strong>HistData NAS100 CFD one-minute bid bars</strong> (the viewer used FTMO quotes, the YouTuber used Nasdaq futures). `
        + (filled ? `<strong>${filled} sessions</strong> HistData lacks (gaps, mostly Feb to Jul 2023${after ? `, and ${after} from ${hdEnd} on` : ''}) come from Dukascopy, whose bars are the same quotes. ` : '')
        + `Ask = bid + a spread profile measured from HistData’s own ticks. Data ends <strong>${niceDate(lastBar)}</strong>${tailPending ? ' (the days since wait on Dukascopy’s throttled feed)' : ''}. ${exText} Research only, not financial advice.`;
    $('#data-span').textContent = `${R.meta.first_bar.slice(0, 4)}–${lastBar.slice(0, 4)}`;
    $('#eyebrow-span').textContent = `Jan 2020 to ${niceDate(lastBar).replace(/^\d+ /, '')}`;
    $('#dataset').innerHTML = `<strong>NSXUSD · M1 bid <span>HistData.com${filled ? ' + Dukascopy' : ''}</span></strong>
    <small>${niceDate(R.meta.first_bar)} → ${niceDate(lastBar)}, New York time</small>
    ${filled ? `<small>${filled} sessions from Dukascopy USATECHIDXUSD (HistData gaps${after ? ` and after ${hdEnd}` : ''})</small>` : ''}
    <small>${totalEx ? `${totalEx} sessions skipped (${exList(ex)})` : 'No sessions skipped'}</small>
    <small>Spread: measured by year and 5-min slot · slippage 0.25 pt per fill · no commission</small>`;
}
/* ---------- variant form ---------- */
const FORM_NUMBERS = ['ema', 'breakout', 'er_period', 'er_min', 'atr_period', 'stop_atr', 'trail_atr', 'breakeven_r',
    'noise_lookback', 'noise_width', 'spread', 'slippage'];
const FORM_TIMES = ['window_start', 'window_end'];
const FORM_BOOLS = ['use_noise', 'use_er', 'use_ema'];
function initForm() {
    const f = $('#variant-form'), status = $('#run-status'), btn = $('#run-btn');
    function input(key) {
        const el = f.elements.namedItem(key);
        if (!(el instanceof HTMLInputElement))
            throw new Error(`Missing input: ${key}`);
        return el;
    }
    function fillForm(p) {
        for (const k of [...FORM_NUMBERS, ...FORM_TIMES])
            input(k).value = String(p[k]);
        for (const k of FORM_BOOLS)
            input(k).checked = p[k];
    }
    fillForm(R.meta.params);
    f.addEventListener('submit', async (e) => {
        e.preventDefault();
        const body = {};
        for (const k of FORM_NUMBERS)
            body[k] = Number(input(k).value);
        for (const k of FORM_TIMES)
            body[k] = input(k).value;
        for (const k of FORM_BOOLS)
            body[k] = input(k).checked;
        btn.disabled = true;
        status.className = 'bt-status';
        status.textContent = 'Running 2020 – 2026 …';
        const t0 = performance.now();
        try {
            const res = await fetch('/api/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
            variant = await readResponse(res);
            const p = variant.periods;
            status.innerHTML = `Variant: <b class="${cls(p.dev.net_r)}">${fmtR(p.dev.net_r)}</b> 2020–2025 (PF ${fmt(p.dev.pf)}), <b class="${cls(p.oos.net_r)}">${fmtR(p.oos.net_r)}</b> in 2026 · ${((performance.now() - t0) / 1000).toFixed(1)}s`;
            renderVerdictCharts();
            renderPeriods();
        }
        catch (err) {
            status.className = 'bt-status err';
            const message = err instanceof Error ? err.message : String(err);
            status.textContent = message.includes('fetch') ? 'Variant runs need the Python app: start it with  python app.py' : message;
        }
        finally {
            btn.disabled = false;
        }
    });
    $('#reset-btn').addEventListener('click', () => {
        fillForm(R.meta.params);
        variant = null;
        status.className = 'bt-status';
        status.textContent = 'Back to the video’s rules.';
        renderVerdictCharts();
        renderPeriods();
    });
}
/* ---------- verdict ---------- */
function metricTile(label, value, valueCls, note) {
    return `<div class="bt-metric"><span>${esc(label)}</span><strong class="${valueCls || ''}">${value}</strong><small>${note}</small></div>`;
}
function renderMetrics() {
    const P = R.base.periods, V = R.claims.periods;
    $('#metrics').innerHTML = [
        metricTile('Net result 2020–2025', fmtR(P.dev.net_r), cls(P.dev.net_r), `Video ${fmtR(V.dev.net_r)}`),
        metricTile('Profit factor 2020–2025', fmt(P.dev.pf), '', `Video ${fmt(V.dev.pf)}`),
        metricTile('Max drawdown 2020–2025', fmt(P.dev.max_dd, 1) + 'R', '', `Video ${fmt(V.dev.max_dd, 1)}R · marked at minute closes`),
        metricTile('Trades 2020–2025', P.dev.trades.toLocaleString(), '', `Video ${V.dev.trades} · ${Object.values(R.meta.excluded_days).reduce((a, b) => a + b, 0)} gap days skipped`),
        metricTile('Win rate', pct(P.dev.win_rate), '', `Video 39.0% · avg win ${fmt(P.dev.avg_win)}R / loss ${fmt(P.dev.avg_loss)}R`),
        metricTile('2026 out of sample', fmtR(P.oos.net_r), cls(P.oos.net_r), `Video ${fmtR(V.oos.net_r)} · PF ${fmt(P.oos.pf)} vs ${fmt(V.oos.pf)}`),
    ].join('');
}
function renderBottomLine() {
    const P = R.base.periods, V = R.claims.periods, x = R.base.extra, rnd = R.random, nb = R.neighborhood.summary;
    const slip1 = R.robustness.slippage.find(r => r.label.startsWith('1 pt'))?.ours;
    const plain = R.notrail.periods;
    const allPos = ['sel', 'val', 'oos'].every(k => P[k].net_r > 0);
    const beatsRandom = rnd.n_ge <= 0.05 * rnd.n;
    const S = R.search, overfit = S && (S.pbo_sel.pbo >= 0.5 || Math.min(...S.dsr.map(x => x.p)) < 0.5);
    const head = allPos && beatsRandom
        ? `The edge reproduces on independent data, ${P.dev.net_r < V.dev.net_r ? 'but it is thinner than claimed and ' : 'and it '}rides on a handful of big trend days${overfit ? ', and the parameter search behind it fails the overfitting checks' : ''}.`
        : 'The claims do not fully hold up on independent data.';
    const wfSum = S ? S.walk_forward.reduce((a, w) => a + w.net_r, 0) : 0, wfClaim = S ? Object.values(R.claims.search.walk_forward).reduce((a, b) => a + b, 0) : 0;
    const perTrade = P.dev.net_r / P.dev.trades, perTradeV = V.dev.net_r / V.dev.trades;
    const items = [
        `<strong>Profitable in every period we can test:</strong> ${fmtR(P.sel.net_r)} in 2020–2023, ${fmtR(P.val.net_r)} in 2024–2025 and ${fmtR(P.oos.net_r)} in 2026${R.meta.last_bar < '2026-11-25' ? ' so far' : ' to 25 Nov'} (profit factors ${fmt(P.sel.pf)}, ${fmt(P.val.pf)}, ${fmt(P.oos.pf)}). Per trade that is ${fmtR(perTrade, 3)} against the video’s ${fmtR(perTradeV, 3)}.`,
        `<strong>The robustness claims hold:</strong> ${nb.profitable_sel} of 243 neighbouring settings were profitable in 2020–2023 and ${nb.profitable_val} of 243 in 2024–2025; ${rnd.n_ge} of ${rnd.n} random-direction runs matched the strategy (the PDF found ${R.claims.random.n_ge} of ${R.claims.random.n}).`,
        `<strong>But it is fragile:</strong> without its best ${x.top5_count} trades (5%), 2020–2025 goes from ${fmtR(P.dev.net_r)} to ${fmtR(x.without_top5)}. Expect dry spells: ${x.loss_streak} losses in a row (${niceDate(x.loss_streak_from)} to ${niceDate(x.loss_streak_to)}) and ${x.dd_days} days without a new equity high.`,
        `<strong>The ATR trail is not the best exit in-sample:</strong> a plain 2-ATR stop held to 15:55 made ${fmtR(plain.dev.net_r)} against ${fmtR(P.dev.net_r)} for 2020–2025, which the PDF itself admits, though the trail did better in 2026 (${fmtR(P.oos.net_r)} vs ${fmtR(plain.oos.net_r)}).`,
        `<strong>Costs still matter:</strong> at 1 pt of slippage per fill, 2020–2025 falls to ${fmtR(slip1?.net_r)} (PF ${fmt(slip1?.pf)}).`,
        ...(S ? [`<strong>The 3,750-setting search ${overfit ? 'does not hold up' : 'holds up'}:</strong> re-run on this feed, the overfitting probability (CSCV) is ${pct(S.pbo_sel.pbo)} (PDF ${pct(R.claims.search.pbo)}) and the deflated Sharpe ${pct(Math.min(...S.dsr.map(x => x.p)))} to ${pct(Math.max(...S.dsr.map(x => x.p)))} (PDF ${pct(R.claims.search.dsr_lo)} to ${pct(R.claims.search.dsr_hi)}). The PDF’s selection rule ${S.selection.picked_is_frozen ? 'picks the video’s setting again' : `picks ${esc(setting(S.selection.picked))}, not the video’s setting`}, and its anchored walk-forward makes ${fmtR(wfSum)} over 2022–2025 against the PDF’s ${fmtR(wfClaim)}.`] : []),
    ];
    $('#bottom-line').innerHTML = `<div class="bt-kicker">Bottom line</div><h2>${esc(head)}</h2><ul>${items.map(i => `<li>${i}</li>`).join('')}</ul>`;
}
function renderChecks() {
    $('#checks tbody').innerHTML = R.checks.map(c => `<tr><td class="wrap">${esc(c.claim)}</td><td class="wrap bt-soft">${esc(c.claimed)}</td>
    <td class="wrap">${esc(c.ours)}</td><td><span class="pill ${c.status}">${c.status}</span></td></tr>`).join('');
}
function renderPeriods() {
    const P = R.base.periods, V = R.claims.periods, vp = variant?.periods;
    const head = `<thead><tr><th>Period</th><th class="r">Trades</th><th class="r">Net R</th><th class="r">PF</th><th class="r">Max DD</th>${vp ? '<th class="r" style="color:var(--fg-line)">Variant</th>' : ''}</tr></thead>`;
    const keys = ['sel', 'val', 'dev', 'oos'];
    if (P.post?.trades)
        keys.push('post');
    const rows = keys.map(k => {
        const v = V[k];
        return `<tr${k === 'dev' ? ' class="base"' : ''}><td>${PERIOD_NAMES[k]}</td>
    <td class="r">${P[k].trades} <span class="bt-soft">/ ${v?.trades ?? '—'}</span></td>
    <td class="r"><span class="${cls(P[k].net_r)}">${fmtR(P[k].net_r)}</span> <span class="bt-soft">/ ${fmtR(v?.net_r)}</span></td>
    <td class="r">${fmt(P[k].pf)} <span class="bt-soft">/ ${fmt(v?.pf)}</span></td>
    <td class="r">${fmt(P[k].max_dd, 1)} <span class="bt-soft">/ ${fmt(v?.max_dd, 1)}</span></td>
    ${vp ? `<td class="r"><span class="${cls(vp[k].net_r)}">${fmtR(vp[k].net_r)}</span> <span class="bt-soft">PF ${fmt(vp[k].pf)}</span></td>` : ''}</tr>`;
    }).join('');
    $('#periods').innerHTML = head + `<tbody>${rows}</tbody>`;
}
function eqPoints(eq) { return [{ x: toMs('2020-01-01 00:00'), y: 0 }, ...eq.map(([t, v]) => ({ x: toMs(t), y: v }))]; }
function renderVerdictCharts() {
    const V = R.claims.periods;
    const claimPts = [
        { x: toMs('2023-12-31 16:00'), y: V.sel.net_r, label: 'Video total by end-2023' },
        { x: toMs('2025-12-31 16:00'), y: V.dev.net_r, label: 'Video total by end-2025' },
        { x: toMs('2026-11-25 16:00'), y: V.dev.net_r + V.oos.net_r, label: 'Video total by 25 Nov 2026' },
    ];
    const ds = [
        { label: 'Strategy (ATR trail)', data: eqPoints(R.base.equity), borderColor: C.accent, borderWidth: 2, pointRadius: 0, tension: 0 },
        { label: 'Plain stop + 15:55 exit', data: eqPoints(R.notrail.equity), borderColor: C.orange, borderWidth: 1.4, pointRadius: 0, tension: 0 },
    ];
    if (variant)
        ds.push({ label: 'Your variant', data: eqPoints(variant.equity), borderColor: C.blue, borderWidth: 1.8, pointRadius: 0, tension: 0 });
    ds.push({ label: 'Video’s reported total', data: claimPts, type: 'scatter', borderColor: C.text, backgroundColor: C.bg, pointRadius: 5, pointBorderWidth: 2, pointStyle: 'rectRot' });
    $('#eq-legend').innerHTML = legendHtml([[C.accent, 'Strategy (ATR trail)'], [C.orange, 'Plain stop + 15:55 exit'],
        ...(variant ? [[C.blue, 'Your variant']] : []), [C.text, 'Video’s reported running total (diamonds)', 'box']]);
    $('#eq-sub').textContent = `${R.base.trades.length} trades · Jan 2020 to ${niceDate(R.meta.last_bar)}`;
    const src = R.meta.sources || {};
    $('#eq-help').textContent = 'Each point is a closed trade. Shaded bands: 2020–2023 selection years, 2024–2025 validation years and 2026 out of sample (the viewer never optimised on it)'
        + (R.base.periods.post?.trades ? ', then the sessions after the video’s last day, 25 Nov 2026.' : '.')
        + ((R.meta.excluded_days['2023'] || 0) > 20 ? ' Feb–Jul 2023 is mostly flat because our data source is missing hours on those days, so they are not traded.'
            : src.dukascopy_sessions?.length ? ` The ${src.dukascopy_sessions.length} sessions HistData lacks come from Dukascopy, the same quotes.` : '');
    const years = [2020, 2021, 2022, 2023, 2024, 2025, 2026];
    const end = toMs(R.meta.last_bar.replace('T', ' ').slice(0, 16));
    makeChart('eq-chart', {
        type: 'line', data: { datasets: ds }, plugins: [bandsPlugin],
        options: {
            parsing: false, normalized: true, interaction: { mode: 'nearest', intersect: false, axis: 'x' },
            scales: {
                x: { type: 'linear', min: toMs('2020-01-01 00:00'), max: toMs('2026-12-31 00:00'), grid: { color: C.grid },
                    afterBuildTicks: ax => { ax.ticks = years.map(y => ({ value: Date.UTC(y, 0, 1) })); },
                    ticks: { callback: v => new Date(v).getUTCFullYear() } },
                y: { grid: { color: C.grid }, ticks: { callback: v => sign(Number(v), 0) + 'R' } },
            },
            plugins: {
                bands: { items: [
                        { from: toMs('2020-01-01 00:00'), to: toMs('2024-01-01 00:00'), color: alpha('#ffffff', 0.015), label: 'SELECTION 2020–23' },
                        { from: toMs('2024-01-01 00:00'), to: toMs('2026-01-01 00:00'), color: alpha('#ffffff', 0.035), label: 'VALIDATION 2024–25' },
                        { from: toMs('2026-01-01 00:00'), to: end, color: alpha(C.accent, 0.07), label: 'OUT OF SAMPLE', labelColor: C.accent },
                        ...((R.meta.excluded_days['2023'] || 0) > 20 ? [{ from: toMs('2023-02-21 00:00'), to: toMs('2023-07-29 00:00'), color: alpha(C.warn, 0.08), label: 'data gap', labelColor: C.warn, labelY: 30 }] : []),
                        ...(R.base.periods.post?.trades ? [{ from: toMs('2026-11-26 00:00'), to: end, color: alpha(C.accent, 0.14), label: 'AFTER VIDEO', labelColor: C.accent, labelY: 30 }] : []),
                    ] },
                tooltip: { callbacks: {
                        title: ([{ parsed: { x } }]) => x == null ? '' : niceDate(new Date(x).toISOString()),
                        label: it => `${it.dataset.type === 'scatter' ? claimPts[it.dataIndex].label : it.dataset.label}: ${fmtR(it.parsed.y)}`,
                    } },
            },
        },
    });
    const yrs = years.map(String);
    const yds = [
        { label: 'Strategy (ATR trail)', data: yrs.map(y => R.base.yearly[y] ?? 0), backgroundColor: C.accent, borderRadius: 3 },
        { label: 'Plain stop + 15:55 exit', data: yrs.map(y => R.notrail.yearly[y] ?? 0), backgroundColor: C.orange, borderRadius: 3 },
    ];
    if (variant)
        yds.push({ label: 'Your variant', data: yrs.map(y => variant?.yearly[y] ?? 0), backgroundColor: C.blue, borderRadius: 3 });
    $('#yr-legend').innerHTML = legendHtml([[C.accent, 'Strategy (ATR trail)', 'box'], [C.orange, 'Plain 15:55 exit', 'box'], ...(variant ? [[C.blue, 'Your variant', 'box']] : [])]);
    makeChart('yr-chart', {
        type: 'bar', data: { labels: yrs.map(y => (y === '2026' ? '2026*' : y)), datasets: yds },
        options: { scales: { x: { grid: { display: false } }, y: { grid: { color: C.grid }, ticks: { callback: v => sign(Number(v), 0) + 'R' } } },
            plugins: { tooltip: { callbacks: { label: it => `${it.dataset.label}: ${fmtR(it.parsed.y)}`, footer: it => (it[0].label === '2026*' ? `to ${niceDate(R.meta.last_bar)}` : '') } } } },
    });
}
/* ---------- robustness ---------- */
const FAMILY_META = {
    slippage: ['Slippage per fill', 'The video’s base case charges 0.25 index points of adverse slippage on every entry and every exit.'],
    spread: ['Spread model (our extra test)', 'Base = HistData’s own bid/ask ticks by year and 5-minute slot. The fixed rows use one spread all day instead.'],
    window: ['Entry window shifts', 'Moving the start or end of the 09:40 to 15:00 entry window.'],
    atr: ['ATR period', 'Changes the ATR used by both the initial stop and the trail.'],
    er: ['Efficiency-ratio period', 'The ER threshold stays at 0.40.'],
    breakeven: ['Breakeven stop', 'Move the stop to the entry price once the trade is this many R in profit (checked on M5 closes).'],
    ablation: ['Remove one piece at a time', 'Each row is a complete system, so holding times and later signals change too.'],
    history: ['Missing history (our gap workaround)', 'The noise band averages 14 earlier sessions at the same clock time. Read literally, one missing 5-minute slot in any of them (a feed hole, or the March 2020 circuit-breaker halts) blocks that clock time for 14 sessions. The base run averages the last 14 sessions that have the slot; the strict row is the literal rule.'],
    noise: ['Noise band lookback and width', 'The video reports nine combinations ranging +134R to +181R without naming them; ours are lookback 10/14/20 sessions × band width ×0.8/1.0/1.2.'],
};
function hbar(v, claim, lo, hi) {
    const pos = (x) => ((x - lo) / (hi - lo)) * 100;
    const z = pos(0), p = pos(v);
    const left = Math.min(z, p), width = Math.abs(p - z);
    return `<div class="hbar"><div class="zero" style="left:${z}%"></div><div class="fill" style="left:${left}%;width:${width}%;background:${v >= 0 ? C.accent : C.down}"></div>${claim != null ? `<div class="claim" style="left:calc(${pos(claim)}% - 1px)" title="Video: ${fmtR(claim)}"></div>` : ''}</div>`;
}
function renderFamilies() {
    $('#families').innerHTML = Object.entries(R.robustness).map(([fam, rows]) => {
        const [title, desc] = FAMILY_META[fam] || [fam, ''];
        const vals = rows.flatMap(r => [r.ours.net_r, r.claimed?.net_r]).filter(v => v != null);
        const lo = Math.min(0, ...vals), hi = Math.max(0, ...vals) * 1.05;
        const anyClaim = rows.some(r => r.claimed);
        const body = rows.map(r => {
            const o = r.ours, c = r.claimed || {};
            return `<tr${r.label.includes('(base)') ? ' class="base"' : ''}><td>${esc(r.label)}</td>
        <td class="bar-cell">${hbar(o.net_r, c.net_r, lo, hi)}</td>
        <td class="r ${cls(o.net_r)}">${fmtR(o.net_r)}</td><td class="r">${o.trades}</td><td class="r">${fmt(o.pf)}</td>
        <td class="r">${fmt(o.max_dd, 1)}R</td><td class="r ${cls(r.oos.net_r)}">${fmtR(r.oos.net_r)}</td>
        ${anyClaim ? `<td class="r bt-soft">${c.net_r != null ? fmtR(c.net_r) : '—'}</td><td class="r bt-soft">${c.pf != null ? fmt(c.pf) : '—'}</td>` : ''}</tr>`;
        }).join('');
        return `<section class="bt-panel" style="margin-top:16px"><div class="bt-panel-title"><h2>${esc(title)}</h2><span>2020–2025 unless noted</span></div>
      <p class="bt-help" style="margin:0 0 10px">${esc(desc)}${anyClaim ? ' The grey tick on each bar is the video’s number.' : ''}</p>
      <div class="bt-table-wrap"><table><thead><tr><th>Setting</th><th>Net R</th><th class="r">Ours</th><th class="r">Trades</th><th class="r">PF</th><th class="r">Max DD</th><th class="r">2026</th>
      ${anyClaim ? '<th class="r">Video R</th><th class="r">Video PF</th>' : ''}</tr></thead><tbody>${body}</tbody></table></div></section>`;
    }).join('');
}
let nbKey = 'sel';
function renderNeighborhood() {
    const { axes, grid, summary: s } = R.neighborhood;
    const key = (e, b, er, st, tr) => `${e}|${b}|${er.toFixed(2)}|${st.toFixed(2)}|${tr.toFixed(2)}`;
    const map = new Map(grid.map(g => [key(g.ema, g.breakout, g.er_min, g.stop_atr, g.trail_atr), g]));
    const vals = grid.map(g => g[nbKey]);
    const max = Math.max(...vals.map(Math.abs), 1);
    const P = R.meta.params;
    let h = '<table class="heat"><thead><tr><th></th>' + axes.er_min.map(er => `<th class="group" colspan="9">ER above ${er.toFixed(2)}</th>`).join('') + '</tr>';
    h += '<tr><th></th>' + axes.er_min.map(() => axes.stop_atr.map(st => `<th colspan="3">stop ${st}×</th>`).join('')).join('') + '</tr>';
    h += '<tr><th class="rowlab">trail ×</th>' + axes.er_min.map(() => axes.stop_atr.map(() => axes.trail_atr.map(t => `<th>${t}</th>`).join('')).join('')).join('') + '</tr></thead><tbody>';
    for (const e of axes.ema)
        for (const b of axes.breakout) {
            h += `<tr><td class="rowlab">EMA ${e} · ${b}-bar</td>`;
            for (const er of axes.er_min)
                for (const st of axes.stop_atr)
                    for (const tr of axes.trail_atr) {
                        const g = map.get(key(e, b, er, st, tr));
                        if (!g)
                            throw new Error(`Missing neighborhood result: ${key(e, b, er, st, tr)}`);
                        const v = g[nbKey];
                        const a = 0.15 + 0.85 * Math.min(1, Math.abs(v) / max);
                        const bg = alpha(v >= 0 ? C.accent : C.down, a);
                        const isBase = e === P.ema && b === P.breakout && er === P.er_min && st === P.stop_atr && tr === P.trail_atr;
                        h += `<td class="cell${isBase ? ' base' : ''}" style="background:${bg};color:${a > 0.55 ? '#06110f' : C.text}" title="EMA ${e}, ${b}-bar breakout, ER ${er}, stop ${st}× ATR, trail ${tr}× ATR: ${fmtR(v)}">${Math.round(v)}</td>`;
                    }
            h += '</tr>';
        }
    $('#nb-grid').innerHTML = h + '</tbody></table>';
    const C2 = R.claims.neighborhood;
    $('#nb-sub').textContent = `${grid.length} full backtests`;
    $('#nb-chips').innerHTML = [
        `Profitable 2020–23 <b>${s.profitable_sel} / 243</b> <span>(video ${C2.profitable_sel})</span>`,
        `Profitable 2024–25 <b>${s.profitable_val} / 243</b> <span>(video ${C2.profitable_val})</span>`,
        `Profitable 2026 <b>${s.profitable_oos} / 243</b>`,
        `Profitable in 2025 alone <b>${s.profitable_2025} / 243</b> <span>(video: about two-thirds)</span>`,
        `Weakest 2020–23 <b>${fmtR(s.weakest_sel)}</b> <span>(video ${fmtR(C2.weakest_sel)})</span>`,
        `Weakest 2024–25 <b>${fmtR(s.weakest_val)}</b> <span>(video ${fmtR(C2.weakest_val)})</span>`,
    ].map(x => `<div class="chip">${x}</div>`).join('');
}
/* ---------- luck tests ---------- */
function renderLuck() {
    const rd = R.random, cr = R.claims.random;
    const w = 10, lo = Math.floor(Math.min(...rd.runs) / w) * w, hi = Math.ceil(Math.max(rd.strategy, ...rd.runs) / w) * w + w;
    const bins = [];
    for (let x = lo; x < hi; x += w)
        bins.push({ x: x + w / 2, y: rd.runs.filter(v => v >= x && v < x + w).length });
    makeChart('rnd-chart', {
        type: 'bar', data: { datasets: [{ label: 'Random runs', data: bins, backgroundColor: '#4a4a4a', borderRadius: 2, barPercentage: 1, categoryPercentage: 0.92 }] },
        plugins: [vlinesPlugin],
        options: { parsing: false,
            scales: { x: { type: 'linear', min: lo, max: hi, offset: false, grid: { color: C.grid }, ticks: { stepSize: 20, callback: v => sign(Number(v), 0) + 'R' } },
                y: { grid: { color: C.grid }, title: { display: true, text: 'runs', color: C.soft } } },
            plugins: { vlines: { items: [
                        { x: rd.strategy, color: C.accent, width: 3, label: `Strategy ${fmtR(rd.strategy)}` },
                        { x: cr.median, color: C.soft, width: 1.5, dash: [5, 4], label: `Video random median ${fmtR(cr.median)}`, y: 34 },
                    ] },
                tooltip: { callbacks: { title: ([{ parsed: { x } }]) => x == null ? '' : `${fmtR(x - w / 2, 0)} to ${fmtR(x + w / 2, 0)}`, label: it => `${it.parsed.y} runs` } } } },
    });
    $('#rnd-chips').innerHTML = [
        `Runs at or above the strategy <b>${rd.n_ge} of ${rd.n}</b> <span>(video ${cr.n_ge} of ${cr.n})</span>`,
        `Random median <b>${fmtR(rd.median)}</b> <span>(video ${fmtR(cr.median)})</span>`,
        `5th to 95th percentile <b>${fmtR(rd.p5)} to ${fmtR(rd.p95)}</b> <span>(video ${fmtR(cr.p5)} to ${fmtR(cr.p95)})</span>`,
        `Best random run <b>${fmtR(rd.runs[rd.runs.length - 1])}</b>`,
    ].map(x => `<div class="chip">${x}</div>`).join('');
    const b = R.bootstrap, cb = R.claims.bootstrap;
    const dlo = Math.min(-0.05, b.lo - 0.02), dhi = Math.max(0.3, b.hi + 0.02);
    const pos = (x) => ((x - dlo) / (dhi - dlo)) * 100;
    const ticks = [-0.05, 0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3].filter(t => t >= dlo && t <= dhi);
    $('#bs-sub').textContent = `${b.weeks} weeks · ${b.samples.toLocaleString()} resamples`;
    $('#bs-interval').innerHTML = `<div class="zero" style="left:${pos(0)}%"></div>
    <div class="band" style="top:18px;left:${pos(b.lo)}%;width:${pos(b.hi) - pos(b.lo)}%;background:${C.accent}"><span>Ours ${fmtR(b.lo, 3)} to ${fmtR(b.hi, 3)} per trade</span></div>
    <div class="band" style="top:50px;left:${pos(cb.lo)}%;width:${pos(cb.hi) - pos(cb.lo)}%;background:#5a5a5a"><span>Video ${fmtR(cb.lo, 3)} to ${fmtR(cb.hi, 3)}</span></div>
    <div class="axis"></div>${ticks.map(t => `<div class="tick" style="left:${pos(t)}%">${fmtR(t, 2)}</div>`).join('')}`;
    const x = R.base.extra, Y = R.claims.youtuber_futures, ex = R.base.exits;
    $('#fragile').innerHTML = [
        metricTile(`Without the best ${x.top5_count} trades (5%)`, fmtR(x.without_top5), cls(x.without_top5), `With them ${fmtR(R.base.periods.dev.net_r)} · YouTuber’s futures re-test: ${fmtR(Y.without_top5, 0)}`),
        metricTile('Longest losing streak', `${x.loss_streak} trades`, '', `${niceDate(x.loss_streak_from)} to ${niceDate(x.loss_streak_to)} · YouTuber: ${Y.loss_streak}`),
        metricTile('Longest wait for a new high', `${x.dd_days} days`, '', `${niceDate(x.dd_from)} to ${niceDate(x.dd_to)} · YouTuber: ${Y.dd_days}`),
        metricTile('How trades end', `${ex.trail ?? 0} / ${ex.stop ?? 0} / ${ex.time ?? 0}`, '', 'trailing stop / initial stop / 15:55 exit, all years'),
    ].join('');
    const edges = R.base.r_hist.map((_, i) => -1.5 + i * 0.25);
    const allR = R.base.trades.map(t => t.r);
    const maxR = Math.max(...allR);
    makeChart('rhist-chart', {
        type: 'bar', data: { labels: edges.map(e => e.toFixed(2)), datasets: [{ data: R.base.r_hist, backgroundColor: edges.map(e => (e < 0 ? alpha(C.down, 0.85) : alpha(C.up, 0.85))), borderRadius: 2, barPercentage: 1, categoryPercentage: 0.9 }] },
        options: { scales: { x: { grid: { display: false }, ticks: { autoSkip: false, maxRotation: 0, callback: (v, i) => (edges[i] % 1 === 0 ? sign(edges[i], 0) + 'R' : '') } }, y: { grid: { color: C.grid } } },
            plugins: { tooltip: { callbacks: { title: it => `${fmtR(edges[it[0].dataIndex], 2)} to ${fmtR(edges[it[0].dataIndex] + 0.25, 2)}${edges[it[0].dataIndex] >= 7.75 ? ' and above' : ''}`, label: it => `${it.parsed.y} trades` } } } },
    });
    const P = R.base.periods.dev;
    $('#rhist-help').textContent = `Win rate ${pct(P.win_rate)}, average win ${fmt(P.avg_win)}R, average loss ${fmt(P.avg_loss)}R (2020–2025). Most trades lose up to 1R; the profit comes from the right tail (largest single trade ${fmtR(maxR, 2)}). The last bar collects everything from +7.75R up.`;
}
/* ---------- the 3,750-setting search ---------- */
const setting = (c) => `EMA ${c.ema} · ${c.breakout}-bar · ER ${c.er_min.toFixed(2)} · stop ${c.stop_atr}× · trail ${c.trail_atr}× ATR${c.use_noise ? '' : ' · no band'}`;
function renderSearch() {
    const S = R.search, CS = R.claims.search;
    if (!S) {
        $('#srch-help').textContent = 'Not in these results: run python verify.py.';
        return;
    }
    const sel = S.selection, g = S.grid;
    $('#srch-sub').textContent = `${S.n.toLocaleString()} full backtests`;
    $('#srch-help').innerHTML = `The PDF names what it searched (EMA, breakout, ER threshold, initial stop, trail, noise band on or off) and the count, not the values. Our grid: EMA ${g.ema.join('/')} × breakout ${g.breakout.join('/')} × ER ${g.er_min.join('/')} × stop ${g.stop_atr.join('/')} × trail ${g.trail_atr.join('/')} × band on/off = ${S.n.toLocaleString()}; the video’s 243-setting neighbourhood sits exactly inside it. The selection rule is the PDF’s: on 2020–2023, pick the setting whose neighbours have the best lower-quartile daily Sharpe.`;
    $('#srch-chips').innerHTML = [
        `Rule picks on 2020–23 <b>${sel.picked_is_frozen ? 'the video’s setting' : esc(setting(sel.picked))}</b>${sel.picked_is_frozen ? '' : ` <span>(video’s setting ranks ${sel.frozen_rank})</span>`}`,
        ...(sel.picked_is_frozen ? [] : [`Pick earns <b>${fmtR(sel.picked_val_r)}</b> 2024–25 and <b>${fmtR(sel.picked_oos_r)}</b> 2026`]),
        `Overfitting probability, CSCV <b>${pct(S.pbo_sel.pbo)}</b> <span>(video ${pct(CS.pbo)} · 2020–25: ${pct(S.pbo_dev.pbo)})</span>`,
        `Losing settings 2024–25 <b>${S.losing_val} of ${S.n.toLocaleString()}</b> <span>(video ${CS.losing_val})</span>`,
        `Sharpe, video’s setting 2020–23 <b>${fmt(S.frozen_sharpe_annual)}</b> <span>(best of grid ${fmt(S.best_sharpe_annual)}, annualised)</span>`,
    ].map(x => `<div class="chip">${x}</div>`).join('');
    $('#wf').innerHTML = `<thead><tr><th>Year</th><th>Setting picked</th><th class="r">Ours</th><th class="r">Video</th><th class="r">Video’s setting</th></tr></thead><tbody>`
        + S.walk_forward.map(w => `<tr><td>${w.year}</td><td class="wrap bt-soft">${w.is_frozen ? 'the video’s setting' : esc(setting(w.picked))}</td>
      <td class="r ${cls(w.net_r)}">${fmtR(w.net_r)}</td><td class="r bt-soft">${fmtR(CS.walk_forward[w.year])}</td><td class="r ${cls(w.frozen_r)}">${fmtR(w.frozen_r)}</td></tr>`).join('')
        + `<tr class="base"><td>Sum</td><td></td><td class="r ${cls(S.walk_forward.reduce((a, w) => a + w.net_r, 0))}">${fmtR(S.walk_forward.reduce((a, w) => a + w.net_r, 0))}</td>
      <td class="r bt-soft">${fmtR(Object.values(CS.walk_forward).reduce((a, b) => a + b, 0))}</td><td class="r">${fmtR(S.walk_forward.reduce((a, w) => a + w.frozen_r, 0))}</td></tr></tbody>`;
    $('#dsr').innerHTML = `<thead><tr><th>Effective trials N</th><th class="r">Deflated Sharpe</th></tr></thead><tbody>`
        + S.dsr.map(x => `<tr><td>${x.trials.toLocaleString()}</td><td class="r ${x.p >= 0.95 ? 'bt-positive' : x.p < 0.5 ? 'bt-negative' : ''}">${pct(x.p)}</td></tr>`).join('')
        + `<tr><td class="bt-soft">Video, unknown N</td><td class="r bt-soft">${pct(CS.dsr_lo)} to ${pct(CS.dsr_hi)}</td></tr></tbody>`;
}
/* ---------- trades ---------- */
const PAGE = 20;
let tradePage = 0, tradeRows = [], selectedDay = null;
function initTrades() {
    const years = [...new Set(R.base.trades.map(t => t.entry_t.slice(0, 4)))];
    $('#f-year').innerHTML = '<option value="">All years</option>' + years.map(y => `<option>${y}</option>`).join('');
    ['#f-year', '#f-side', '#f-res'].forEach(s => $(s).addEventListener('change', () => { tradePage = 0; renderTrades(); }));
    $('#pg-prev').addEventListener('click', () => { tradePage--; renderTrades(); });
    $('#pg-next').addEventListener('click', () => { tradePage++; renderTrades(); });
    $('#trades tbody').addEventListener('click', e => {
        const day = e.target instanceof Element && e.target.closest('tr[data-day]')?.dataset.day;
        if (day)
            loadDay(day);
    });
    $('#trades tbody').addEventListener('keydown', e => {
        const day = e.target instanceof Element && e.target.closest('tr[data-day]')?.dataset.day;
        if (day && (e.key === 'Enter' || e.key === ' ')) {
            e.preventDefault();
            loadDay(day);
        }
    });
    renderTrades();
}
const REASONS = { trail: 'Trailing stop', stop: 'Initial stop', time: '15:55 exit', breakeven: 'Breakeven stop' };
function renderTrades() {
    const y = $('#f-year').value, sd = $('#f-side').value, res = $('#f-res').value;
    tradeRows = R.base.trades.filter(t => (!y || t.entry_t.startsWith(y)) && (!sd || t.side === sd)
        && (!res || (res === 'w' ? t.r > 0 : t.r <= 0))).slice().reverse();
    const pages = Math.max(1, Math.ceil(tradeRows.length / PAGE));
    tradePage = Math.min(Math.max(0, tradePage), pages - 1);
    const rows = tradeRows.slice(tradePage * PAGE, tradePage * PAGE + PAGE);
    $('#trade-count').textContent = `${tradeRows.length} trades · net ${fmtR(tradeRows.reduce((s, t) => s + t.r, 0))}`;
    $('#trades tbody').innerHTML = rows.map(t => `<tr class="clickable${t.entry_t.slice(0, 10) === selectedDay ? ' selected' : ''}" data-day="${t.entry_t.slice(0, 10)}" tabindex="0">
    <td>${esc(t.entry_t)}</td><td>${esc(t.exit_t.slice(11))}</td><td style="color:${t.side === 'Long' ? C.up : C.down}">${t.side}</td>
    <td class="r">${t.entry.toFixed(2)}</td><td class="r">${t.exit.toFixed(2)}</td><td class="r">${t.stop_pts.toFixed(1)} pts</td>
    <td class="r ${cls(t.r)}">${fmtR(t.r, 2)}</td><td class="bt-soft">${REASONS[t.reason] || t.reason}</td></tr>`).join('')
        || '<tr><td colspan="8" class="empty">No trades match these filters.</td></tr>';
    $('#pg-info').textContent = `Page ${tradePage + 1} of ${pages}`;
    $('#pg-prev').disabled = tradePage === 0;
    $('#pg-next').disabled = tradePage >= pages - 1;
}
const slotOf = (hhmm) => { const [h, m] = hhmm.split(':').map(Number); return Math.floor((h * 60 + m - 570) / 5); };
async function loadDay(day) {
    selectedDay = day;
    renderTrades();
    $('#day-title').textContent = 'Session chart · ' + niceDate(day);
    $('#day-sub').textContent = 'loading…';
    let d;
    try {
        const res = await fetch('/api/day?date=' + encodeURIComponent(day));
        d = await readResponse(res);
    }
    catch (err) {
        const message = err instanceof Error ? err.message : String(err);
        $('#day-sub').textContent = message.includes('fetch') ? 'session charts need the Python app (python app.py)' : message;
        return;
    }
    const n = d.labels.length, nulls = () => Array(n).fill(null);
    const up = d.close.map((c, i) => c != null && d.open[i] != null && c >= d.open[i]);
    const entry = nulls(), exit = nulls(), stop = nulls();
    for (const t of d.trades) {
        const a = slotOf(t.entry_t), b = Math.min(n - 1, slotOf(t.exit_t));
        entry[a] = t.entry;
        exit[b] = t.exit;
        for (let i = a; i <= b; i++)
            stop[i] = t.stop;
    }
    $('#day-sub').textContent = d.trades.map(t => `${t.side} ${t.entry_t} → ${t.exit_t} · ${fmtR(t.r, 2)} · ${REASONS[t.reason]}`).join('   |   ') || 'no trade';
    const O = d.open, H = d.high, L = d.low, Cl = d.close;
    makeChart('day-chart', {
        type: 'bar',
        data: { labels: d.labels, datasets: [
                { type: 'line', label: 'Upper band', data: d.upper, borderColor: alpha(C.accent, 0.7), borderWidth: 1.2, borderDash: [4, 3], pointRadius: 0, fill: '+1', backgroundColor: alpha(C.accent, 0.07), order: 5 },
                { type: 'line', label: 'Lower band', data: d.lower, borderColor: alpha(C.accent, 0.7), borderWidth: 1.2, borderDash: [4, 3], pointRadius: 0, order: 5 },
                { type: 'line', label: 'EMA 16', data: d.ema, borderColor: C.orange, borderWidth: 1.5, pointRadius: 0, order: 4 },
                { label: 'wick', data: H.map((h, i) => (h == null || L[i] == null ? null : [L[i], h])), backgroundColor: up.map(u => (u ? C.up : C.down)), barPercentage: 0.12, categoryPercentage: 1, grouped: false, order: 3 },
                { label: 'Candle', data: O.map((o, i) => (o == null || Cl[i] == null ? null : [Math.min(o, Cl[i]), Math.max(o, Cl[i]) + (o === Cl[i] ? 0.01 : 0)])), backgroundColor: up.map(u => (u ? C.up : C.down)), barPercentage: 0.72, categoryPercentage: 1, grouped: false, order: 2 },
                { type: 'line', label: 'Initial stop', data: stop, borderColor: C.down, borderWidth: 1.5, borderDash: [6, 4], pointRadius: 0, spanGaps: false, order: 1 },
                { type: 'line', label: 'Entry', data: entry, showLine: false, pointRadius: 7, pointHoverRadius: 8, pointBackgroundColor: C.blue, pointBorderColor: C.bg, pointBorderWidth: 2, order: 0 },
                { type: 'line', label: 'Exit', data: exit, showLine: false, pointRadius: 7, pointHoverRadius: 8, pointBackgroundColor: C.text, pointBorderColor: C.bg, pointBorderWidth: 2, order: 0 },
            ] },
        options: {
            interaction: { mode: 'index', intersect: false },
            scales: { x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 14 } },
                y: { beginAtZero: false, grid: { color: C.grid }, grace: '3%', ticks: { callback: v => Number(v).toLocaleString() } } },
            plugins: { tooltip: {
                    filter: it => it.dataset.label !== 'wick' && it.raw != null,
                    callbacks: {
                        title: it => `Candle closing ${it[0].label} New York`,
                        label: it => {
                            const i = it.dataIndex;
                            if (it.dataset.label === 'Candle')
                                return `O ${O[i]}  H ${H[i]}  L ${L[i]}  C ${Cl[i]}`;
                            return `${it.dataset.label}: ${Number(it.raw).toFixed(2)}`;
                        },
                    }
                } },
        },
    });
}
/* ---------- rules & data ---------- */
function gapNote(m) {
    const s = m.sources || {}, n = (s.dukascopy_sessions || []).length, gaps = (s.histdata_gap_sessions || []).length;
    if (!n)
        return '<strong>Gap days:</strong> fetch_data.py replaces each session HistData cannot trade with its UTC day from Dukascopy USATECHIDXUSD bid minute bars, the same quotes bar for bar. These results do not include that fill.';
    const gapSet = new Set(s.histdata_gap_sessions), fixed = (s.dukascopy_sessions || []).filter(d => gapSet.has(d)).length;
    const tail = (s.pending_dukascopy || []).filter(d => d > (s.histdata_last_bar || '').slice(0, 10));
    return `<strong>Gap days, filled:</strong> HistData is missing hours on ${gaps} full sessions (most of Feb to Jul 2023) and stops at ${niceDate(s.histdata_last_bar || m.last_bar)}. fetch_data.py replaced ${fixed} of those gap sessions${n - fixed ? ` and the ${n - fixed} sessions from its last day on` : ''} with their UTC days from Dukascopy USATECHIDXUSD bid minute bars. HistData’s NAS100 bars are Dukascopy’s quotes: on every day compared, each bar matches.`
        + (s.tick_sessions?.length ? ` ${s.tick_sessions.length} of the ${n} were built from Dukascopy’s ticks as published on Hugging Face (CarlosSilva1/ustech-ticks, CC-BY-4.0). Their minute bars match HistData on all 280,723 cash-hour minutes of its whole sessions from January 2023 to May 2026, and Dukascopy’s candles on 99.99% of bars.` : '')
        + (s.dukascopy_short_sessions?.length ? ` ${s.dukascopy_short_sessions.length} gap sessions are short in Dukascopy too and stay untraded (four are the March 2020 circuit-breaker halts).` : '')
        + (s.pending_dukascopy?.length ? ` ${s.pending_dukascopy.length} UTC days are not fetched yet${tail.length ? `, including every day from ${niceDate(tail[0])} on` : ''}: Dukascopy throttles its free feed to about a day a minute, so they are listed under pending_dukascopy in data/sources.json, and running fetch_data.py again fetches them.` : '');
}
function renderRules() {
    const m = R.meta, ex = m.excluded_days, src = m.sources || {};
    const shortN = (src.dukascopy_short_sessions || []).filter(d => d >= '2020').length;
    const pendN = Math.max(Object.values(ex).reduce((a, b) => a + b, 0) - shortN, 0);
    $('#rules-data-sub').textContent = `${niceDate(m.first_bar)} → ${niceDate(m.last_bar)}`;
    const months = Object.keys(m.spread_samples).sort();
    $('#data-notes').innerHTML = [
        `<strong>Source:</strong> HistData.com NSXUSD (NAS100 CFD) one-minute <b>bid</b> bars, converted here to New York time. HistData stamps UTC−5, but UTC−4 while Europe is on summer time; bar for bar, its prices and clock then match Dukascopy’s UTC feed exactly. The self-check requires the 09:30 volatility spike on the 09:30 bar in every month.`,
        gapNote(m),
        `<strong>Different feed from the video:</strong> the viewer simulated FTMO bid/ask minute quotes, and the YouTuber re-tested on Nasdaq futures. HistData is a third, independent source, which is the test the viewer asked for.`,
        `<strong>Ask side:</strong> HistData minute bars are bid-only, so ask = bid + the median spread for that year and 5-minute slot, measured from HistData’s own tick files (${months.map(k => MONTHS[Number(k.slice(4)) - 1] + ' ' + k.slice(0, 4)).join(', ')}).`,
        `<strong>Sessions not traded:</strong> any full NYSE session missing more than 5 of its 390 cash minutes (${exList(ex) || 'none'}).`
            + (shortN ? ` ${shortN} are short in both feeds${pendN ? `; ${pendN} wait on Dukascopy’s feed` : ''}.` : ''),
        `<strong>End date:</strong> data ends ${niceDate(m.last_bar)}. ` + (m.last_bar < '2026-11-25'
            ? 'The video’s out-of-sample period runs to 25 Nov 2026, so 2026 here stops short of it; the days since wait on Dukascopy’s throttled feed.'
            : R.base.periods.post?.trades
                ? '2026 out of sample is measured to 25 Nov, like the video; the sessions after it are reported separately as data nobody had seen when the PDF was written.'
                : '2026 out of sample is measured to 25 Nov, like the video, and is complete. No full session follows it in this data yet (26 Nov is Thanksgiving, 27 Nov a half day).'),
        `<strong>Fill model:</strong> one-minute bars, as in the video. Stops fill at the stop price, or at the bar’s open if price gaps through it, minus 0.25 pt. Time exits use the 15:55 bar’s open. Drawdown is marked at minute closes.`,
        R.search
            ? `<strong>Search, reconstructed:</strong> the PDF names the 3,750-setting search’s axes and size, not its values, so its grid is rebuilt here (Luck tests tab). The video’s 243-setting neighbourhood sits exactly inside it; the walk-forward, CSCV and deflated Sharpe depend on the reconstruction.`
            : `<strong>Not re-run:</strong> the original 3,750-configuration search and its CSCV / deflated-Sharpe diagnostics. We test the frozen rules, their neighbourhood and the luck controls.`,
    ].map(x => `<li>${x}</li>`).join('');
    const colors = [C.soft, '#7a7a7a', C.orange, C.warn, C.blue, C.accent, C.up];
    const labels = Array.from({ length: 78 }, (_, i) => { const t = 570 + 5 * i; return `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`; });
    $('#sp-legend').innerHTML = legendHtml(months.map((k, i) => [colors[i % colors.length], `${MONTHS[Number(k.slice(4)) - 1]} ${k.slice(0, 4)}`]));
    makeChart('sp-chart', {
        type: 'line', data: { labels, datasets: months.map((k, i) => ({ label: `${MONTHS[Number(k.slice(4)) - 1]} ${k.slice(0, 4)}`, data: m.spread_samples[k].profile_5min, borderColor: colors[i % colors.length], borderWidth: 1.6, pointRadius: 0, stepped: true })) },
        options: { interaction: { mode: 'index', intersect: false },
            scales: { x: { grid: { display: false }, ticks: { maxTicksLimit: 14, maxRotation: 0 } }, y: { min: 0, grid: { color: C.grid }, ticks: { callback: v => v + ' pts' } } },
            plugins: { tooltip: { callbacks: { title: it => `${it[0].label} New York`, label: it => `${it.dataset.label}: ${fmt(it.parsed.y)} pts` } } } },
    });
}
/* ---------- tabs ---------- */
function initTabs() {
    const tabs = [...document.querySelectorAll('[role=tab]')];
    const show = (name) => {
        tabs.forEach(t => { const on = t.dataset.tab === name; t.classList.toggle('active', on); t.setAttribute('aria-selected', String(on)); });
        document.querySelectorAll('[role=tabpanel]').forEach(p => { p.hidden = p.id !== 'tab-' + name; });
        requestAnimationFrame(() => Object.values(charts).forEach(c => c.resize()));
        if (name === 'trades' && !selectedDay && R.base.trades.length)
            loadDay(R.base.trades[R.base.trades.length - 1].entry_t.slice(0, 10));
        history.replaceState(null, '', '#' + name);
    };
    // deep link to one session: #trades=2026-10-16
    const [hashTab, hashDay] = location.hash.slice(1).split('=');
    if (hashTab === 'trades' && /^\d{4}-\d{2}-\d{2}$/.test(hashDay || ''))
        selectedDay = hashDay;
    tabs.forEach(t => t.addEventListener('click', () => { if (t.dataset.tab)
        show(t.dataset.tab); }));
    $('#nb-seg').addEventListener('click', e => {
        if (!(e.target instanceof Element))
            return;
        const b = e.target.closest('button[data-k]');
        const k = b?.dataset.k;
        if (k !== 'sel' && k !== 'val' && k !== 'oos' && k !== 'y2025')
            return;
        nbKey = k;
        document.querySelectorAll('#nb-seg button').forEach(x => x.classList.toggle('active', x === b));
        renderNeighborhood();
    });
    if (tabs.some(t => t.dataset.tab === hashTab))
        show(hashTab);
    if (hashTab === 'trades' && selectedDay)
        loadDay(selectedDay);
}
(async function init() {
    try {
        R = await readResponse(await fetch('/results.json'));
    }
    catch (err) {
        $('#verdict-pill').textContent = 'No results';
        $('#notice').innerHTML = '<strong>Could not load results.json.</strong> Start the dashboard with <code>python app.py</code> in the NasdaqBacktests folder.';
        return;
    }
    renderHeader();
    initForm();
    renderMetrics();
    renderBottomLine();
    renderChecks();
    renderPeriods();
    renderVerdictCharts();
    renderNeighborhood();
    renderFamilies();
    renderLuck();
    renderSearch();
    initTrades();
    renderRules();
    initTabs();
})();
export {};
