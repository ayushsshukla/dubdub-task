// A dawn sky painted from a seed: two gradients and layered noise for clouds.

function randomFrom(seed) {
  let a = 2166136261;
  for (const c of String(seed)) a = Math.imul(a ^ c.charCodeAt(0), 16777619);
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function noise(random) {
  const size = 64;
  const grid = Float32Array.from({ length: size * size }, random);
  const at = (x, y) => grid[(y & 63) * size + (x & 63)];
  const ease = (t) => t * t * (3 - 2 * t);
  return (x, y) => {
    const x0 = Math.floor(x), y0 = Math.floor(y), u = ease(x - x0), v = ease(y - y0);
    const top = at(x0, y0) * (1 - u) + at(x0 + 1, y0) * u;
    const low = at(x0, y0 + 1) * (1 - u) + at(x0 + 1, y0 + 1) * u;
    return top * (1 - v) + low * v;
  };
}

const SKIES = [
  [[176, 201, 226], [224, 211, 220], [250, 214, 178], [248, 226, 205]],
  [[172, 206, 222], [212, 219, 224], [249, 208, 190], [250, 226, 208]],
  [[186, 196, 226], [226, 208, 222], [248, 204, 190], [249, 224, 198]],
];

export function paintSky(canvas, seed) {
  const random = randomFrom(seed);
  const field = noise(random);
  const stops = SKIES[Math.floor(random() * SKIES.length)];
  const shift = random() * 40, tilt = 0.25 + random() * 0.3;
  const w = (canvas.width = 220), h = (canvas.height = 330);
  const context = canvas.getContext("2d");
  const image = context.createImageData(w, h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const along = Math.min(2.999, (y / h) * 3.2 + (x / w) * 0.25);
      const i = Math.floor(along), t = along - i;
      let cloud = 0, scale = 1, weight = 0.5;
      for (let octave = 0; octave < 5; octave++) {
        cloud += weight * field(shift + (x / 74 + (y / 74) * tilt) * scale, shift + (y / 30) * scale);
        scale *= 2.03;
        weight *= 0.5;
      }
      const fade = Math.max(0, 1 - y / (h * 0.75));
      const puff = Math.max(0, Math.min(1, (cloud - 0.5) * 4.5)) * 0.62 * fade;
      const warm = [255, 236 - 10 * t, 226];
      const p = (y * w + x) * 4;
      for (let k = 0; k < 3; k++) {
        const base = stops[i][k] * (1 - t) + stops[i + 1][k] * t;
        image.data[p + k] = base + (warm[k] - base) * puff;
      }
      image.data[p + 3] = 255;
    }
  }
  context.putImageData(image, 0, 0);
}
