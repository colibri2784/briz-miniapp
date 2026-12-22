// Иконки жизней («сердечки» в Бомбе): свои глянцевые SVG вместо эмодзи. id — как в магазине (SHOP.hearts).
(() => {
  const HEART = 'M16 28.5C6.5 21.8 2 16 2 10.4 2 5.8 5.4 2.6 9.6 2.6c2.9 0 5.1 1.7 6.4 3.9 1.3-2.2 3.5-3.9 6.4-3.9 4.2 0 7.6 3.2 7.6 7.8 0 5.6-4.5 11.4-14 18.1z';
  const HC = {
    red: ['#ff9aa8', '#ff2d55', '#a8002a'], orange: ['#ffcf9a', '#ff8a1f', '#b84d00'], yellow: ['#fff6b0', '#ffd21f', '#b88a00'],
    green: ['#c4ffb0', '#2fd35a', '#0b7a2e'], blue: ['#b5e2ff', '#2f8cff', '#0f3fa8'], purple: ['#e8c4ff', '#a64dff', '#5a12a8'],
  };
  const shine = '<ellipse cx="9.5" cy="8.6" rx="4.2" ry="2.4" fill="#fff" opacity=".75" transform="rotate(-30 9.5 8.6)"/><circle cx="14.2" cy="6.8" r="1" fill="#fff" opacity=".8"/>';
  const rg = (id, c) => `<radialGradient id="${id}" cx=".32" cy=".28" r=".85"><stop offset="0" stop-color="${c[0]}"/><stop offset=".55" stop-color="${c[1]}"/><stop offset="1" stop-color="${c[2]}"/></radialGradient>`;
  const ART = {};
  for (const [k, c] of Object.entries(HC))
    ART[k] = `<defs>${rg('lh-' + k, c)}</defs><path d="${HEART}" fill="url(#lh-${k})" stroke="${c[2]}" stroke-width="1.2"/>${shine}`;
  ART.star = `<defs>${rg('lh-star', ['#fffbd0', '#ffcc1a', '#c27a00'])}</defs>
    <path d="M16 2.5l3.9 8.3 9 1.1-6.6 6.2 1.7 9-8-4.5-8 4.5 1.7-9-6.6-6.2 9-1.1z" fill="url(#lh-star)" stroke="#a66300" stroke-width="1.2" stroke-linejoin="round"/>
    <path d="M12.6 9.6l2-4.4" stroke="#fff" stroke-width="2" stroke-linecap="round" opacity=".8"/>`;
  ART.bolt = `<defs><linearGradient id="lh-bolt" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff7a8"/><stop offset=".5" stop-color="#ffd000"/><stop offset="1" stop-color="#ff7a00"/></linearGradient></defs>
    <path d="M19.5 1.8 6.5 17.6h8l-3 12.6 14-17.3h-8.3z" fill="url(#lh-bolt)" stroke="#b35400" stroke-width="1.2" stroke-linejoin="round"/>
    <path d="M17.2 5.6l-6 7.6" stroke="#fff" stroke-width="1.6" stroke-linecap="round" opacity=".8"/>`;
  ART.pizza = `<path d="M3 6.5C11 2.5 21 2.5 29 6.5L16.5 29.5z" fill="#ffd25a" stroke="#c27a1a" stroke-width="1.2" stroke-linejoin="round"/>
    <path d="M3 6.5C11 2.5 21 2.5 29 6.5l-1.6 3C20.5 6 11.5 6 4.6 9.5z" fill="#e8963a" stroke="#a65a12" stroke-width="1"/>
    <circle cx="12" cy="12.5" r="2.6" fill="#e0353b"/><circle cx="20" cy="13" r="2.3" fill="#e0353b"/><circle cx="16.2" cy="20" r="2.2" fill="#e0353b"/>
    <path d="M23 9.6q-.6 3 .8 4.6" stroke="#fff3c0" stroke-width="1.2" fill="none" stroke-linecap="round"/>`;
  ART.flower = `<defs>${rg('lh-fl', ['#fff0f6', '#ff9fcb', '#e0558f'])}</defs><g fill="url(#lh-fl)" stroke="#c9457c" stroke-width=".9">
    ${[0, 72, 144, 216, 288].map(a => `<ellipse cx="16" cy="8.6" rx="5.4" ry="7" transform="rotate(${a} 16 16)"/>`).join('')}</g>
    <circle cx="16" cy="16" r="4" fill="#ffd34d" stroke="#d49a00" stroke-width=".9"/><circle cx="14.8" cy="14.8" r="1.2" fill="#fff" opacity=".8"/>`;
  ART.cat = `<defs>${rg('lh-cat', ['#ffe0b8', '#ffad5c', '#c76a1c'])}</defs>
    <path d="M4.5 13 5 2.8l7 5.4h8l7-5.4.5 10.2c1.6 2 2.5 4.4 2.5 7 0 5.8-6.3 9.5-14 9.5S2 25.8 2 20c0-2.6.9-5 2.5-7z" fill="url(#lh-cat)" stroke="#a65414" stroke-width="1.2" stroke-linejoin="round"/>
    <path d="M7 6.5l.3 4 3-2.3zM25 6.5l-.3 4-3-2.3z" fill="#ff9fb5"/>
    <ellipse cx="11" cy="18" rx="1.8" ry="2.4" fill="#2b1a10"/><ellipse cx="21" cy="18" rx="1.8" ry="2.4" fill="#2b1a10"/>
    <circle cx="11.6" cy="17.2" r=".7" fill="#fff"/><circle cx="21.6" cy="17.2" r=".7" fill="#fff"/>
    <path d="M14.8 21.6h2.4l-1.2 1.4z" fill="#ff6f91"/><path d="M16 23v1.2q-1.6 1.4-3 0M16 24.2q1.6 1.4 3 0" stroke="#7a3a10" stroke-width=".9" fill="none" stroke-linecap="round"/>`;
  ART.gem = `<path d="M8 4h16l6 8-14 17L2 12z" fill="#5ec8ff" stroke="#1a6fb8" stroke-width="1.2" stroke-linejoin="round"/>
    <path d="M2 12h28M8 4l4 8 4-8 4 8 4-8M12 12l4 17 4-17" stroke="#1a6fb8" stroke-width=".9" fill="none" stroke-linejoin="round"/>
    <path d="M8 4h8l-4 8H2z" fill="#c9f0ff"/><path d="M16 4h8l6 8H20z" fill="#8edbff"/><path d="M12 12h8l-4 17z" fill="#b5e9ff" opacity=".8"/>
    <path class="glint" d="M24 2l.9 2.1 2.1.9-2.1.9L24 8l-.9-2.1L21 5l2.1-.9z" fill="#fff"/>`;
  ART.fire = `<defs><linearGradient id="lh-fire" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#ff2a00"/><stop offset=".6" stop-color="#ff8a00"/><stop offset="1" stop-color="#ffd000"/></linearGradient></defs>
    <path class="flo" d="M16 30c-6.6 0-11-4.2-11-10 0-5 3.4-8 5-12 .6 3 2.4 4.4 3.6 4.6C13.4 8 15.8 4.4 19.6 2c-.6 4.4 1.8 7 3.6 9.4 1.8 2.4 3.8 4.8 3.8 8.6 0 5.8-4.4 10-11 10z" fill="url(#lh-fire)" stroke="#b31a00" stroke-width="1.1" stroke-linejoin="round"/>
    <path class="fli" d="M16 28c-3.2 0-5.4-2-5.4-4.8 0-2.8 2.2-4.2 3-6.8 1 1.6 2 2.2 2.8 2.2.4-1.8 1.4-3.4 3-4.4-.2 2.6.8 4 1.6 5.2.8 1.2 1.4 2.4 1.4 3.8 0 2.8-2.2 4.8-6.4 4.8z" fill="#fff3a0"/>`;
  ART.crown = `<defs><linearGradient id="lh-crown" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff3a8"/><stop offset=".5" stop-color="#ffc400"/><stop offset="1" stop-color="#b37800"/></linearGradient></defs>
    <path d="M3.5 24 2 8.5l7.6 6.6L16 4.5l6.4 10.6L30 8.5 28.5 24z" fill="url(#lh-crown)" stroke="#8a5a00" stroke-width="1.2" stroke-linejoin="round"/>
    <rect x="3.5" y="23.5" width="25" height="4.5" rx="1.5" fill="url(#lh-crown)" stroke="#8a5a00" stroke-width="1.2"/>
    <circle cx="16" cy="18" r="2.3" fill="#e0245e" stroke="#7a0a2a" stroke-width=".8"/><circle cx="9" cy="19.5" r="1.6" fill="#2f8cff"/><circle cx="23" cy="19.5" r="1.6" fill="#2fd35a"/>
    <circle cx="2" cy="8.5" r="1.8" fill="#ffd84d"/><circle cx="16" cy="4.5" r="1.8" fill="#ffd84d"/><circle cx="30" cy="8.5" r="1.8" fill="#ffd84d"/>`;
  // ---- новые «живые» жизни: у каждой своя анимация и своя потеря ----
  ART.balloon = `<defs>${rg('lh-bal', ['#ff9aa8', '#ff2d55', '#a8002a'])}</defs><g class="bob">
    <path class="str" d="M16 26.6c-1.8 1.6 1.8 2.6 0 4.8" stroke="#d6dcef" stroke-width="1.1" fill="none" stroke-linecap="round"/>
    <path d="M16 2.6c-6 0-10 4.6-10 10.3 0 6 4.6 10.5 10 11.5 5.4-1 10-5.5 10-11.5 0-5.7-4-10.3-10-10.3z" fill="url(#lh-bal)" stroke="#a8002a" stroke-width="1.1"/>
    <path d="M14.4 24.2h3.2l-1.6 2.4z" fill="#c8102e"/><ellipse cx="11.6" cy="9" rx="2.6" ry="3.8" fill="#fff" opacity=".6" transform="rotate(25 11.6 9)"/></g>`;
  ART.battery = `<rect x="2.5" y="8.5" width="24" height="15" rx="3.5" fill="#132018" stroke="#b9f5cb" stroke-width="1.4"/><rect x="26.6" y="12.6" width="3.2" height="6.8" rx="1.2" fill="#b9f5cb"/>
    ${[0, 1, 2, 3].map(i => `<rect class="bar" style="animation-delay:${i * .25}s" x="${5 + i * 5.2}" y="11" width="4.2" height="10" rx="1.2" fill="#3dff7a"/>`).join('')}
    <path d="M16.6 9.6 11.8 17h3.6l-1.4 5.4 5-7.6h-3.6z" fill="#fff" stroke="#0b5a26" stroke-width=".7" stroke-linejoin="round"/>`;
  ART.potion = `<defs><linearGradient id="lh-pot" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff7ae0"/><stop offset="1" stop-color="#9b1fff"/></linearGradient></defs>
    <rect x="12.6" y="1.6" width="6.8" height="4" rx="1.4" fill="#b07a4a" stroke="#6e4220" stroke-width=".8"/>
    <path d="M13.4 5.4h5.2v6.2c4.4 1.4 7.4 5 7.4 9.4 0 5.6-4.6 9.4-10 9.4S6 26.6 6 21c0-4.4 3-8 7.4-9.4z" fill="rgb(220 240 255 / .18)" stroke="#d8ecff" stroke-width="1.2"/>
    <path class="liq" d="M7.4 20c2.2-1.6 4.4 1 6.6 0s4.4-1.6 6.6 0 3 .6 4 0c.2 6-4.2 9.4-8.6 9.4S7.2 26 7.4 20z" fill="url(#lh-pot)"/>
    <circle class="bub" cx="13" cy="25" r="1.3" fill="#ffd1f5"/><circle class="bub" style="animation-delay:.6s" cx="18.5" cy="26" r="1" fill="#ffd1f5"/><circle class="bub" style="animation-delay:1.1s" cx="16" cy="24" r=".8" fill="#fff"/>
    <path d="M9.6 17.6q1-2.6 3.4-3.6" stroke="#fff" stroke-width="1.2" fill="none" opacity=".7" stroke-linecap="round"/>`;
  ART.bomb = `<defs>${rg('lh-bmb', ['#7a8396', '#2a2f3d', '#07080c'])}</defs>
    <path d="M19.5 9.6c1.4-3.2 3.6-4.6 6-4.2" stroke="#c49a5a" stroke-width="1.6" fill="none" stroke-linecap="round"/>
    <rect x="15.6" y="8.2" width="6" height="4.4" rx="1.2" transform="rotate(35 18.6 10.4)" fill="#3a4050" stroke="#07080c" stroke-width=".8"/>
    <circle cx="14.5" cy="19.5" r="10" fill="url(#lh-bmb)" stroke="#07080c" stroke-width="1"/><ellipse cx="10.6" cy="15" rx="3" ry="1.8" fill="#fff" opacity=".45" transform="rotate(-35 10.6 15)"/>
    <g class="spark"><path d="M26 2l1 2.6 2.6 1-2.6 1L26 9.2l-1-2.6-2.6-1 2.6-1z" fill="#ffd84d"/><circle cx="26" cy="5.6" r="1.3" fill="#fff"/></g>`;
  ART.ghost = `<g class="float"><path d="M6 28.4V14C6 8 10.5 3.4 16 3.4S26 8 26 14v14.4l-3.4-2.6-3.2 2.6-3.4-2.6-3.4 2.6-3.2-2.6z" fill="#f4f6ff" stroke="#aab4d6" stroke-width="1.2" stroke-linejoin="round"/>
    <g class="eyes"><ellipse cx="12.4" cy="14" rx="1.9" ry="2.6" fill="#232a44"/><ellipse cx="19.6" cy="14" rx="1.9" ry="2.6" fill="#232a44"/></g>
    <ellipse cx="10" cy="18.4" rx="1.8" ry="1" fill="#ffb3c8"/><ellipse cx="22" cy="18.4" rx="1.8" ry="1" fill="#ffb3c8"/><path d="M14.4 19q1.6 1.4 3.2 0" stroke="#232a44" stroke-width="1" fill="none" stroke-linecap="round"/></g>`;
  ART.mushroom = `<defs>${rg('lh-msh', ['#ff9a8a', '#ff3b30', '#a3100a'])}</defs><g class="squash">
    <rect x="10" y="15" width="12" height="14" rx="5" fill="#fff1dc" stroke="#c9a77a" stroke-width="1"/>
    <ellipse cx="13.8" cy="21.4" rx="1.1" ry="1.8" fill="#3a2414"/><ellipse cx="18.2" cy="21.4" rx="1.1" ry="1.8" fill="#3a2414"/>
    <path d="M2.6 17.4C2.6 9.4 8.6 3.4 16 3.4s13.4 6 13.4 14c0 1.4-1.2 1.8-2.4 1.6-3.6-.8-7.2-1.2-11-1.2s-7.4.4-11 1.2c-1.2.2-2.4-.2-2.4-1.6z" fill="url(#lh-msh)" stroke="#8a0c06" stroke-width="1.1"/>
    <circle cx="9.6" cy="11" r="2.6" fill="#fff"/><circle cx="19" cy="7.6" r="2.2" fill="#fff"/><circle cx="23.6" cy="13" r="1.8" fill="#fff"/><circle cx="15.4" cy="13.6" r="1.4" fill="#fff"/></g>`;
  ART.slime = `<defs><radialGradient id="lh-sl" cx=".35" cy=".3" r=".9"><stop offset="0" stop-color="#d4ffb0"/><stop offset=".6" stop-color="#5be35b"/><stop offset="1" stop-color="#1e8f3a"/></radialGradient></defs>
    <g class="wob"><path d="M3.4 26.4c0-9 5.4-17.6 12.6-17.6s12.6 8.6 12.6 17.6c0 1.8-1.4 2.8-3 2.8H6.4c-1.6 0-3-1-3-2.8z" fill="url(#lh-sl)" stroke="#167a30" stroke-width="1.1" opacity=".95"/>
    <ellipse cx="10.4" cy="14.6" rx="2.4" ry="1.4" fill="#fff" opacity=".7" transform="rotate(-30 10.4 14.6)"/>
    <circle cx="12.6" cy="20" r="1.6" fill="#0d2a14"/><circle cx="19.4" cy="20" r="1.6" fill="#0d2a14"/><circle cx="13.1" cy="19.5" r=".5" fill="#fff"/><circle cx="19.9" cy="19.5" r=".5" fill="#fff"/>
    <path d="M14 23.4q2 1.6 4 0" stroke="#0d2a14" stroke-width="1" fill="none" stroke-linecap="round"/></g>`;
  const PIX = ['0110110', '1111111', '1111111', '0111110', '0011100', '0001000'];
  const pixGrid = (c, hl) => PIX.map((r, y) => [...r].map((b, x) => b === '1' ? `<rect x="${2 + x * 4}" y="${4 + y * 4}" width="4" height="4" fill="${hl && x === 1 && y === 1 ? '#fff' : c}"/>` : '').join('')).join('');
  ART.pixel = `<g class="pix" shape-rendering="crispEdges">${pixGrid('#ff2d55', true)}<rect x="2" y="24" width="28" height="0"/></g>`;

  // потери: у каждой жизни своя
  const LOST = {
    balloon: `<path d="M16 17.6c-1.8 2.6 1.8 5 0 8.4-1.4 2.6 1 3.6 0 5" stroke="#d6dcef" stroke-width="1.1" fill="none" stroke-linecap="round"/>
      <g fill="#c8102e" stroke="#7a0016" stroke-width=".6"><path d="M9 9l4 1.6-1 2.8 3 1.4-5 1.2z"/><path d="M20.6 8.4l3.6 2-2 2 2.4 2.4-4.6-.6z"/><path d="M14 13.4l3.4-.6 1 3.4-2.4 1.4z"/></g>
      <g stroke="#ffd1d8" stroke-width="1" stroke-linecap="round"><path d="M6 5l2 2M26 4.4l-2 2M16 3v2.4"/></g>`,
    battery: `<rect x="2.5" y="8.5" width="24" height="15" rx="3.5" fill="#1f1214" stroke="#ff8a8a" stroke-width="1.4"/><rect x="26.6" y="12.6" width="3.2" height="6.8" rx="1.2" fill="#ff8a8a"/>
      <rect class="bar" x="5" y="11" width="4.2" height="10" rx="1.2" fill="#ff3b3b"/>`,
    potion: `<rect x="12.6" y="1.6" width="6.8" height="4" rx="1.4" fill="#6b5a4a"/>
      <path d="M13.4 5.4h5.2v6.2c4.4 1.4 7.4 5 7.4 9.4 0 5.6-4.6 9.4-10 9.4S6 26.6 6 21c0-4.4 3-8 7.4-9.4z" fill="rgb(160 170 200 / .12)" stroke="#7a84a8" stroke-width="1.2"/>
      <path d="M17 13l-2 4 3 2-2.6 5" stroke="#7a84a8" stroke-width="1" fill="none"/>`,
    bomb: `<g class="puff" fill="#9aa3bd"><circle cx="11" cy="20" r="6"/><circle cx="18" cy="17" r="7"/><circle cx="21.6" cy="23" r="5"/><circle cx="14" cy="24.6" r="5"/></g>
      <g fill="#c9cfe0"><circle cx="15" cy="15" r="3"/><circle cx="21" cy="13" r="2"/></g>`,
    ghost: `<g opacity=".35"><path d="M6 28.4V14C6 8 10.5 3.4 16 3.4S26 8 26 14v14.4l-3.4-2.6-3.2 2.6-3.4-2.6-3.4 2.6-3.2-2.6z" fill="#f4f6ff" stroke="#aab4d6" stroke-width="1.2"/></g>
      <path d="M11 12.4l3 3M14 12.4l-3 3M18 12.4l3 3M21 12.4l-3 3" stroke="#7a84a8" stroke-width="1.2" stroke-linecap="round"/>`,
    mushroom: `<rect x="11" y="23" width="10" height="6" rx="3" fill="#a9a091"/><ellipse cx="16" cy="22" rx="13" ry="4" fill="#5d6278" stroke="#3a3f52" stroke-width="1"/>
      <path d="M12 21l2 1.4M14 21l-2 1.4M18 21l2 1.4M20 21l-2 1.4" stroke="#2a2e3e" stroke-width=".9"/>`,
    slime: `<ellipse cx="16" cy="25.6" rx="12.6" ry="3.6" fill="#3f8a55" opacity=".55"/><circle cx="13" cy="25" r="1.1" fill="#0d2a14"/><circle cx="19" cy="25" r="1.1" fill="#0d2a14"/>`,
    pixel: `<g shape-rendering="crispEdges" opacity=".9">${pixGrid('#4a5272', false)}</g>`,
    fire: `<g class="smoke" fill="none" stroke="#7a84a8" stroke-width="2" stroke-linecap="round"><path d="M14 28c-3-4 3-6 0-10s3-6 1-10"/><path d="M19 28c-2-3 2-5 0-8" opacity=".6"/></g>`,
    cat: `<g opacity=".75"><path d="M4.5 13 5 2.8l7 5.4h8l7-5.4.5 10.2c1.6 2 2.5 4.4 2.5 7 0 5.8-6.3 9.5-14 9.5S2 25.8 2 20c0-2.6.9-5 2.5-7z" fill="#5d6278" stroke="#3a3f52" stroke-width="1.2" stroke-linejoin="round"/>
      <path d="M8.6 18.4q2.4 1.6 4.8 0M18.6 18.4q2.4 1.6 4.8 0" stroke="#22263a" stroke-width="1.1" fill="none" stroke-linecap="round"/></g><text x="24" y="8" font-size="7" font-weight="800" fill="#aab4d6">z</text>`,
    crown: `<g transform="rotate(-18 16 18)" opacity=".8"><path d="M3.5 24 2 8.5l7.6 6.6L16 4.5l6.4 10.6L30 8.5 28.5 24z" fill="#5d6278" stroke="#3a3f52" stroke-width="1.2" stroke-linejoin="round"/></g>`,
    gem: `<path d="M8 4h16l6 8-14 17L2 12z" fill="#4a5272" stroke="#2f3550" stroke-width="1.2" stroke-linejoin="round"/><path d="M15 6l3 6-4 5 3 6" stroke="#1d2133" stroke-width="1.2" fill="none"/>`,
  };
  // потерянная жизнь — тёмное сердце с трещиной
  ART.lost = `<path d="${HEART}" fill="#3f4766" stroke="#7a84a8" stroke-width="1.2"/><path d="M16 6.5l-2 5 3.2 3-2.6 4.6 1.4 3" stroke="#11141f" stroke-width="1.4" fill="none" stroke-linejoin="round"/>`;

  // нарисованные нейросетью (Qwen-Image) 3D-иконки: img/lives/<id>.webp и <id>_x.webp (потеря)
  const IMG = new Set(['red', 'pixel', 'balloon', 'battery', 'mushroom', 'potion', 'bomb', 'ghost', 'slime', 'cat', 'fire', 'gem', 'crown']);
  const img = (id, x, i) => `<img class="life li l-${id}${x ? ' l-lost' : ''}" style="animation-delay:${((i || 0) * .15).toFixed(2)}s" src="img/lives/${id}${x ? '_x' : ''}.webp?v=1" alt="" draggable="false">`;
  window.lifeIcon = (id, i) => {
    if (IMG.has(id)) return img(id, false, i);
    const k = ART[id] ? id : 'red';
    return `<svg class="life l-${k}" style="animation-delay:${((i || 0) * .15).toFixed(2)}s" viewBox="0 0 32 32" aria-hidden="true">${ART[k]}</svg>`;
  };
  window.lifeLost = id => IMG.has(id) ? img(id, true) : `<svg class="life l-lost lost-${LOST[id] ? id : 'heart'}" viewBox="0 0 32 32" aria-hidden="true">${LOST[id] || ART.lost}</svg>`;
})();
