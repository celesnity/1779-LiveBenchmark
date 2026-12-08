// 3D simplex noise (after Stefan Gustavson's public-domain reference), seeded so the field
// looks the same on every load. Returns roughly −1…1.

const GRAD = [
  [1, 1, 0], [-1, 1, 0], [1, -1, 0], [-1, -1, 0],
  [1, 0, 1], [-1, 0, 1], [1, 0, -1], [-1, 0, -1],
  [0, 1, 1], [0, -1, 1], [0, 1, -1], [0, -1, -1],
]
const F3 = 1 / 3
const G3 = 1 / 6

export function simplex3(seed = 1779) {
  const p = new Uint8Array(256)
  for (let i = 0; i < 256; i++) p[i] = i
  let s = seed >>> 0
  for (let i = 255; i > 0; i--) {
    s = (s * 1664525 + 1013904223) >>> 0
    const j = s % (i + 1)
    const t = p[i]; p[i] = p[j]; p[j] = t
  }
  const perm = new Uint8Array(512)
  const mod = new Uint8Array(512)
  for (let i = 0; i < 512; i++) { perm[i] = p[i & 255]; mod[i] = perm[i] % 12 }

  return (x: number, y: number, z: number) => {
    const s0 = (x + y + z) * F3
    const i = Math.floor(x + s0), j = Math.floor(y + s0), k = Math.floor(z + s0)
    const t0 = (i + j + k) * G3
    const x0 = x - (i - t0), y0 = y - (j - t0), z0 = z - (k - t0)
    let i1, j1, k1, i2, j2, k2
    if (x0 >= y0) {
      if (y0 >= z0) { i1 = 1; j1 = 0; k1 = 0; i2 = 1; j2 = 1; k2 = 0 }
      else if (x0 >= z0) { i1 = 1; j1 = 0; k1 = 0; i2 = 1; j2 = 0; k2 = 1 }
      else { i1 = 0; j1 = 0; k1 = 1; i2 = 1; j2 = 0; k2 = 1 }
    } else {
      if (y0 < z0) { i1 = 0; j1 = 0; k1 = 1; i2 = 0; j2 = 1; k2 = 1 }
      else if (x0 < z0) { i1 = 0; j1 = 1; k1 = 0; i2 = 0; j2 = 1; k2 = 1 }
      else { i1 = 0; j1 = 1; k1 = 0; i2 = 1; j2 = 1; k2 = 0 }
    }
    const x1 = x0 - i1 + G3, y1 = y0 - j1 + G3, z1 = z0 - k1 + G3
    const x2 = x0 - i2 + 2 * G3, y2 = y0 - j2 + 2 * G3, z2 = z0 - k2 + 2 * G3
    const x3 = x0 - 1 + 3 * G3, y3 = y0 - 1 + 3 * G3, z3 = z0 - 1 + 3 * G3
    const ii = i & 255, jj = j & 255, kk = k & 255
    const corner = (gi: number, dx: number, dy: number, dz: number) => {
      const t = 0.6 - dx * dx - dy * dy - dz * dz
      if (t < 0) return 0
      const g = GRAD[gi]
      return t * t * t * t * (g[0] * dx + g[1] * dy + g[2] * dz)
    }
    return 32 * (
      corner(mod[ii + perm[jj + perm[kk]]], x0, y0, z0) +
      corner(mod[ii + i1 + perm[jj + j1 + perm[kk + k1]]], x1, y1, z1) +
      corner(mod[ii + i2 + perm[jj + j2 + perm[kk + k2]]], x2, y2, z2) +
      corner(mod[ii + 1 + perm[jj + 1 + perm[kk + 1]]], x3, y3, z3)
    )
  }
}
