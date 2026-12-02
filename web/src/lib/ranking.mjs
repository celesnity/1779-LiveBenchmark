/** Compare rank scores, preserving a stable order among ties and unavailable values. */
export function compareRows(left, right, key, direction) {
  const a = left[key]
  const b = right[key]
  if (a == null && b != null) return 1
  if (b == null && a != null) return -1
  if (a !== b && a != null && b != null) {
    const comparison = typeof a === 'number' ? a - b : String(a).localeCompare(String(b))
    if (comparison) return direction === 'lower' ? comparison : -comparison
  }
  return String(left.id).localeCompare(String(right.id))
}

export function withRanks(rows, direction) {
  let previous
  let rank = 0
  return [...rows].sort((a, b) => compareRows(a, b, 'score', direction)).map((row, index) => {
    if (row.score !== previous) {
      rank = index + 1
      previous = row.score
    }
    return { ...row, rank }
  })
}
