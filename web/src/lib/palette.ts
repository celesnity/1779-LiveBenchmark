import type { Release } from './catalog'

// Colours for the data run on void.
//
// Model identity: one hue per model, in the release's own result order, so a model keeps its
// colour whatever the ranking or filter. Checked as a set on the #0a1120 panel with every pair in
// play: all four sit in the dark lightness band, clear 3:1, and pass the normal-vision floor; the
// closest colour-blind pair (orchid and blue, deutan ΔE 7.6) is legal because every model is
// always named next to its mark. A fifth model gets the neutral slate, never a recycled hue.
export const MODEL_COLORS = ['#5a9cf2', '#e2733a', '#2fb37a', '#d468c8']
export const MODEL_FALLBACK = '#7d8cab'

// Score heat: four stops on one rising lightness line (indigo, blue, teal, pale gold), mixed in
// OKLab by the cell's value. Text turns dark from 38% up, where the fill gets too light for white.
export const HEAT_STOPS = ['#252f6e', '#2a66c2', '#4fcdbb', '#fff0b3']

export function modelSlot(release: Release, id: string) {
  const slot = release.results.findIndex(result => result.id === id)
  return slot >= 0 && slot < MODEL_COLORS.length ? slot : -1
}

export function modelColor(release: Release, id: string) {
  const slot = modelSlot(release, id)
  return slot < 0 ? MODEL_FALLBACK : MODEL_COLORS[slot]
}

/** Inline custom properties that hand a model's colour (and its stipple patterns) to a mark. */
export function modelStyle(release: Release, id: string) {
  const slot = modelSlot(release, id)
  return slot < 0
    ? `--m:${MODEL_FALLBACK}`
    : `--m:${MODEL_COLORS[slot]};--mp:url(#pc-m${slot});--mph:url(#pc-m${slot}-hi)`
}
