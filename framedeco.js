// Украшения рамок аватара (SVG вокруг большой аватарки). back — за аватаркой, front — поверх.
// Координаты: холст 144×144, аватарка — круг r=50 в центре (72,72). В маленьких аватарках украшений нет.
(() => {
  const star = (cx, cy, r, fill, cls = '', delay = 0) => {
    let d = '';
    for (let i = 0; i < 10; i++) {
      const a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? r * .45 : r;
      d += (i ? 'L' : 'M') + (cx + Math.cos(a) * rr).toFixed(1) + ' ' + (cy + Math.sin(a) * rr).toFixed(1);
    }
    return `<path class="${cls}" style="animation-delay:${delay}s" d="${d}Z" fill="${fill}" stroke="#c76a00" stroke-width="${(r / 8).toFixed(1)}" stroke-linejoin="round"/>`;
  };
  const sparkle = (x, y, s, c, delay) =>
    `<path class="tw" style="animation-delay:${delay}s" d="M${x} ${y - s} Q${x} ${y} ${x + s} ${y} Q${x} ${y} ${x} ${y + s} Q${x} ${y} ${x - s} ${y} Q${x} ${y} ${x} ${y - s}Z" fill="${c}"/>`;

  // перья крыла: веер из перьев от точки крепления, три ряда (длинные маховые → короткие кроющие)
  function wing(side) {
    const sx = side < 0 ? 36 : 108, sy = 76, rows = [[54, 8, 'wf1', 148, 262], [40, 7, 'wf2', 156, 250], [25, 6, 'wf3', 166, 240]];
    let out = '';
    rows.forEach(([len, n, g, a0, a1]) => {
      for (let i = 0; i < n; i++) {
        const t = i / (n - 1), ang = (a0 + t * (a1 - a0)) * Math.PI / 180;
        const ux = Math.cos(ang) * (side < 0 ? 1 : -1), uy = Math.sin(ang);
        const L = len * (0.7 + 0.3 * Math.sin(t * Math.PI * .85 + .35)), w = len * .17;
        const tx = sx + ux * L, ty = sy + uy * L, nx = -uy, ny = ux;
        const f = (k, sgn) => [(sx + ux * L * k + nx * w * sgn).toFixed(1), (sy + uy * L * k + ny * w * sgn).toFixed(1)];
        const [ax, ay] = f(.55, 1), [bx, by] = f(.55, -1), [cx, cy] = f(.92, .6), [dx, dy] = f(.92, -.6);
        out += `<path d="M${sx} ${sy} C${ax} ${ay} ${cx} ${cy} ${tx.toFixed(1)} ${ty.toFixed(1)} C${dx} ${dy} ${bx} ${by} ${sx} ${sy}Z" fill="url(#${g})" stroke="#aeb9cf" stroke-width=".8"/>`;
        out += `<path d="M${sx} ${sy} L${(sx + ux * L * .85).toFixed(1)} ${(sy + uy * L * .85).toFixed(1)}" stroke="#c3cde0" stroke-width=".7" fill="none"/>`;
      }
    });
    return `<g class="${side < 0 ? 'wL' : 'wR'}">${out}</g>`;
  }

  // ухо кошки (левое); правое — зеркально
  const ear = `<path d="M24 50 C18 34 19 16 27 3 C40 9 52 17 63 29 C52 32 38 40 24 50Z" fill="url(#catfur)" stroke="#a86a3f" stroke-width="1.2" stroke-linejoin="round"/>
    <path d="M31 41 C28 30 29 19 33 11 C42 16 49 21 55 29 C46 31 38 35 31 41Z" fill="url(#catin)"/>
    <g stroke="#fff" stroke-linecap="round" fill="none" opacity=".7"><path d="M33 40 Q32 33 35 26" stroke-width="1.1"/><path d="M37 38 Q37 32 40 27" stroke-width=".9"/></g>
    <path d="M27 3 C29 8 30 12 30 16" stroke="#7a4524" stroke-width="1.4" fill="none" stroke-linecap="round" opacity=".55"/>`;

  const DEFS = `<defs>
    <linearGradient id="catfur" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffd7b0"/><stop offset=".55" stop-color="#f0a66d"/><stop offset="1" stop-color="#c97a45"/></linearGradient>
    <radialGradient id="catin" cx=".45" cy=".7" r=".8"><stop offset="0" stop-color="#ffc2cf"/><stop offset=".7" stop-color="#f48fa6"/><stop offset="1" stop-color="#d46f88"/></radialGradient>
    <linearGradient id="wf1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#dfe6f2"/></linearGradient>
    <linearGradient id="wf2" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#eef2f9"/></linearGradient>
    <linearGradient id="wf3" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fffdf5"/><stop offset="1" stop-color="#fff"/></linearGradient>
    <linearGradient id="halo" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#d9a400"/><stop offset=".35" stop-color="#fff3a8"/><stop offset=".6" stop-color="#ffd84d"/><stop offset="1" stop-color="#c99300"/></linearGradient>
    <filter id="glow" x="-50%" y="-200%" width="200%" height="500%"><feGaussianBlur stdDeviation="2.5"/></filter>
    <linearGradient id="cape" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#6d000c"/><stop offset=".25" stop-color="#c8121c"/><stop offset=".5" stop-color="#ff3a3a"/><stop offset=".75" stop-color="#c8121c"/><stop offset="1" stop-color="#6d000c"/></linearGradient>
    <linearGradient id="gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff3a8"/><stop offset=".5" stop-color="#ffc400"/><stop offset="1" stop-color="#b37800"/></linearGradient>
    <linearGradient id="bfA" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7fe0ff"/><stop offset="1" stop-color="#1f5bff"/></linearGradient>
    <linearGradient id="bfB" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffd1f0"/><stop offset="1" stop-color="#ff4fa3"/></linearGradient>
    <linearGradient id="bfC" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffe28a"/><stop offset="1" stop-color="#ff7a1a"/></linearGradient>
    <radialGradient id="moonred" cx=".3" cy=".5" r=".8"><stop offset="0" stop-color="#ff6b6b"/><stop offset=".5" stop-color="#e0102a"/><stop offset="1" stop-color="#6a000f"/></radialGradient>
    <radialGradient id="moonglow" cx=".5" cy=".5" r=".5"><stop offset=".7" stop-color="#ff0022" stop-opacity="0"/><stop offset=".85" stop-color="#ff0022" stop-opacity=".35"/><stop offset="1" stop-color="#ff0022" stop-opacity="0"/></radialGradient>
    <radialGradient id="cardglow" cx=".5" cy=".5" r=".5"><stop offset=".7" stop-color="#d14dff" stop-opacity="0"/><stop offset=".86" stop-color="#d14dff" stop-opacity=".4"/><stop offset="1" stop-color="#ff4fa3" stop-opacity="0"/></radialGradient>
    <linearGradient id="bowg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff5a5f"/><stop offset="1" stop-color="#a50e1c"/></linearGradient>
    <linearGradient id="ivory" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset=".6" stop-color="#efe8d8"/><stop offset="1" stop-color="#cbbf9f"/></linearGradient>
  </defs>`;

  const capeA = 'M26 86 C20 108 12 128 4 146 Q22 140 40 147 Q56 138 72 147 Q88 138 104 147 Q122 140 140 146 C132 128 124 108 118 86 Z';
  const capeB = 'M26 86 C18 108 8 126 1 142 Q20 148 40 141 Q56 149 72 141 Q88 149 104 141 Q124 148 143 142 C136 126 126 108 118 86 Z';

  // орбиты звёзд: [радиус, кол-во, размер, скорость]
  const starBelt = (r, n, size, cls, off) => {
    let s = '';
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2 + off, x = 72 + Math.cos(a) * r, y = 72 + Math.sin(a) * r;
      const sz = size * (i % 3 === 0 ? 1.25 : i % 3 === 1 ? .8 : 1);
      s += star(+x.toFixed(1), +y.toFixed(1), sz, i % 2 ? '#ffe680' : '#ffc61a', 'st', (i * .37) % 1.6);
    }
    return `<g class="${cls}">${s}</g>`;
  };



  // бабочка: x,y — центр, s — масштаб, c — [светлый, тёмный] цвета крыльев
  const butterfly = (x, y, s, c, cls, delay) => `<g transform="translate(${x} ${y}) scale(${s})"><g class="bfly ${cls}" style="animation-delay:${delay}s">
    <g class="wingL"><path d="M0 0 C-4 -12 -16 -14 -15 -4 C-14 2 -6 2 0 0Z" fill="url(#${c})" stroke="#1d1d2b" stroke-width=".8"/><path d="M0 1 C-3 8 -11 10 -11 4 C-11 1 -5 0 0 1Z" fill="url(#${c})" stroke="#1d1d2b" stroke-width=".8"/>
      <circle cx="-10" cy="-6" r="1.6" fill="#fff" opacity=".8"/></g>
    <g class="wingR"><path d="M0 0 C4 -12 16 -14 15 -4 C14 2 6 2 0 0Z" fill="url(#${c})" stroke="#1d1d2b" stroke-width=".8"/><path d="M0 1 C3 8 11 10 11 4 C11 1 5 0 0 1Z" fill="url(#${c})" stroke="#1d1d2b" stroke-width=".8"/>
      <circle cx="10" cy="-6" r="1.6" fill="#fff" opacity=".8"/></g>
    <ellipse cx="0" cy="1" rx="1.3" ry="6" fill="#1d1d2b"/><path d="M-.5 -5 Q-3 -10 -5 -11 M.5 -5 Q3 -10 5 -11" stroke="#1d1d2b" stroke-width=".7" fill="none"/></g></g>`;
  // игральная карта (по центру 0,0)
  const card = (suit, col, rank) => `<rect x="-8" y="-11" width="16" height="22" rx="2.5" fill="#fff" stroke="#c9b6ff" stroke-width="1"/>
    <rect x="-6.5" y="-9.5" width="13" height="19" rx="1.5" fill="none" stroke="${col}" stroke-width=".5" opacity=".5"/>
    <text x="-5" y="-4" font-size="5.5" font-weight="800" fill="${col}" font-family="Arial, sans-serif">${rank}</text>
    <text x="0" y="6" text-anchor="middle" font-size="11" fill="${col}" font-family="Arial, sans-serif">${suit}</text>`;
  // новогодний венок: хвоя, ягоды, мигающая гирлянда, бант, снег сверху (детерминированный «случай» — одинаково у всех)
  function wreath() {
    let seed = 7; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const G = ['#174f2c', '#1f6b3a', '#2e8b4e', '#3a9d5d', '#0f3d22'];
    let n = '';
    for (let i = 0; i < 150; i++) {
      const a = i / 150 * Math.PI * 2 + rnd() * .05, r = 51 + rnd() * 10, x = 72 + Math.cos(a) * r, y = 72 + Math.sin(a) * r;
      const d = a + Math.PI / 2 + (rnd() - .5) * 1.6, L = 5 + rnd() * 4;
      n += `<path d="M${(x - Math.cos(d) * L / 2).toFixed(1)} ${(y - Math.sin(d) * L / 2).toFixed(1)} L${(x + Math.cos(d) * L / 2).toFixed(1)} ${(y + Math.sin(d) * L / 2).toFixed(1)}" stroke="${G[i % 5]}" stroke-width="${(1.8 + rnd()).toFixed(1)}" stroke-linecap="round"/>`;
    }
    let b = '';
    [20, 55, 95, 140, 200, 235, 300, 335].forEach(deg => {
      const a = deg * Math.PI / 180, x = 72 + Math.cos(a) * 58, y = 72 + Math.sin(a) * 58;
      [[0, 0], [3.4, 1.6], [.8, 3.6]].forEach(([dx, dy]) => {
        b += `<circle cx="${(x + dx).toFixed(1)}" cy="${(y + dy).toFixed(1)}" r="2.4" fill="#d7263d" stroke="#8e1020" stroke-width=".5"/><circle cx="${(x + dx - .7).toFixed(1)}" cy="${(y + dy - .7).toFixed(1)}" r=".7" fill="#fff" opacity=".8"/>`;
      });
    });
    let l = '';
    const LC = ['#ffd84d', '#ff4d6d', '#4dc3ff', '#7dff8a'];
    for (let i = 0; i < 16; i++) {
      const a = (i / 16) * Math.PI * 2 + .2, x = 72 + Math.cos(a) * 54, y = 72 + Math.sin(a) * 54;
      l += `<circle class="bulb" style="animation-delay:${(i % 4) * .35}s" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.3" fill="${LC[i % 4]}"/>`;
    }
    const snow = '<g fill="#fff" opacity=".92"><ellipse cx="60" cy="15" rx="9" ry="3.2"/><ellipse cx="78" cy="14" rx="8" ry="3"/><ellipse cx="44" cy="21" rx="6" ry="2.5" transform="rotate(-25 44 21)"/><ellipse cx="96" cy="19" rx="6" ry="2.4" transform="rotate(22 96 19)"/></g>';
    const bow = `<g class="bow"><path d="M72 122 C60 110 46 112 48 122 C50 132 62 128 72 122Z" fill="url(#bowg)" stroke="#7a0a16" stroke-width="1.2"/>
      <path d="M72 122 C84 110 98 112 96 122 C94 132 82 128 72 122Z" fill="url(#bowg)" stroke="#7a0a16" stroke-width="1.2"/>
      <path d="M69 124 L60 142 L66 139 L69 144 L72 126Z M75 124 L84 142 L78 139 L75 144 L72 126Z" fill="#c8121c" stroke="#7a0a16" stroke-width="1"/>
      <ellipse cx="72" cy="122.5" rx="4.5" ry="5" fill="#e62429" stroke="#7a0a16" stroke-width="1.2"/></g>`;
    return `<g>${n}</g>${snow}<g>${b}</g><g>${l}</g>${bow}`;
  }
  window.FRAME_DECO = {
    wreath: { front: wreath() },
    butterfly: {
      front: butterfly(24, 30, 1.15, 'bfA', 'f1', 0) + butterfly(124, 62, .9, 'bfB', 'f2', .4) + butterfly(30, 122, .75, 'bfC', 'f3', .8),
    },
    moon: {
      back: `<circle cx="72" cy="72" r="66" fill="url(#moonglow)"/>`,
      front: `<g class="moon"><path d="M72 6 A66 66 0 1 0 72 138 A60 60 0 0 1 72 6Z" fill="url(#moonred)" stroke="#2a0005" stroke-width="1.2"/>
        <g fill="#5a0010" opacity=".55"><circle cx="16" cy="64" r="3"/><circle cx="22" cy="96" r="4.5"/><circle cx="34" cy="28" r="2.5"/><circle cx="12" cy="84" r="1.8"/><circle cx="40" cy="124" r="2.8"/></g>
        <path d="M60 10 Q30 20 18 50" stroke="#ffb0b0" stroke-width="1.6" fill="none" opacity=".55" stroke-linecap="round"/></g>
        <g class="drip" fill="#9c0015"><path d="M30 118 q2 6 0 10 q-2 -4 0 -10Z"/><path d="M14 92 q2 5 0 8 q-2 -3 0 -8Z"/></g>`,
    },
    cards: {
      back: `<circle cx="72" cy="72" r="64" fill="url(#cardglow)"/>`,
      front: `<g class="corbit">${[['♠', '#1d1d2b', 'A', 0], ['♥', '#e0245e', 'K', 90], ['♦', '#e0245e', 'Q', 180], ['♣', '#1d1d2b', 'J', 270]].map(([su, c, r, a]) =>
        `<g transform="rotate(${a} 72 72) translate(72 8)"><g class="cwob" style="animation-delay:${a / 200}s" transform="rotate(${18 - a / 10})">${card(su, c, r)}</g></g>`).join('')}</g>`,
    },
    angry: {
      front: `<g class="vein"><g fill="none" stroke="#ff2a3d" stroke-width="5" stroke-linecap="round">
          <path d="M108 14 Q112 22 120 24"/><path d="M128 14 Q124 22 126 30"/><path d="M106 40 Q114 36 118 30"/><path d="M136 36 Q128 34 126 30"/></g>
          <g fill="none" stroke="#8a0010" stroke-width="1.2" stroke-linecap="round" opacity=".6">
          <path d="M108 14 Q112 22 120 24"/><path d="M128 14 Q124 22 126 30"/><path d="M106 40 Q114 36 118 30"/><path d="M136 36 Q128 34 126 30"/></g></g>
        <g class="rage" fill="none" stroke="#ff4d4d" stroke-linecap="round"><path d="M14 46 A62 62 0 0 0 20 112" stroke-width="2.5"/><path d="M6 56 A70 70 0 0 0 12 104" stroke-width="1.6" opacity=".7"/></g>`,
    },
    defs: DEFS,
    chess: {
      front: `<g class="king"><rect x="61" y="27" width="22" height="5" rx="1.5" fill="#15151a" stroke="#f3efe6" stroke-width="1.5"/>
        <path d="M63 27 L60 14 L67 19 L72 11 L77 19 L84 14 L81 27Z" fill="#15151a" stroke="#f3efe6" stroke-width="1.5" stroke-linejoin="round"/>
        <path d="M72 2 v9 M68 5.5 h8" stroke="#f3efe6" stroke-width="2.6" stroke-linecap="round"/><path d="M72 2 v9 M68 5.5 h8" stroke="#15151a" stroke-width="1.1" stroke-linecap="round"/></g>
        <g class="knight"><g transform="translate(102 98)">
          <rect x="2" y="36" width="34" height="6" rx="2.5" fill="url(#ivory)" stroke="#15151a" stroke-width="1.8"/>
          <path d="M6 36 Q5 31 9 30 H31 Q35 31 34 36Z" fill="url(#ivory)" stroke="#15151a" stroke-width="1.8" stroke-linejoin="round"/>
          <path d="M10 30 C8 25 9 21 13 18 C10 18 6 17 3 15 C1 13 1 11 3 9 C6 7 9 5 12 3 L14 -2 L17 2 C21 1 26 3 29 7 C33 12 35 19 33 30Z" fill="url(#ivory)" stroke="#15151a" stroke-width="1.8" stroke-linejoin="round"/>
          <path d="M28 8 C30 13 31 20 30 28 M24 5 C27 10 28 16 27 22" stroke="#9c8f70" stroke-width="1.2" fill="none" stroke-linecap="round"/>
          <circle cx="12" cy="8" r="1.4" fill="#15151a"/><path d="M4 12.5 q1.5 .8 3 0" stroke="#15151a" stroke-width="1" fill="none" stroke-linecap="round"/>
        </g></g>`,
    },
    plane: {
      front: `<g class="orbit"><path d="M72 9 A63 63 0 0 0 20 36" fill="none" stroke="#7fd4ff" stroke-width="2" stroke-dasharray="2 5" stroke-linecap="round" opacity=".75"/>
        <g transform="translate(72 9)"><path d="M-12 -9 L13 0 L-12 9 L-7 0Z" fill="#fff"/><path d="M-12 9 L-7 0 L13 0Z" fill="#cfeeff"/><path d="M-7 0 L-4 7 L-1 2Z" fill="#9ad8f7"/></g></g>`,
    },
    comic: {
      front: `<g class="lines" stroke="#111" stroke-width="2.5" stroke-linecap="round"><path d="M14 40 l-9-5 M10 72 h-9 M14 104 l-9 5 M130 104 l9 5 M134 72 h9"/></g>
        <g class="bam"><path d="M118 4 l5 11 l12-5 l-4 12 l12 3 l-11 7 l7 10 l-13-1 l-1 12 l-8-9 l-8 9 l-1-12 l-13 1 l7-10 l-11-7 l12-3 l-4-12 l12 5z" fill="#ffd400" stroke="#111" stroke-width="2.5" stroke-linejoin="round"/>
        <text x="118" y="31" text-anchor="middle" font-size="11" font-weight="900" font-family="Impact, 'Arial Black', sans-serif" fill="#e62429" stroke="#111" stroke-width=".6">БАМ!</text></g>`,
    },
    pixel: {
      front: (() => {
        let s = ''; const N = 28;
        for (let i = 0; i < N; i++) {
          const a = i / N * Math.PI * 2, x = 72 + Math.cos(a) * 52.5, y = 72 + Math.sin(a) * 52.5;
          s += `<rect class="px" x="${(x - 4.5).toFixed(1)}" y="${(y - 4.5).toFixed(1)}" width="9" height="9" fill="${['#3ddc84', '#3aa0ff', '#ffd400', '#ff3b6b'][i % 4]}" style="animation-delay:${(i % 4) * .3}s"/>`;
        }
        let h = '<g class="heart">';
        ['01100110', '11111111', '11111111', '01111110', '00111100', '00011000'].forEach((r, y) => [...r].forEach((b, x) => { if (b === '1') h += `<rect x="${60 + x * 3}" y="${2 + y * 3}" width="3" height="3" fill="#ff3b6b"/>`; }));
        return s + h + '</g>';
      })(),
    },
    stars: {
      front: starBelt(62, 7, 5.5, 'belt1', 0) + starBelt(57, 5, 3.6, 'belt2', .45)
        + sparkle(12, 20, 4, '#fff6c8', 0) + sparkle(134, 30, 3, '#fff', .6) + sparkle(128, 128, 4, '#fff6c8', 1.1) + sparkle(10, 118, 3, '#fff', .3),
    },
    glitch: {
      front: `<g class="bars"><rect x="8" y="46" width="40" height="4" fill="#00f0ff"/><rect x="96" y="88" width="44" height="3" fill="#ff2bd6"/><rect x="20" y="100" width="26" height="2" fill="#fff"/></g>`,
    },
    cat: {
      front: `<g class="earL">${ear}</g><g transform="translate(144 0) scale(-1 1)"><g class="earR">${ear}</g></g>`,
    },
    angel: {
      back: wing(-1) + wing(1),
      front: `<g class="halo"><ellipse cx="72" cy="11" rx="24" ry="6.5" fill="none" stroke="#ffe680" stroke-width="7" opacity=".55" filter="url(#glow)"/>
        <ellipse cx="72" cy="11" rx="24" ry="6.5" fill="none" stroke="url(#halo)" stroke-width="4.5"/>
        <ellipse cx="72" cy="10" rx="22" ry="5.2" fill="none" stroke="#fffbe0" stroke-width="1" opacity=".9"/></g>`,
    },
    hero: {
      back: `<path fill="url(#cape)" stroke="#5a000a" stroke-width="1.5" stroke-linejoin="round" d="${capeA}"><animate attributeName="d" dur="1.8s" repeatCount="indefinite" values="${capeA};${capeB};${capeA}" calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"/></path>
        <g stroke="#4a0008" stroke-width="1.4" fill="none" opacity=".45" stroke-linecap="round"><path d="M40 112 Q34 128 28 144"/><path d="M58 118 Q56 132 54 145"/><path d="M86 118 Q88 132 90 145"/><path d="M104 112 Q110 128 116 144"/></g>`,
      front: `<circle cx="26" cy="86" r="5.5" fill="url(#gold)" stroke="#7a4b00" stroke-width="1.2"/><circle cx="118" cy="86" r="5.5" fill="url(#gold)" stroke="#7a4b00" stroke-width="1.2"/>
        <g class="emblem"><path d="M59 111 H85 V119 C85 128 79 134 72 137 C65 134 59 128 59 119Z" fill="url(#gold)" stroke="#5a000a" stroke-width="2" stroke-linejoin="round"/>
        <path d="M75 114 L66 125 H71.5 L68.5 134 L78 121.5 H72.5Z" fill="#e62429" stroke="#5a000a" stroke-width="1" stroke-linejoin="round"/></g>`,
    },
  };
  // ---- украшения-картинки (нарисованы нейросетью: Qwen-Image / FLUX, фон вырезан) ----
  const im = (n, x, y, w, extra = '') => `<image href="img/deco/${n}.webp?v=3" x="${x}" y="${y}" width="${w}" height="${w}" preserveAspectRatio="xMidYMid meet" ${extra}/>`;
  const mir = inner => `<g transform="translate(144 0) scale(-1 1)">${inner}</g>`;
  const starsImg = (r, n, size, cls, off) => {
    let o = '';
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2 + off, x = 72 + Math.cos(a) * r, y = 72 + Math.sin(a) * r, w = size * (i % 3 === 0 ? 1.3 : i % 3 === 1 ? .8 : 1);
      o += `<g class="st" style="animation-delay:${((i * .37) % 1.6).toFixed(2)}s">${im('star', (x - w / 2).toFixed(1), (y - w / 2).toFixed(1), w.toFixed(1))}</g>`;
    }
    return `<g class="${cls}">${o}</g>`;
  };
  Object.assign(window.FRAME_DECO, {
    cat: { back: `<g transform="rotate(-4 40 40)"><g class="earL">${im('ear1', 22, -6, 48)}</g></g>${mir(`<g transform="rotate(-4 40 40)"><g class="earR">${im('ear1', 22, -6, 48)}</g></g>`)}` },
    angel: {
      back: `<g class="wL">${im('wing', -22, 28, 70)}</g>${mir(`<g class="wL">${im('wing', -22, 28, 70)}</g>`)}`,
      front: window.FRAME_DECO.angel.front,
    },
    hero: {
      back: `<g class="capei">${im('cape', 18, 66, 108)}</g>`,
      front: `<g class="emblem">${im('emblem', 58, 106, 28)}</g>`,
    },
    wreath: { back: `<g class="wr">${im('wreath', 4, 6, 136)}</g>` }, // за аватаркой: ветки и бант выглядывают по краю
    chess: { front: `<g class="king">${im('wcrown', 55, -6, 34)}</g><g class="knight">${im('knight', 102, 98, 34)}</g>` },
    plane: { front: `<g class="orbit"><path d="M72 9 A63 63 0 0 0 20 36" fill="none" stroke="#bfe6ff" stroke-width="2" stroke-dasharray="2 5" stroke-linecap="round" opacity=".7"/>${im('plane', 60, -4, 28)}</g>` },
    stars: { front: starsImg(63, 7, 13, 'belt1', 0) + starsImg(57, 5, 8, 'belt2', .45) },
    butterfly: { front: [['bfblue', 4, 6, 40, 0], ['bfpink', 106, 44, 32, .4], ['bforange', 10, 104, 30, .8]].map(([n, x, y, w, d]) =>
      `<g class="bfly" style="animation-delay:${d}s"><g class="flap" style="animation-delay:${d}s">${im(n, x, y, w)}</g></g>`).join('') },
    cards: { back: window.FRAME_DECO.cards.back, front: `<g class="corbit">${[['cardace', 0], ['cardking', 90], ['cardace', 180], ['cardking', 270]].map(([n, a]) =>
      `<g transform="rotate(${a} 72 72)"><g class="cwob" style="animation-delay:${a / 200}s">${im(n, 61, -2, 22)}</g></g>`).join('')}</g>` },
    angry: { front: `<g class="vein">${im('anger', 100, 4, 42)}</g><g class="rage" fill="none" stroke="#ff4d4d" stroke-linecap="round"><path d="M14 46 A62 62 0 0 0 20 112" stroke-width="2.5"/><path d="M6 56 A70 70 0 0 0 12 104" stroke-width="1.6" opacity=".7"/></g>` },
    // «Туман» — рамка организатора: настоящий дым (FLUX) двумя слоями, крутятся навстречу
    fog: { back: `<g class="fog1">${im('fogring', -10, -10, 164)}</g>`, front: `<g class="fog2">${im('fogring', -4, -4, 152)}</g>` },
    moon: { back: `<g class="moon">${im('moonfull', 6, 6, 132)}</g>` }, // затмение: луна ровно за аватаркой, светится кольцом
    comic: { front: `<g class="lines" stroke="#111" stroke-width="2.5" stroke-linecap="round"><path d="M14 40 l-9-5 M10 72 h-9 M14 104 l-9 5 M130 104 l9 5"/></g><g class="bam">${im('bam', 96, 0, 44)}</g>` },
  });

  // разметка украшения для рамки id (или '')
  window.frameDecoHTML = id => {
    const d = window.FRAME_DECO[id];
    if (!d) return '';
    return (d.back ? `<svg class="deco back" viewBox="0 0 144 144" aria-hidden="true">${DEFS}${d.back}</svg>` : '')
      + (d.front ? `<svg class="deco" viewBox="0 0 144 144" aria-hidden="true">${d.back ? '' : DEFS}${d.front}</svg>` : '');
  };
})();
