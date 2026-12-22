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
  // потерянная жизнь — тёмное сердце с трещиной
  ART.lost = `<path d="${HEART}" fill="#3f4766" stroke="#7a84a8" stroke-width="1.2"/><path d="M16 6.5l-2 5 3.2 3-2.6 4.6 1.4 3" stroke="#11141f" stroke-width="1.4" fill="none" stroke-linejoin="round"/>`;

  window.lifeIcon = (id, i) => {
    const k = ART[id] ? id : 'red';
    return `<svg class="life l-${k}" style="animation-delay:${((i || 0) * .15).toFixed(2)}s" viewBox="0 0 32 32" aria-hidden="true">${ART[k]}</svg>`;
  };
  window.lifeLost = () => `<svg class="life l-lost" viewBox="0 0 32 32" aria-hidden="true">${ART.lost}</svg>`;
})();
