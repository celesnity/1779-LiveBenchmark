/**
 * Topic areas used only to group charts on this site. The grouping is ours, by subject,
 * and does not change how any score is computed. Unknown topics fall into "Other topics".
 */
type Area = { id: string; label: string; topics: string[] }

const AREAS: Record<string, Area[]> = {
  '1779-ie-me-reasoning-benchmark': [
    { id: 'production', label: 'Production basics', topics: ['2', '3'] },
    { id: 'automation', label: 'Automation and control', topics: ['4', '5', '6', '7', '8', '9'] },
    { id: 'handling', label: 'Material handling', topics: ['10', '11'] },
    { id: 'systems', label: 'Manufacturing systems', topics: ['14', '15', '16', '17', '18', '19'] },
    { id: 'quality', label: 'Quality and inspection', topics: ['20', '21', '22'] },
    { id: 'planning', label: 'Planning and scheduling', topics: ['24', '25', '26'] },
  ],
}

export function areasFor(benchmark: string, topicIds: string[]): Area[] {
  const known = AREAS[benchmark] ?? []
  const used = new Set(known.flatMap(area => area.topics))
  const areas = known
    .map(area => ({ ...area, topics: area.topics.filter(id => topicIds.includes(id)) }))
    .filter(area => area.topics.length > 0)
  const rest = topicIds.filter(id => !used.has(id))
  return rest.length ? [...areas, { id: 'other', label: 'Other topics', topics: rest }] : areas
}
