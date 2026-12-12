// Result charts, drawn into <div class="chart" data-chart="NAME"> from data/*.json, which
// the analysis notebooks write (experiments/analysis: 01-model, 02-ns3, 03-load-aware).
(function () {
  // Colors checked with the dataviz palette validator on the slide surface (#131d33).
  const MODE = { none: '#b8893a', shortest: '#4f8cff', 'load-aware': '#2fb5a3' };
  const MODE_LABEL = { none: 'No bypass', shortest: 'Bypass', 'load-aware': 'Load-aware bypass' };
  const NETWORK = { 128: '#b8893a', 1000: '#a47ff0' };
  const NETWORK_LABEL = { 128: 'Ours, n = 128', 1000: "Paper's scale, n = 1,000" };
  const GAIN = '#4f8cff';
  const LOSS = '#e8743b';

  const title = (t, sub) => `<div class="ctitle">${t}${sub ? `<span>${sub}</span>` : ''}</div>`;
  const legend = modes => '<div class="legend">' +
    modes.map(m => `<span><i style="background:${MODE[m]}"></i>${MODE_LABEL[m]}</span>`).join('') + '</div>';
  const num = (v, digits) => v.toLocaleString('en-US', { maximumFractionDigits: digits, minimumFractionDigits: digits });

  // Horizontal bars, one group per row and one bar per mode, scaled to the largest value.
  // rows: [{ label, values: { mode: value } }]
  function groupedBars(rows, modes, unit, digits) {
    const max = Math.max(...rows.flatMap(r => modes.map(m => r.values[m] ?? 0)));
    return '<div class="rows">' + rows.map(r => `<span class="lbl">${r.label}</span><span class="bargroup">` +
      modes.map(m => {
        const v = r.values[m];
        return `<span class="track"><span class="hbar" style="width:calc((100% - 4.5em) * ${v / max});background:${MODE[m]}" ` +
          `data-tip="${r.label} · ${MODE_LABEL[m]}: ${num(v, digits)} ${unit}"></span><b class="val">${num(v, digits)}</b></span>`;
      }).join('') + '</span>').join('') + '</div>';
  }

  // Line chart of throughput kept against S, both networks, checker solid and model dashed.
  function kept({ kept: rows }) {
    const W = 820, H = 330, L = 56, R = 210, T = 12, B = 48;
    const pw = W - L - R, ph = H - T - B;
    const x = s => L + s / 30 * pw;
    const y = k => T + (1 - k / 100) * ph;
    const lines = [128, 1000].map(n => {
      const pts = rows.filter(r => r.nodes === n);
      const path = key => pts.map((p, i) => `${i ? 'L' : 'M'}${x(p.share).toFixed(1)} ${y(p[key]).toFixed(1)}`).join('');
      const hits = pts.map(p => `<circle cx="${x(p.share)}" cy="${y(p.checker)}" r="6" fill="transparent">` +
        `<title>${NETWORK_LABEL[n]}, S = ${p.share}%: checker ${Math.round(p.checker)}%, model ${Math.round(p.model)}%</title></circle>`).join('');
      const last = pts[pts.length - 1];
      return `<path d="${path('model')}" fill="none" stroke="${NETWORK[n]}" stroke-width="2" stroke-dasharray="5 5"/>` +
        `<path d="${path('checker')}" fill="none" stroke="${NETWORK[n]}" stroke-width="2.5" stroke-linejoin="round"/>` + hits +
        `<line x1="${x(last.share) + 8}" x2="${x(last.share) + 24}" y1="${y(last.checker)}" y2="${y(last.checker)}" stroke="${NETWORK[n]}" stroke-width="2.5"/>` +
        `<text class="end" x="${x(last.share) + 30}" y="${y(last.checker) + 5}">${NETWORK_LABEL[n]}</text>`;
    }).join('');
    return '<div class="legend"><span><i class="solid"></i>Checker (the paper\'s LP)</span>' +
      '<span><i class="dashed"></i>Model</span></div><div class="plot">' +
      `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Throughput kept against S: flat until a knee, earlier at the paper's scale">` +
      [0, 25, 50, 75, 100].map(k => `<line x1="${L}" x2="${L + pw}" y1="${y(k)}" y2="${y(k)}" class="grid"/>` +
        `<text class="tick" x="${L - 8}" y="${y(k) + 5}" text-anchor="end">${k}%</text>`).join('') +
      [0, 5, 10, 15, 20, 25, 30].map(s => `<text class="tick" x="${x(s)}" y="${T + ph + 22}" text-anchor="middle">${s}%</text>`).join('') +
      `<text class="axis" x="${L + pw / 2}" y="${H - 4}" text-anchor="middle">S, the small flows' share of bytes</text>` +
      `<text class="axis" transform="translate(14 ${T + ph / 2}) rotate(-90)" text-anchor="middle">Throughput kept</text>` +
      lines + '</svg></div>';
  }

  // Small flows under the permutation: the median the bypass cuts, the timeouts it adds.
  function gainCost({ gainAndCost: rows }) {
    const modes = ['none', 'shortest'];
    const byLoad = key => [...new Set(rows.map(r => r.load))].map(load => ({
      label: `Load ${load}`,
      values: Object.fromEntries(rows.filter(r => r.load === load).map(r => [r.bypass, r[key]])),
    }));
    return legend(modes) + '<div class="chart-row even">' +
      `<div>${title('Median completion time', 'µs')}${groupedBars(byLoad('median'), modes, 'µs', 1)}</div>` +
      `<div>${title('Waited for a timeout', '% of small flows')}${groupedBars(byLoad('timeouts'), modes, '%', 1)}</div>` +
      '</div>';
  }

  // Every 03 setting: the bypass's change in small flows' mean FCT, outlined where it loses.
  function verdicts({ verdicts: rows }) {
    const shares = [0.9, 8.3, 30], loads = [0.3, 0.6, 0.9];
    const settings = [['clique', 1], ['clique', 0.2], ['hubs', 1], ['hubs', 0.2], ['matchings', 1], ['matchings', 0.2]];
    const find = (p, f, s, l, kind) => rows.find(r => r.pattern === p && r.active === f && r.share === s && r.load === l && r.kind === kind);
    const color = c => {
      const strength = Math.min(1, Math.log10(1 + Math.abs(c)) / Math.log10(1 + 100));
      return `color-mix(in srgb, ${c < 0 ? GAIN : LOSS} ${Math.round(15 + 70 * strength)}%, #131d33)`;
    };
    const sign = c => (Math.round(c) === 0 ? '' : c > 0 ? '+' : '−') + Math.abs(Math.round(c)) + '%';
    const head = '<tr><th></th>' + shares.map(s => `<th colspan="3" class="group">S = ${s}%</th>`).join('') + '</tr>' +
      '<tr><th></th>' + shares.map(() => loads.map(l => `<th>${l}</th>`).join('')).join('') + '</tr>';
    const body = settings.map(([p, f]) => `<tr><th class="row">${p[0].toUpperCase() + p.slice(1)}, f = ${f}</th>` +
      shares.map(s => loads.map(l => {
        const small = find(p, f, s, l, 'small'), large = find(p, f, s, l, 'large');
        const tip = `${p}, f = ${f}, S = ${s}%, load ${l}. Mean FCT with the bypass: small flows ${sign(small.change)}` +
          `${small.loses ? ' (loses on every seed)' : ''}, large flows ${sign(large.change)}${large.loses ? ' (loses on every seed)' : ''}`;
        return `<td${small.loses ? ' class="callout"' : ''} style="background:${color(small.change)}" data-tip="${tip}">${sign(small.change)}</td>`;
      }).join('')).join('') + '</tr>').join('');
    return '<div class="legend"><span><i style="background:' + GAIN + '"></i>Faster with the bypass</span>' +
      '<span><i style="background:' + LOSS + '"></i>Slower</span><span><i class="outline"></i>Slower on all 3 topologies</span>' +
      '<span class="note">columns: load</span></div>' +
      `<table class="heat">${head}${body}</table>`;
  }

  // The load-aware bypass against the other two, timeouts of small and large flows.
  function loadAware({ rows: all }) {
    const modes = ['none', 'shortest', 'load-aware'];
    // The permutation (matchings at f = 1), at the S and loads where the bypass costs.
    const rows = all.filter(r => r.pattern === 'matchings' && r.active === 1 && r.share > 1 && r.load > 0.3);
    const seeds = Math.min(...rows.map(r => r.seeds));
    const settings = [...new Set(rows.map(r => `${r.share}|${r.load}`))];
    const panel = kind => settings.map(key => {
      const [share, load] = key.split('|').map(Number);
      return {
        label: `S = ${+share.toFixed(1)}%, load ${load}`,
        values: Object.fromEntries(rows.filter(r => r.kind === kind && r.share === share && r.load === load)
          .map(r => [r.bypass, r.timeouts])),
      };
    });
    return legend(modes) + '<div class="chart-row even">' +
      `<div>${title('Small flows that waited for a timeout', '%')}${groupedBars(panel('small'), modes, '%', 1)}</div>` +
      `<div>${title('Large flows that waited for a timeout', '%')}${groupedBars(panel('large'), modes, '%', 1)}</div>` +
      `</div><p class="source">Permutation; ${seeds === 1 ? 'one topology' : `${seeds} topologies`}. At load 0.3, timeouts are rare.</p>`;
  }

  const CHARTS = { kept: ['model', kept], gainCost: ['ns3', gainCost], verdicts: ['ns3', verdicts], loadAware: ['load-aware', loadAware] };

  async function init() {
    const cache = {};
    const load = name => (cache[name] ??= fetch(`data/${name}.json`).then(r => r.json()));
    await Promise.all([...document.querySelectorAll('.chart[data-chart]')].map(async el => {
      const [file, draw] = CHARTS[el.dataset.chart];
      el.innerHTML = draw(await load(file));
    }));
    Reveal.layout();
    document.dispatchEvent(new Event('charts-drawn'));
  }

  Reveal.isReady() ? init() : Reveal.on('ready', init);
})();
