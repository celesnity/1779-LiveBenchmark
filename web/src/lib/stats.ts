import { format, type Release, type Result } from './catalog'
import { withRanks } from './ranking.mjs'

/** Wilson score interval for k successes out of n, as percentages. */
export function wilson(k: number, n: number, z = 1.96): [number, number] {
  if (!n) return [0, 0]
  const p = k / n
  const d = 1 + (z * z) / n
  const centre = (p + (z * z) / (2 * n)) / d
  const half = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / d
  return [100 * Math.max(0, centre - half), 100 * Math.min(1, centre + half)]
}

const SHORT: Record<string, string> = {
  'Manufacturing processes and plant operations': 'Plant operations',
  'Production performance and costs': 'Performance & costs',
  'Automation fundamentals': 'Automation basics',
  'Control systems for industry': 'Control systems',
  'Sensors, actuators, and control hardware': 'Sensors & actuators',
  'Computer-controlled machining (CNC)': 'CNC machining',
  'Robot systems for manufacturing': 'Robot systems',
  'Discrete control and PLCs': 'Discrete control & PLCs',
  'Materials movement in factories': 'Material movement',
  'Manufacturing storage and retrieval': 'Storage & retrieval',
  'Single-workstation manufacturing cells': 'Single-station cells',
  'Manual assembly and line balancing': 'Line balancing',
  'Automated transfer and production lines': 'Transfer lines',
  'Assembly automation': 'Assembly automation',
  'Part families and cellular production': 'Cellular production',
  'Flexible automated production systems': 'Flexible systems',
  'Manufacturing quality management': 'Quality management',
  'Planning and conducting inspections': 'Inspection planning',
  'Measurement and inspection equipment': 'Measurement equipment',
  'Process planning and concurrent product development': 'Process planning',
  'Production scheduling and control': 'Scheduling & control',
  'Lean operations and just-in-time production': 'Lean & JIT',
}

export const shortTopic = (label: string) => SHORT[label] ?? label

export type Row = Result & { score: number; rank: number; interval?: [number, number]; correct?: number }

/** Rows for one protocol, ranked by the release's primary metric, with a 95% interval when a count is known. */
export function rankedRows(release: Release, protocol: string): Row[] {
  const primary = release.metrics[release.primary_metric]
  const countKey = release.ranking_count_metric
  const rows = release.results.filter(row => row.protocol === protocol).map(row => {
    const correct = countKey ? row.metrics[countKey] : undefined
    const score = correct !== undefined ? (100 * correct) / row.items : row.metrics[release.primary_metric]
    return { ...row, score, correct, interval: correct !== undefined ? wilson(correct, row.items) : undefined }
  })
  return withRanks(rows, primary.direction) as Row[]
}

/** All topics seen across rows, largest first. */
export function topicList(rows: Result[]) {
  return [...new Map(rows.flatMap(row => row.topics).map(topic => [topic.id, topic])).values()]
    .sort((a, b) => b.items - a.items || a.id.localeCompare(b.id))
}

export function overlaps(a?: [number, number], b?: [number, number]) {
  return !!a && !!b && a[0] <= b[1] && b[0] <= a[1]
}

/** One plain sentence that states the result, with the interval when there is one. */
export function resultSentence(release: Release, rows: Row[]) {
  const [first, second] = rows
  if (!first) return ''
  const metric = release.metrics[release.primary_metric]
  const label = release.ranking_count_metric ? `of ${release.item_label} fully correct` : metric.label.toLowerCase()
  const lead = `${first.name} leads with ${format(first.score, { ...metric, unit: 'percentage' })} ${label}`
  const ci = first.interval ? ` (95% interval ${first.interval[0].toFixed(1)}–${first.interval[1].toFixed(1)}%)` : ''
  if (!second) return `${lead}${ci}.`
  const gap = first.score - second.score
  const tie = overlaps(first.interval, second.interval)
  return `${lead}${ci}, ${gap.toFixed(1)} points ahead of ${second.name}${tie ? ', inside overlapping intervals' : ''}.`
}

/** The strongest and weakest topics for one model on one topic metric. */
export function extremes(row: Result, key: string, count = 2) {
  const scored = row.topics.filter(topic => topic.metrics[key] !== undefined && topic.items >= 5)
    .sort((a, b) => b.metrics[key] - a.metrics[key] || b.items - a.items)
  return { best: scored.slice(0, count), worst: scored.slice(-count).reverse() }
}
