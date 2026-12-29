// The shapes: flowers, waveforms and stems. A flower is the song going round once: each petal shows
// how loud that track is in that part, starting from the top.
const PETALS = {
  vocals: 9, lead: 9, backing: 12, soprano: 14, alto: 10, tenor: 8, low: 6,
  instrumental: 14, bass: 6, guitar: 11, electric: 7, acoustic: 13, piano: 16, bleed: 5,
  other: 8, synth: 10, organ: 15, strings: 12, wind: 7, rest: 5, unbowed: 8,
  rhythm: 12, drums: 12, kick: 5, snare: 7, toms: 6, hihat: 13, ride: 10, crash: 9, cymbals: 11,
  percussion: 8, congas: 5, tambourine: 14, bells: 6, triangle: 3, chimes: 11, clatter: 7,
};

export const svg = (name, attributes = {}, children = []) => {
  const node = document.createElementNS('http://www.w3.org/2000/svg', name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  node.append(...children);
  return node;
};

const heights = (shape) => shape.match(/../g).map((pair) => parseInt(pair, 16) / 255);

/** With `playable`, the centre shows play or pause. */
export function flower(key, shape, playable = false) {
  const count = PETALS[key], values = heights(shape), width = 118 / count;
  const petals = Array.from({ length: count }, (_, i) => {
    const part = values.slice(Math.floor(i * values.length / count), Math.floor((i + 1) * values.length / count));
    const length = 20 + 28 * part.reduce((a, b) => a + b, 0) / part.length;
    return svg('path', { d: `M0 0C${-width} ${-length * .45} ${-width * .8} ${-length} 0 ${-length}S${width} ${-length * .45} 0 0`,
      transform: `rotate(${360 * i / count})` });
  });
  return svg('svg', { class: 'flower', viewBox: '-50 -50 100 100', 'aria-hidden': 'true' },
    [svg('g', { class: 'petals' }, petals), svg('circle', { class: 'centre', r: playable ? 15 : 8 }), ...(playable ? [sign()] : [])]);
}

/** Play and pause, one on top of the other; the stylesheet shows the right one. */
function sign(scale = 1) {
  return svg('g', { class: 'sign', transform: `scale(${scale})` },
    [svg('path', { class: 'play', d: 'M-4-7L8 0L-4 7Z' }), svg('path', { class: 'pause', d: 'M-6-6.5h4v13h-4zM2-6.5h4v13h-4z' })]);
}

export function playSign() {
  return svg('svg', { viewBox: '-24 -24 48 48', 'aria-hidden': 'true' }, [sign(1.35)]);
}

export function waveform(shape, className = '') {
  const bars = heights(shape).map((value, i) => {
    const half = Math.max(1.5, value * 48);
    return `M${i + .18} ${50 - half}h.64v${half * 2}h-.64z`;
  });
  return svg('svg', { class: `wave ${className}`, viewBox: `0 0 ${bars.length} 100`, preserveAspectRatio: 'none', 'aria-hidden': 'true' },
    [svg('path', { d: bars.join('') })]);
}

const curve = ([x1, y1], [x2, y2]) => `M${x1} ${y1}C${(x1 + x2) / 2} ${y1} ${(x1 + x2) / 2} ${y2} ${x2} ${y2}`;

// Each stem is drawn twice: the path still to grow and what has already grown (--growth, 0 to 1).
function stem(from, to, thickness, growth, hushed = false) {
  const d = curve(from, to);
  const alive = svg('path', { d, class: `grown${hushed ? ' hushed' : ''}`, pathLength: 1, 'stroke-width': thickness });
  alive.style.setProperty('--growth', growth);
  return [svg('path', { d, class: 'path' }), alive];
}

const FORKS = { null: .34, instrumental: .54, rhythm: .68 }, OUTER = .8, INNER = .9;  // where each fork opens, 0 to 1

/** Draws the plant and returns the height of the root. `nodes` are {key, parent, y, level, hushed}, with a null `y` when the
 *  track is not in view; `growth(parent)` tells, 0 to 1, how far the branches that leave `parent` have grown. */
export function plant(canvas, nodes, growth) {
  const { width, height } = canvas.getBoundingClientRect();
  if (!nodes.length || !width) return 0;
  const branchesOf = (key) => nodes.filter((n) => n.parent === key);
  const heightOf = (n) => n.y ?? middle(branchesOf(n.key));
  const middle = (list) => list.reduce((sum, n) => sum + heightOf(n), 0) / list.length;
  const thickness = (level) => Math.min(11, Math.max(2.5, 13 + level / 4));
  const trunk = [width * FORKS.null, middle(branchesOf(null))];
  const parts = stem([0, trunk[1]], trunk, 13, 1);
  const branch = (key, fork, depth = 0) => {
    for (const n of branchesOf(key)) {
      const end = [width, n.y], grown = growth(key);
      if (!branchesOf(n.key).length) {
        parts.push(...stem(fork, end, depth ? 3 : thickness(n.level), grown, n.hushed));
        continue;
      }
      const next = [width * (FORKS[n.key] ?? (depth ? INNER : OUTER)), heightOf(n)];
      parts.push(...stem(fork, next, 8, grown, n.hushed));
      if (n.y !== null) parts.push(...stem(next, end, thickness(n.level), grown, n.hushed));
      branch(n.key, next, n.key in FORKS ? 0 : depth + 1);
    }
  };
  branch(null, trunk);
  canvas.setAttribute('viewBox', `0 0 ${width} ${height}`);
  canvas.replaceChildren(...parts);
  return trunk[1];
}
