import type { Release } from './catalog'
import { shortTopic, wilson, type Row } from './stats'
import { areasFor } from './areas'
import { modelStyle } from './palette'
import type { VizData } from './viz'

const SHORT_METRIC: Record<string, string> = {
  whole: 'Whole-question',
  'fully-correct': 'Fully correct',
  'judged-parts': 'Parts, judge',
  'numeric-parts': 'Parts, numeric',
  'trap-follows': 'Trap follows',
  'median-seconds': 'Median time',
  'p95-seconds': 'P95 time',
}

/** Everything the charts need, as plain JSON that can be shipped to the browser. */
export function buildViz(release: Release, rows: Row[]): VizData {
  const topicMap = new Map<string, { id: string; label: string; items: number }>()
  for (const row of rows) for (const topic of row.topics) if (!topicMap.has(topic.id)) topicMap.set(topic.id, topic)
  const topicIds = [...topicMap.keys()].sort((a, b) => Number(a) - Number(b) || a.localeCompare(b))
  const areas = areasFor(release.id, topicIds)
  const areaOf = new Map(areas.flatMap(area => area.topics.map(id => [id, area.id] as const)))
  return {
    primary: release.primary_metric,
    items: release.splits[release.ranking_split].items,
    metrics: Object.fromEntries(Object.entries(release.metrics).map(([key, metric]) => [key, { ...metric, short: SHORT_METRIC[key] ?? metric.label }])),
    topicMetrics: Object.fromEntries(Object.entries(release.topic_metrics).map(([key, metric]) => [key, { ...metric, short: metric.label }])),
    models: rows.map(row => ({
      id: row.id,
      name: row.name,
      provider: row.provider,
      style: modelStyle(release, row.id),
      rank: row.rank,
      items: row.items,
      correct: row.correct,
      interval: row.interval,
      metrics: { ...row.metrics, [release.primary_metric]: row.score },
      topics: Object.fromEntries(row.topics.map(topic => [topic.id, { items: topic.items, ...topic.metrics }])),
    })),
    topics: topicIds.map(id => {
      const topic = topicMap.get(id)!
      return { id, label: topic.label, short: shortTopic(topic.label), items: topic.items, area: areaOf.get(id) ?? 'other' }
    }),
    areas: areas.map(({ id, label, topics }) => ({ id, label, topics })),
  }
}

/** Item-weighted accuracy for each model in each area, over topics that report the metric. */
export function areaScores(data: VizData, key: string) {
  return data.models.map(model => ({
    model,
    cells: data.areas.map(area => {
      let hit = 0, total = 0
      for (const id of area.topics) {
        const topic = model.topics[id]
        const value = topic?.[key]
        if (topic && typeof value === 'number') { hit += (value * topic.items) / 100; total += topic.items }
      }
      return { area, value: total ? (100 * hit) / total : undefined, items: total }
    }),
  }))
}

/** Difference in percentage points with a Newcombe hybrid-score 95% interval (runs treated as independent). */
export function difference(a: { correct?: number; items: number }, b: { correct?: number; items: number }) {
  if (a.correct === undefined || b.correct === undefined) return undefined
  const p1 = (100 * a.correct) / a.items, p2 = (100 * b.correct) / b.items
  const [l1, u1] = wilson(a.correct, a.items), [l2, u2] = wilson(b.correct, b.items)
  const d = p1 - p2
  return { d, lo: d - Math.hypot(p1 - l1, u2 - p2), hi: d + Math.hypot(u1 - p1, p2 - l2) }
}

/**
 * Topics each model wins outright, plus topics where it shares the top score, among topics with
 * at least `min` questions. A topic where every model ties separates nobody and is left out.
 */
export function topicWins(data: VizData, key: string, min = 5) {
  const outright = new Map(data.models.map(model => [model.id, [] as string[]]))
  const shared = new Map(data.models.map(model => [model.id, [] as string[]]))
  let counted = 0, tied = 0
  for (const topic of data.topics) {
    if (topic.items < min) continue
    const scored = data.models.map(model => ({ model, value: model.topics[topic.id]?.[key] })).filter((x): x is { model: typeof x.model; value: number } => typeof x.value === 'number')
    if (!scored.length) continue
    const best = Math.max(...scored.map(x => x.value))
    const top = scored.filter(x => x.value === best)
    if (scored.length > 1 && top.length === scored.length) { tied++; continue }
    counted++
    for (const x of top) (top.length === 1 ? outright : shared).get(x.model.id)!.push(topic.short)
  }
  return { counted, tied, rows: data.models.map(model => ({ model, outright: outright.get(model.id)!, shared: shared.get(model.id)! })) }
}
