export function compareRows(
  left: Record<string, unknown>,
  right: Record<string, unknown>,
  key: string,
  direction: 'higher' | 'lower',
): number

export function withRanks<T extends { id: string; score: number }>(
  rows: T[],
  direction: 'higher' | 'lower',
): (T & { rank: number })[]
