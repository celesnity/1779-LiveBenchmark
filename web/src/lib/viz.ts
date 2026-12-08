// Chart drawings as SVG strings. Pure functions with no runtime imports, so the same code
// draws the server render and redraws in the browser at the panel's real width.

export type VizMetric = { label: string; short: string; unit: 'percentage' | 'seconds' | 'count'; direction: 'higher' | 'lower' }
export type VizModel = {
  id: string; name: string; provider: string; rank: number; items: number
  /** Inline custom properties carrying the model's colour: --m, and stipple patterns --mp / --mph. */
  style: string
  correct?: number; interval?: [number, number]
  metrics: Record<string, number>
  topics: Record<string, { items: number; [key: string]: number }>
}
export type VizData = {
  primary: string
  items: number
  metrics: Record<string, VizMetric>
  topicMetrics: Record<string, VizMetric>
  models: VizModel[]
  topics: { id: string; label: string; short: string; items: number; area: string }[]
  areas: { id: string; label: string; topics: string[] }[]
}

const esc = (value: unknown) => String(value).replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]!)
const r1 = (v: number) => Math.round(v * 10) / 10

export function fmt(value: number | undefined, unit: VizMetric['unit']) {
  if (value === undefined || Number.isNaN(value)) return '–'
  if (unit === 'percentage') return `${value.toFixed(1)}%`
  if (unit === 'seconds') return `${value.toFixed(1)} s`
  return String(Math.round(value))
}

/** A clean axis: about four steps of 1, 2, 2.5 or 5 × 10^k, ending at or above the largest value. */
function axis(value: number) {
  const raw = (value || 1) / 4
  const exp = 10 ** Math.floor(Math.log10(raw))
  const step = ([1, 2, 2.5, 5, 10].find(s => s * exp >= raw) ?? 10) * exp
  const max = Math.ceil(value / step) * step
  return { max, ticks: Array.from({ length: Math.round(max / step) + 1 }, (_, i) => i * step) }
}

const tip = (title: string, value: string, note = '') =>
  `data-tip-title="${esc(title)}" data-tip-value="${esc(value)}"${note ? ` data-tip-note="${esc(note)}"` : ''}`

const svg = (width: number, height: number, label: string, body: string) =>
  `<svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="group" aria-label="${esc(label)}">${body}</svg>`

/** A small point cloud around a data point: decoration only. The point itself stays exact and on top. */
function cloud(cx: number, cy: number, spread = 7, count = 18) {
  let seed = Math.round(cx * 73 + cy * 131) % 2147483647 || 7
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647
  let out = ''
  for (let i = 0; i < count; i++) {
    // Box-Muller: dense near the point, thinning outwards, clamped so it never reaches a neighbour.
    const r = Math.min(2.2, Math.sqrt(-2 * Math.log(rand() + 1e-6))) * spread * 0.55 + 3
    const a = rand() * Math.PI * 2
    out += `<circle cx="${r1(cx + Math.cos(a) * r)}" cy="${r1(cy + Math.sin(a) * r)}" r="${(0.5 + rand() * 0.9).toFixed(2)}" style="--o:${(0.25 + rand() * 0.6).toFixed(2)};--d:${(-rand() * 9).toFixed(1)}s;--dx:${(rand() * 2 - 1).toFixed(2)}px;--dy:${(rand() * 2 - 1).toFixed(2)}px"/>`
  }
  return `<g class="cloud" aria-hidden="true">${out}</g>`
}

/** Bar with a square baseline end and a 4px rounded data end. */
function hbar(x: number, y: number, w: number, h: number, cls = 'bar') {
  const r = Math.min(4, w / 2, h / 2)
  if (w <= 0) return ''
  return `<path class="${cls}" d="M${r1(x)} ${r1(y)}h${r1(w - r)}a${r} ${r} 0 0 1 ${r} ${r}v${r1(h - 2 * r)}a${r} ${r} 0 0 1 -${r} ${r}h-${r1(w - r)}z"/>`
}

function sorted(models: VizModel[], key: string, direction: 'higher' | 'lower') {
  return [...models].filter(m => typeof m.metrics[key] === 'number')
    .sort((a, b) => direction === 'higher' ? b.metrics[key] - a.metrics[key] : a.metrics[key] - b.metrics[key])
}

/* ── Ranked bars, one metric at a time ── */
export function rankBars(data: VizData, state: { metric: string }, width: number) {
  const metric = data.metrics[state.metric] ?? data.metrics[data.primary]
  const key = data.metrics[state.metric] ? state.metric : data.primary
  const narrow = width < 560
  const rows = sorted(data.models, key, metric.direction)
  // Wide: name beside the bar. Narrow: name above the bar, so long names never collide.
  const valueW = narrow ? 62 : 92, rowH = narrow ? 56 : 52, barH = narrow ? 16 : 18, top = 6, axisH = 26
  const x0 = narrow ? 18 : 210, x1 = width - valueW
  const { max, ticks } = metric.unit === 'percentage' ? axis(100) : axis(Math.max(...rows.map(m => m.metrics[key])) * 1.02)
  const sx = (v: number) => x0 + ((x1 - x0) * Math.max(0, v)) / max
  const height = top + rows.length * rowH + axisH
  let body = ticks.map(v => `<g class="grid"><line x1="${r1(sx(v))}" x2="${r1(sx(v))}" y1="${top}" y2="${top + rows.length * rowH}"/><text x="${r1(sx(v))}" y="${height - 8}" text-anchor="middle">${esc(metric.unit === 'percentage' ? `${v}%` : metric.unit === 'seconds' ? `${Math.round(v)} s` : Math.round(v))}</text></g>`).join('')
  rows.forEach((m, i) => {
    const v = m.metrics[key]
    const y = top + i * rowH
    const by = narrow ? y + 24 : y + (rowH - barH) / 2
    const ci = key === data.primary && m.interval
    const end = Math.max(sx(v), ci ? sx(m.interval![1]) : 0)
    const note = ci ? `95% interval ${m.interval![0].toFixed(1)}–${m.interval![1].toFixed(1)}%` : metric.direction === 'lower' ? 'Lower is better' : ''
    body += `<g class="mark" role="img" tabindex="0" data-id="${esc(m.id)}" style="${m.style}" ${tip(m.name, fmt(v, metric.unit), note)} aria-label="${esc(`${i + 1}. ${m.name}: ${fmt(v, metric.unit)}${note ? `, ${note}` : ''}`)}">`
    body += `<rect class="hit" x="0" y="${y}" width="${width}" height="${rowH}"/>`
    body += `<text class="rank" x="0" y="${narrow ? y + 16 : y + rowH / 2 + 4}">${i + 1}</text>`
    body += narrow
      ? `<text class="name" x="18" y="${y + 16}">${esc(m.name)}</text><text class="sub" x="${width}" y="${y + 16}" text-anchor="end">${esc(m.provider)}</text>`
      : `<text class="name" x="22" y="${y + rowH / 2 - 3}">${esc(m.name)}</text><text class="sub" x="22" y="${y + rowH / 2 + 13}">${esc(m.provider)}</text>`
    body += `<rect class="track" x="${x0}" y="${by}" width="${r1(x1 - x0)}" height="${barH}" rx="4"/>`
    body += hbar(x0, by, sx(v) - x0, barH)
    if (ci) {
      const [lo, hi] = m.interval!.map(sx)
      const cy = by + barH / 2
      body += `<g class="whisker"><line x1="${r1(lo)}" x2="${r1(hi)}" y1="${cy}" y2="${cy}"/><line x1="${r1(lo)}" x2="${r1(lo)}" y1="${cy - 6}" y2="${cy + 6}"/><line x1="${r1(hi)}" x2="${r1(hi)}" y1="${cy - 6}" y2="${cy + 6}"/></g>`
    }
    body += `<text class="value" x="${r1(end + 8)}" y="${by + barH / 2 + 4.5}">${esc(fmt(v, metric.unit))}</text>`
    body += `</g>`
  })
  return svg(width, height, `${metric.label}, ${metric.direction === 'lower' ? 'lowest' : 'highest'} first: ${rows.map(m => `${m.name} ${fmt(m.metrics[key], metric.unit)}`).join('; ')}`, body)
}

/* ── Accuracy against time, with the frontier ── */
export function frontier(data: VizData, state: { y: string; x: string; scale: string }, width: number) {
  const ym = data.metrics[state.y] ?? data.metrics[data.primary], yk = data.metrics[state.y] ? state.y : data.primary
  const xm = data.metrics[state.x], xk = state.x
  const narrow = width < 560
  const log = state.scale === 'log'
  const height = narrow ? 340 : 420
  const L = narrow ? 40 : 52, R = narrow ? 14 : 28, T = 18, B = 50
  const pts = data.models.filter(m => typeof m.metrics[xk] === 'number' && typeof m.metrics[yk] === 'number')
  const xs = pts.map(m => m.metrics[xk])
  const lin = axis(Math.max(...xs) * 1.04)
  let lo = 0, hi = lin.max
  if (log) { lo = 10 ** Math.floor(Math.log10(Math.min(...xs) * .9)); hi = 10 ** Math.ceil(Math.log10(Math.max(...xs) * 1.1)) }
  const sx = (v: number) => L + (width - L - R) * (log ? (Math.log10(v) - Math.log10(lo)) / (Math.log10(hi) - Math.log10(lo)) : v / hi)
  const sy = (v: number) => T + (height - T - B) * (1 - v / 100)
  const xticks = log
    ? Array.from({ length: Math.round(Math.log10(hi / lo)) + 1 }, (_, i) => lo * 10 ** i).flatMap(d => [d, 2 * d, 5 * d]).filter(v => v >= lo && v <= hi)
    : lin.ticks
  let body = [0, 25, 50, 75, 100].map(v => `<g class="grid"><line x1="${L}" x2="${width - R}" y1="${r1(sy(v))}" y2="${r1(sy(v))}"/><text x="${L - 8}" y="${r1(sy(v)) + 4}" text-anchor="end">${v}%</text></g>`).join('')
  body += xticks.map(v => `<g class="grid"><line x1="${r1(sx(v))}" x2="${r1(sx(v))}" y1="${T}" y2="${height - B}"/><text x="${r1(sx(v))}" y="${height - B + 18}" text-anchor="middle">${Math.round(v)}</text></g>`).join('')
  body += `<text class="axis-label" x="${L + (width - L - R) / 2}" y="${height - 8}" text-anchor="middle">${esc(xm.label)} (s${log ? ', log scale' : ''})</text>`
  // Frontier: no other model is both faster and more accurate.
  const front: VizModel[] = []
  for (const m of [...pts].sort((a, b) => a.metrics[xk] - b.metrics[xk] || b.metrics[yk] - a.metrics[yk])) {
    if (!front.length || m.metrics[yk] > front[front.length - 1].metrics[yk]) front.push(m)
  }
  if (front.length > 1) {
    body += `<polyline class="frontier" points="${front.map(m => `${r1(sx(m.metrics[xk]))},${r1(sy(m.metrics[yk]))}`).join(' ')}"/>`
  }
  const onFront = new Set(front.map(m => m.id))
  // Place labels beside their points, then push apart any two on the same side that would touch.
  const lineH = narrow ? 15 : 30
  const labels = pts.map(m => {
    const px = sx(m.metrics[xk]), py = sy(m.metrics[yk])
    const right = px < L + (width - L - R) * (narrow ? .58 : .74)
    return { m, px, py, right, ty: py }
  }).sort((a, b) => a.py - b.py)
  // Keep each label clear of other points and their interval whiskers.
  const charW = narrow ? 7.2 : 7.6
  const band = (other: VizModel) => {
    const oy = sy(other.metrics[yk])
    return yk === data.primary && other.interval ? [sy(other.interval[1]), sy(other.interval[0])] : [oy - 8, oy + 8]
  }
  const boxOf = (label: typeof labels[number], right: boolean) => {
    const w = label.m.name.length * charW
    return right ? [label.px + 12, label.px + 12 + w] : [label.px - 12 - w, label.px - 12]
  }
  const covers = (label: typeof labels[number], right: boolean) => {
    const [bx0, bx1] = boxOf(label, right)
    return pts.some(other => {
      if (other.id === label.m.id) return false
      const ox = sx(other.metrics[xk])
      const [top, bottom] = band(other)
      return ox >= bx0 - 6 && ox <= bx1 + 6 && label.ty + 4 > top - 4 && label.ty - 11 < bottom + 4
    })
  }
  const fits = (label: typeof labels[number], right: boolean) => {
    const [bx0, bx1] = boxOf(label, right)
    return bx0 >= L && bx1 <= width - R
  }
  // Try the other side of the point before moving a label up or down.
  for (const label of labels) {
    if (covers(label, label.right) && fits(label, !label.right) && !covers(label, !label.right)) label.right = !label.right
  }
  for (const label of labels) {
    const [bx0, bx1] = boxOf(label, label.right)
    for (const other of pts) {
      if (other.id === label.m.id) continue
      const ox = sx(other.metrics[xk])
      if (ox < bx0 - 6 || ox > bx1 + 6) continue
      const [top, bottom] = band(other)
      if (label.ty + 4 > top - 4 && label.ty - 11 < bottom + 4) label.ty = top - 8
    }
  }
  for (let i = 1; i < labels.length; i++) for (let j = 0; j < i; j++) {
    const a = labels[j], b = labels[i]
    if (a.right === b.right && Math.abs(a.px - b.px) < 150 && b.ty - a.ty < lineH) b.ty = a.ty + lineH
  }
  for (const { m, px, py, right, ty } of labels) {
    const tx = right ? px + 12 : px - 12, anchor = right ? 'start' : 'end'
    const ci = yk === data.primary && m.interval
    const note = `${fmt(m.metrics[xk], 'seconds')} ${xm.short.toLowerCase()}${onFront.has(m.id) ? ' · on the frontier' : ''}`
    body += `<g class="mark point${onFront.has(m.id) ? ' front' : ''}" role="img" tabindex="0" style="${m.style}" ${tip(m.name, fmt(m.metrics[yk], ym.unit), note)} aria-label="${esc(`${m.name}: ${fmt(m.metrics[yk], ym.unit)} at ${note}`)}">`
    if (ci) {
      const [a, b] = m.interval!.map(sy)
      body += `<g class="whisker"><line x1="${r1(px)}" x2="${r1(px)}" y1="${r1(b)}" y2="${r1(a)}"/><line x1="${r1(px - 5)}" x2="${r1(px + 5)}" y1="${r1(b)}" y2="${r1(b)}"/><line x1="${r1(px - 5)}" x2="${r1(px + 5)}" y1="${r1(a)}" y2="${r1(a)}"/></g>`
    }
    // A label pushed away from its point keeps a short leader back to it.
    if (Math.abs((narrow ? ty : ty - 7) - py) > 12) body += `<line class="leader" x1="${r1(px)}" y1="${r1(py)}" x2="${r1(right ? px + 9 : px - 9)}" y2="${r1(narrow ? ty : ty - 7)}"/>`
    body += `<circle class="hit" cx="${r1(px)}" cy="${r1(py)}" r="16"/>${cloud(px, py, 9, 24)}<circle class="dot" cx="${r1(px)}" cy="${r1(py)}" r="6"/>`
    body += `<text class="name" x="${r1(tx)}" y="${r1(narrow ? ty + 4 : ty - 3)}" text-anchor="${anchor}">${esc(m.name)}</text>`
    if (!narrow) body += `<text class="sub" x="${r1(tx)}" y="${r1(ty + 13)}" text-anchor="${anchor}">${esc(`${fmt(m.metrics[yk], ym.unit)} · ${fmt(m.metrics[xk], 'seconds')}`)}</text>`
    body += `</g>`
  }
  if (front.length) {
    const last = front[front.length - 1]
    const text = front.length > 1 ? 'Frontier' : 'Best on both axes'
    body += `<text class="frontier-label" x="${r1(sx(last.metrics[xk]))}" y="${r1(sy(last.metrics[yk]) - (yk === data.primary && last.interval ? sy(last.metrics[yk]) - sy(last.interval[1]) + 10 : 16))}" text-anchor="${sx(last.metrics[xk]) < L + 60 ? 'start' : 'middle'}">${text}</text>`
  }
  const chart = svg(width, height, `${ym.label} against ${xm.label.toLowerCase()}: ${pts.map(m => `${m.name} ${fmt(m.metrics[yk], ym.unit)} at ${fmt(m.metrics[xk], 'seconds')}`).join('; ')}`, body)
  // Phones drop the value labels beside the points, so list them under the plot.
  if (!narrow) return chart
  const list = [...pts].sort((a, b) => b.metrics[yk] - a.metrics[yk])
    .map(m => `<li><span>${esc(m.name)}</span><span>${esc(fmt(m.metrics[yk], ym.unit))} · ${esc(fmt(m.metrics[xk], 'seconds'))}</span></li>`).join('')
  return `${chart}<ol class="viz-values" aria-hidden="true">${list}</ol>`
}

/* ── Two values per model on one axis ── */
type Pair = { name: string; style: string; a: number; b: number; note: string; tipA: string; tipB: string }
function dumbbell(rows: Pair[], opts: { max: number; unit: VizMetric['unit']; label: string }, width: number) {
  // Narrow: the name sits above its row instead of beside it.
  const narrow = width < 480
  const noteW = narrow ? 48 : 64, rowH = narrow ? 50 : 42, top = 4, axisH = 26
  const x0 = narrow ? 6 : 150, x1 = width - noteW - 8
  const { max, ticks } = axis(opts.max)
  const sx = (v: number) => x0 + ((x1 - x0) * v) / max
  const height = top + rows.length * rowH + axisH
  let body = ticks.map(v => `<g class="grid"><line x1="${r1(sx(v))}" x2="${r1(sx(v))}" y1="${top}" y2="${top + rows.length * rowH}"/><text x="${r1(sx(v))}" y="${height - 8}" text-anchor="middle">${opts.unit === 'percentage' ? `${v}%` : `${Math.round(v)} s`}</text></g>`).join('')
  rows.forEach((row, i) => {
    const cy = narrow ? top + i * rowH + 34 : top + i * rowH + rowH / 2
    const [xa, xb] = [sx(row.a), sx(row.b)]
    body += `<g class="mark" role="img" tabindex="0" style="${row.style}" ${tip(row.name, `${row.tipA} → ${row.tipB}`, row.note)} aria-label="${esc(`${row.name}: ${row.tipA} to ${row.tipB}, ${row.note}`)}">`
    body += `<rect class="hit" x="0" y="${top + i * rowH}" width="${width}" height="${rowH}"/>`
    body += `<text class="name" x="0" y="${narrow ? cy - 14 : cy + 4}">${esc(row.name)}</text>`
    body += `<line class="link" x1="${r1(Math.min(xa, xb))}" x2="${r1(Math.max(xa, xb))}" y1="${cy}" y2="${cy}"/>`
    body += `${cloud(xa, cy, 6, 14)}${cloud(xb, cy, 6, 10)}<circle class="dot" cx="${r1(xa)}" cy="${cy}" r="6"/><circle class="ring" cx="${r1(xb)}" cy="${cy}" r="5.5"/>`
    body += `<text class="note" x="${width}" y="${cy + 4}" text-anchor="end">${esc(row.note)}</text>`
    body += `</g>`
  })
  return svg(width, height, opts.label, body)
}

export function partialGap(data: VizData, _state: unknown, width: number) {
  const rows = data.models.filter(m => typeof m.metrics['judged-parts'] === 'number').map(m => {
    const a = m.metrics[data.primary], b = m.metrics['judged-parts']
    return { name: m.name, style: m.style, a, b, note: `+${(b - a).toFixed(1)}`, tipA: fmt(a, 'percentage'), tipB: fmt(b, 'percentage') }
  })
  return dumbbell(rows, { max: 100, unit: 'percentage', label: `Whole-question accuracy against part accuracy: ${rows.map(r => `${r.name} ${r.tipA} to ${r.tipB}`).join('; ')}` }, width)
}

export function latencySpread(data: VizData, _state: unknown, width: number) {
  const rows = sorted(data.models, 'median-seconds', 'lower').filter(m => typeof m.metrics['p95-seconds'] === 'number').map(m => {
    const a = m.metrics['median-seconds'], b = m.metrics['p95-seconds']
    return { name: m.name, style: m.style, a, b, note: `${(b / a).toFixed(1)}×`, tipA: `${fmt(a, 'seconds')} median`, tipB: `${fmt(b, 'seconds')} p95` }
  })
  if (!rows.length) return ''
  return dumbbell(rows, { max: Math.max(...rows.map(r => r.b)) * 1.02, unit: 'seconds', label: `Median and p95 response time: ${rows.map(r => `${r.name} ${r.tipA}, ${r.tipB}`).join('; ')}` }, width)
}

/* ── Every topic, every model ── */
export function topicDots(data: VizData, state: { metric: string; focus: string; order: string }, width: number) {
  const key = data.topicMetrics[state.metric] ? state.metric : Object.keys(data.topicMetrics)[0]
  const focus = data.models.find(m => m.id === state.focus) ?? data.models[0]
  const narrow = width < 560
  // Narrow: each topic name sits on its own line above its dots.
  const valueW = 40, rowH = narrow ? 44 : 28, areaH = 34, axisH = 24
  const x0 = narrow ? 6 : 250, x1 = width - valueW
  const sx = (v: number) => x0 + ((x1 - x0) * v) / 100
  const valuesOf = (id: string) => data.models.map(m => ({ m, v: m.topics[id]?.[key] })).filter((x): x is { m: VizModel; v: number } => typeof x.v === 'number')
  const spread = (id: string) => { const v = valuesOf(id).map(x => x.v); return v.length ? Math.max(...v) - Math.min(...v) : -1 }
  type Line = { kind: 'area'; label: string; items: number } | { kind: 'topic'; id: string }
  let lines: Line[]
  if (state.order === 'size') lines = [...data.topics].sort((a, b) => b.items - a.items).map(t => ({ kind: 'topic', id: t.id }))
  else if (state.order === 'spread') lines = [...data.topics].sort((a, b) => spread(b.id) - spread(a.id)).map(t => ({ kind: 'topic', id: t.id }))
  else lines = data.areas.flatMap(area => [
    { kind: 'area' as const, label: area.label, items: area.topics.reduce((n, id) => n + (data.topics.find(t => t.id === id)?.items ?? 0), 0) },
    ...area.topics.map(id => ({ kind: 'topic' as const, id })),
  ])
  let y = axisH
  let body = ''
  const plotTop = y
  const rowsSvg: string[] = []
  for (const line of lines) {
    if (line.kind === 'area') {
      rowsSvg.push(`<text class="area" x="0" y="${y + areaH - 10}">${esc(line.label)}</text><text class="area-n" x="${width}" y="${y + areaH - 10}" text-anchor="end">${line.items} q</text>`)
      y += areaH
      continue
    }
    const topic = data.topics.find(t => t.id === line.id)!
    const cy = narrow ? y + 31 : y + rowH / 2
    const few = topic.items < 5
    rowsSvg.push(`<text class="topic${few ? ' few' : ''}" x="0" y="${narrow ? y + 14 : cy + 4}">${esc(topic.short)}<tspan class="n" dx="6">${topic.items}</tspan></text>`)
    const vals = valuesOf(topic.id)
    if (!vals.length) {
      rowsSvg.push(`<text class="empty" x="${x0}" y="${cy + 4}">No score on this metric</text>`)
    } else {
      const nums = vals.map(x => x.v)
      rowsSvg.push(`<line class="range" x1="${r1(sx(Math.min(...nums)))}" x2="${r1(sx(Math.max(...nums)))}" y1="${cy}" y2="${cy}"/>`)
      for (const { m, v } of vals.filter(x => x.m.id !== focus.id)) {
        rowsSvg.push(`<circle class="other" cx="${r1(sx(v))}" cy="${cy}" r="4.5" ${tip(m.name, fmt(v, 'percentage'), `${topic.short} · ${topic.items} questions`)}/>`)
      }
      const f = vals.find(x => x.m.id === focus.id)
      if (f) {
        rowsSvg.push(`<circle class="focus" cx="${r1(sx(f.v))}" cy="${cy}" r="6" ${tip(f.m.name, fmt(f.v, 'percentage'), `${topic.short} · ${topic.items} questions`)}/>`)
        rowsSvg.push(`<text class="value" x="${width}" y="${cy + 4}" text-anchor="end">${Math.round(f.v)}</text>`)
      }
    }
    y += rowH
  }
  const height = y + 24
  body += [0, 25, 50, 75, 100].map(v => `<g class="grid"><line x1="${r1(sx(v))}" x2="${r1(sx(v))}" y1="${plotTop}" y2="${y + 4}"/><text x="${r1(sx(v))}" y="14" text-anchor="middle">${v}%</text><text x="${r1(sx(v))}" y="${y + 18}" text-anchor="middle">${v}%</text></g>`).join('')
  body += rowsSvg.join('')
  return svg(width, height, `${data.topicMetrics[key].label} in each topic, ${focus.name} highlighted against the other models.`, body)
}

export const renderers = { rank: rankBars, frontier, gap: partialGap, latency: latencySpread, topics: topicDots } as const
export type ChartKind = keyof typeof renderers

/** The frontier panel's finding, for the current accuracy metric and time statistic. */
export function frontierTitle(data: VizData, y: string, x: string) {
  const pts = data.models.filter(m => typeof m.metrics[x] === 'number' && typeof m.metrics[y] === 'number')
  if (!pts.length) return 'Accuracy against response time'
  const best = [...pts].sort((a, b) => b.metrics[y] - a.metrics[y])[0]
  const fastest = [...pts].sort((a, b) => a.metrics[x] - b.metrics[x])[0]
  const metric = (data.metrics[y]?.short ?? 'accuracy').toLowerCase()
  const stat = x === 'p95-seconds' ? 'P95 time' : 'median time'
  return fastest.id === best.id
    ? `${best.name} is both the most accurate (${metric}) and the fastest (${stat})`
    : `${best.name} is the most accurate (${metric}); ${fastest.name} is the fastest (${stat})`
}
