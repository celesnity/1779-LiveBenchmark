import { test } from 'node:test'
import assert from 'node:assert/strict'
import { compareRows, withRanks } from './ranking.mjs'

test('ranks exact scores, preserving ties and stable row order', () => {
  const rows = [
    { id: 'c', score: 22.154 }, { id: 'b', score: 22.155 }, { id: 'a', score: 22.155 },
  ]
  assert.deepEqual(withRanks(rows, 'higher').map(({ id, rank }) => [id, rank]), [
    ['a', 1], ['b', 1], ['c', 3],
  ])
})

test('sorts ascending metrics and keeps missing values at the end', () => {
  const rows = [{ id: 'a', time: null }, { id: 'b', time: 30 }, { id: 'c', time: 10 }]
  assert.deepEqual(rows.sort((a, b) => compareRows(a, b, 'time', 'lower')).map(r => r.id),
    ['c', 'b', 'a'])
})
