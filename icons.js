'use strict';
// Иконки Briz в стиле логотипа: глянцевая плитка с градиентом, белый значок со свечением.
// Всё — встроенный SVG (без картинок), чётко на любом экране. ico('bomb') → <svg …>.

let __icoN = 0;
const ICO_COLORS = {
  blue: ['#1f5fff', '#16f2e2'], orange: ['#ff5a3c', '#ffc23c'], purple: ['#7b2ff7', '#ff6fd8'], green: ['#12b76a', '#b4f566'],
  gold: ['#f59e0b', '#ffe38a'], pink: ['#ff3d8b', '#ffb3d1'], teal: ['#0e9f9a', '#7af5d8'], red: ['#e5262d', '#ff8a5c'], gray: ['#5b6478', '#a7b4c8'],
};
// белые значки (viewBox 0 0 64 64), рисуются поверх плитки
const ICO_GLYPH = {
  bomb: '<circle cx="29" cy="37" r="14"/><path d="M38 24l5-5M44 16l3-3M47 21l4-1M41 12l1-4" stroke-width="3.5" fill="none"/><circle cx="24" cy="32" r="3.5" fill="url(#G)"/>',
  chain: '<rect x="12" y="25" width="24" height="14" rx="7" fill="none" stroke-width="5"/><rect x="28" y="25" width="24" height="14" rx="7" fill="none" stroke-width="5"/>',
  anagram: '<rect x="11" y="16" width="18" height="18" rx="5"/><rect x="35" y="30" width="18" height="18" rx="5"/><path d="M36 19c6 0 10 3 11 8M28 45c-6 0-10-3-11-8" stroke-width="4" fill="none"/><path d="M44 24l3 4 4-3M20 40l-3-4-4 3" stroke-width="3.5" fill="none"/>',
  quiz: '<path d="M32 12c9 0 15 6 15 14 0 6-3 9-7 12-2 2-3 3-3 6v2h-10v-3c0-5 2-8 6-11 3-2 4-4 4-6 0-3-2-5-5-5s-5 2-6 5l-9-3c2-7 8-11 15-11z"/><circle cx="32" cy="52" r="5"/>',
  chess: '<circle cx="32" cy="19" r="8"/><path d="M25 30h14l-2 12h-10z"/><path d="M18 50c0-5 6-8 14-8s14 3 14 8v3H18z"/>',
  trophy: '<path d="M20 12h24v12c0 8-5 14-12 14s-12-6-12-14z"/><path d="M20 17h-7c0 7 3 11 8 12M44 17h7c0 7-3 11-8 12" stroke-width="4" fill="none"/><rect x="28" y="37" width="8" height="8"/><rect x="21" y="45" width="22" height="7" rx="2"/>',
  fire: '<path d="M33 8c2 9 13 14 13 27 0 10-7 17-15 17S17 45 17 36c0-7 4-11 7-14 0 5 2 8 5 9-2-9 1-17 4-23z"/>',
  heart: '<path d="M32 52S12 40 12 25c0-7 5-12 11-12 4 0 7 2 9 5 2-3 5-5 9-5 6 0 11 5 11 12 0 15-20 27-20 27z"/>',
  friends: '<circle cx="24" cy="24" r="8"/><circle cx="42" cy="26" r="7"/><path d="M10 50c0-9 6-15 14-15s14 6 14 15zM34 50c0-6-1-9-3-12 2-1 5-2 11-2 7 0 12 5 12 14z"/>',
  play: '<rect x="8" y="20" width="48" height="26" rx="13"/><path d="M20 29v8M16 33h8" stroke="url(#G)" stroke-width="4"/><circle cx="42" cy="30" r="3" fill="url(#G)"/><circle cx="48" cy="36" r="3" fill="url(#G)"/>',
  shop: '<path d="M10 14h8l6 26h24l6-18H22" stroke-width="5" fill="none"/><circle cx="27" cy="49" r="4"/><circle cx="45" cy="49" r="4"/>',
  top: '<rect x="10" y="30" width="13" height="22" rx="3"/><rect x="26" y="16" width="13" height="36" rx="3"/><rect x="42" y="38" width="13" height="14" rx="3"/>',
  profile: '<circle cx="32" cy="23" r="11"/><path d="M12 54c0-12 9-19 20-19s20 7 20 19z"/>',
  key: '<circle cx="22" cy="32" r="10" fill="none" stroke-width="6"/><path d="M32 32h22M46 32v8M53 32v6" stroke-width="6" fill="none"/>',
  home: '<path d="M32 10l22 19h-6v22H16V29h-6z"/><rect x="27" y="36" width="10" height="15" fill="url(#G)"/>',
  bolt: '<path d="M36 6L14 36h14l-4 22 24-32H34z"/>',
  globe: '<circle cx="32" cy="32" r="20" fill="none" stroke-width="5"/><path d="M12 32h40M32 12c-8 10-8 30 0 40M32 12c8 10 8 30 0 40" stroke-width="4" fill="none"/>',
  calendar: '<rect x="12" y="16" width="40" height="36" rx="7"/><rect x="12" y="16" width="40" height="10" rx="5" fill="url(#G)" opacity=".5"/><path d="M22 10v10M42 10v10" stroke-width="5"/>',
  target: '<circle cx="32" cy="32" r="20" fill="none" stroke-width="5"/><circle cx="32" cy="32" r="9"/>',
  gift: '<rect x="12" y="26" width="40" height="26" rx="4"/><rect x="10" y="18" width="44" height="10" rx="3"/><path d="M32 18v34" stroke="url(#G)" stroke-width="5"/><path d="M32 18c-4-8-14-8-12-2s12 2 12 2c4-8 14-8 12-2s-12 2-12 2" stroke-width="3.5" fill="none"/>',
  invite: '<rect x="10" y="16" width="44" height="32" rx="6"/><path d="M12 19l20 15 20-15" stroke="url(#G)" stroke-width="4" fill="none"/>',
  room: '<path d="M14 52V18l18-8 18 8v34z"/><circle cx="37" cy="34" r="3" fill="url(#G)"/>',
  letters: '<text x="32" y="43" text-anchor="middle" font-family="Arial Rounded MT Bold, Arial, sans-serif" font-weight="900" font-size="30" stroke-width="0">Аб</text>',
  film: '<rect x="10" y="26" width="44" height="26" rx="5"/><path d="M10 18l42-8 2 9-42 8z"/><path d="M20 16l6 9M32 14l6 9M44 12l6 9" stroke="url(#G)" stroke-width="3.5"/>',
  detective: '<circle cx="27" cy="27" r="14" fill="none" stroke-width="6"/><path d="M37 37l13 13" stroke-width="8"/>',
  puzzle: '<path d="M14 14h13c-2-6 10-6 8 0h13v13c6-2 6 10 0 8v13H35c2 6-10 6-8 0H14V35c-6 2-6-10 0-8z"/>',
  timer: '<circle cx="32" cy="36" r="17" fill="none" stroke-width="5"/><path d="M32 36V26M27 10h10M32 10v8" stroke-width="5"/>',
};

// плитка-иконка: ico('bomb', 'orange', 28)
function ico(name, color, size) {
  const [a, b] = ICO_COLORS[color] || ICO_COLORS.blue;
  const id = 'i' + (++__icoN);
  const glyph = (ICO_GLYPH[name] || '').replace(/url\(#G\)/g, `url(#${id}g)`);
  return `<svg class="ico" width="${size || 28}" height="${size || 28}" viewBox="0 0 64 64" aria-hidden="true">
    <defs><linearGradient id="${id}g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient>
    <linearGradient id="${id}s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <clipPath id="${id}c"><rect x="2" y="2" width="60" height="60" rx="18"/></clipPath></defs>
    <rect x="2" y="2" width="60" height="60" rx="18" fill="url(#${id}g)"/>
    <path clip-path="url(#${id}c)" d="M6 22c6-12 20-17 34-15 9 1 15 5 19 10-14-6-33-6-53 5z" fill="url(#${id}s)"/>
    <rect x="2.6" y="2.6" width="58.8" height="58.8" rx="17.4" fill="none" stroke="#fff" stroke-opacity=".5" stroke-width="1.2"/>
    <g fill="#fff" stroke="#fff" stroke-linecap="round" stroke-linejoin="round" stroke-width="0" style="filter:drop-shadow(0 0 2px rgb(255 255 255 / .8))">${glyph}</g></svg>`;
}

// монетка Briz: золотой глянцевый кружок с волнами логотипа
function coin(size) {
  const id = 'c' + (++__icoN);
  return `<svg class="coin" width="${size || 20}" height="${size || 20}" viewBox="0 0 64 64" aria-hidden="true">
    <defs><radialGradient id="${id}g" cx=".35" cy=".3" r=".8"><stop offset="0" stop-color="#fff6c4"/><stop offset=".45" stop-color="#ffcf3a"/><stop offset="1" stop-color="#d98a00"/></radialGradient>
    <linearGradient id="${id}r" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe680"/><stop offset="1" stop-color="#b86e00"/></linearGradient></defs>
    <circle cx="32" cy="32" r="29" fill="url(#${id}r)"/><circle cx="32" cy="32" r="24" fill="url(#${id}g)"/>
    <g fill="none" stroke="#fff" stroke-linecap="round" style="filter:drop-shadow(0 1px 0 rgb(150 80 0 / .6))">
      <path d="M18 29c4-5 9-6 14-3s10 4 14-1" stroke-width="4.5" stroke-opacity=".85"/><path d="M17 39c4-5 10-6 15-3s10 4 15-1" stroke-width="5"/></g>
    <ellipse cx="24" cy="17" rx="9" ry="4" fill="#fff" opacity=".55" transform="rotate(-25 24 17)"/></svg>`;
}

// глянцевый шарик: уровни, «в сети», открытые комнаты
function orb(color, size) {
  const c = { green: ['#b4ff7a', '#18b34a', '#0a6b2a'], yellow: ['#fff3a0', '#ffc400', '#b37800'], red: ['#ffb0a0', '#f23b2f', '#8f1010'] }[color] || ['#bfe3ff', '#3aa0ff', '#1550a8'];
  const id = 'o' + (++__icoN);
  return `<svg class="orb" width="${size || 18}" height="${size || 18}" viewBox="0 0 40 40" aria-hidden="true">
    <defs><radialGradient id="${id}" cx=".35" cy=".3" r=".75"><stop offset="0" stop-color="${c[0]}"/><stop offset=".55" stop-color="${c[1]}"/><stop offset="1" stop-color="${c[2]}"/></radialGradient></defs>
    <circle cx="20" cy="20" r="17" fill="url(#${id})" style="filter:drop-shadow(0 0 3px ${c[1]})"/>
    <ellipse cx="15" cy="12" rx="7" ry="4" fill="#fff" opacity=".7" transform="rotate(-25 15 12)"/></svg>`;
}

// ---------- Шахматные фигуры: пухлые глянцевые, с глазками ----------
const PIECE_SHAPES = {
  P: '<circle cx="32" cy="20" r="9"/><path d="M24 30h16l3 14H21z"/><rect x="15" y="44" width="34" height="10" rx="5"/>',
  R: '<path d="M18 12h7v6h4v-6h6v6h4v-6h7v14l-4 3v14H22V29l-4-3z"/><rect x="14" y="44" width="36" height="10" rx="5"/>',
  N: '<path d="M22 44c0-10 4-14 9-18l-7 2c-4 1-7-2-5-6 3-6 9-11 16-12l2-4 4 6c6 4 8 12 7 20l-1 12z"/><rect x="14" y="44" width="36" height="10" rx="5"/>',
  B: '<circle cx="32" cy="9" r="4"/><path d="M32 13c8 6 11 13 10 19-1 6-5 10-10 10s-9-4-10-10c-1-6 2-13 10-19z"/><rect x="14" y="44" width="36" height="10" rx="5"/>',
  Q: '<circle cx="14" cy="14" r="4"/><circle cx="25" cy="10" r="4"/><circle cx="39" cy="10" r="4"/><circle cx="50" cy="14" r="4"/><path d="M14 18l8 10 5-14 5 12 5-12 5 14 8-10-4 26H18z"/><rect x="14" y="44" width="36" height="10" rx="5"/>',
  K: '<path d="M30 4h4v5h5v4h-5v5h-4v-5h-5V9h5z"/><path d="M32 19c10 0 16 5 16 12 0 5-3 9-6 13H22c-3-4-6-8-6-13 0-7 6-12 16-12z"/><rect x="14" y="44" width="36" height="10" rx="5"/>',
};
const PIECE_EYES = { P: [28, 36, 20], R: [27, 37, 33], N: [36, 36, 17], B: [28, 36, 31], Q: [28, 36, 33], K: [28, 36, 31] };
// Плоские фигуры (силуэты): белые — белые, чёрные — тёмно-синие; вырезы — цветом «тени»
const FLAT = {
  P: c => `<circle cx="22.5" cy="13" r="5.6"/><path d="M15.2 35.5c0-6.5 3.4-11.2 7.3-13.4 3.9 2.2 7.3 6.9 7.3 13.4z"/><rect x="11" y="34" width="23" height="5.5" rx="2.7"/>`,
  R: c => `<path d="M12 8h4.6v3.6h3.5V8h4.8v3.6h3.5V8H33v8.2l-3.2 2.6V31H15.2V18.8L12 16.2z"/><rect x="10" y="31" width="25" height="3.4" rx="1.5"/><rect x="9" y="34" width="27" height="5.5" rx="2.7"/>`,
  B: c => `<circle cx="22.5" cy="6.6" r="2.7"/><path d="M22.5 9.2c5.3 3.9 8.3 9 8.3 13.6 0 4.4-3.7 6.9-8.3 6.9s-8.3-2.5-8.3-6.9c0-4.6 3-9.7 8.3-13.6z"/><path d="M24.6 14.6l-4.2 5.4" stroke="${c}" stroke-width="2.2" stroke-linecap="round"/><rect x="16" y="29" width="13" height="3.6" rx="1.6"/><rect x="10.5" y="33.6" width="24" height="5.9" rx="2.9"/>`,
  N: c => `<path d="M13.6 33.8c-.6-5.2 1.4-8.6 5-11.4 1.8-1.4 2.2-3 1-4.2-1.7 1.6-3.8 2.4-6.2 2.6-2 .2-3.2-1.6-2.4-3.4 1.6-3.6 4.2-6.6 7.6-8.6l.8-3.4 2.6 3c6.6.6 11.2 5.2 12.4 12.2.8 4.6.6 9-1 13.2z"/><circle cx="19.2" cy="12.6" r="1.4" fill="${c}"/><rect x="10" y="33.6" width="25.5" height="5.9" rx="2.9"/>`,
  Q: c => `<path d="M10.5 30.5 8 14l5.2 8.6L15.4 9.6l4.4 12.2L22.5 7.6l2.7 14.2 4.4-12.2 2.2 13L37 14l-2.5 16.5z"/><circle cx="8" cy="13" r="2.4"/><circle cx="15.4" cy="8.8" r="2.4"/><circle cx="22.5" cy="6.6" r="2.4"/><circle cx="29.6" cy="8.8" r="2.4"/><circle cx="37" cy="13" r="2.4"/><rect x="10.5" y="30" width="24" height="3.6" rx="1.6"/><rect x="9" y="33.6" width="27" height="5.9" rx="2.9"/>`,
  K: c => `<rect x="21" y="2.5" width="3" height="10" rx="1"/><rect x="18" y="5.2" width="9" height="3" rx="1"/><path d="M11.4 30c-3.6-6.6-1.6-13.2 4.6-13.2 3 0 5.2 1.8 6.5 4.4 1.3-2.6 3.5-4.4 6.5-4.4 6.2 0 8.2 6.6 4.6 13.2z"/><rect x="10.5" y="29.8" width="24" height="3.8" rx="1.6"/><rect x="9" y="33.6" width="27" height="5.9" rx="2.9"/>`,
};
function pieceFlat(code) {
  const white = code[0] === 'w';
  const [fill, cut] = white ? ['#ffffff', '#9fb2cf'] : ['#14244a', '#7f98c8'];
  return `<svg class="piece flat ${white ? 'pw' : 'pb'}" viewBox="0 0 45 45" aria-hidden="true"><g fill="${fill}">${FLAT[code[1]](cut)}</g></svg>`;
}
function pieceSvg(code) { // code: 'wK', 'bP'…
  const white = code[0] === 'w', k = code[1];
  const id = 'p' + (++__icoN);
  const [g1, g2, rim] = white ? ['#ffffff', '#cfe6ff', '#4aa8ff'] : ['#6a5cff', '#1b1040', '#ff6fd8'];
  const [ex1, ex2, ey] = PIECE_EYES[k];
  const eye = white ? '#1b2a4a' : '#fff';
  return `<svg class="piece" viewBox="0 0 64 64" aria-hidden="true">
    <defs><linearGradient id="${id}" x1="0" y1="0" x2=".4" y2="1"><stop offset="0" stop-color="${g1}"/><stop offset="1" stop-color="${g2}"/></linearGradient></defs>
    <g fill="url(#${id})" stroke="${rim}" stroke-width="2.4" stroke-linejoin="round" style="filter:drop-shadow(0 2px 1px rgb(0 0 0 / .45)) drop-shadow(0 0 3px ${rim})">${PIECE_SHAPES[k]}</g>
    <ellipse cx="25" cy="${ey - 8}" rx="5" ry="2.6" fill="#fff" opacity="${white ? .9 : .45}" transform="rotate(-25 25 ${ey - 8})"/>
    <circle cx="${ex1}" cy="${ey}" r="2.3" fill="${eye}"/><circle cx="${ex2}" cy="${ey}" r="2.3" fill="${eye}"/>
    <circle cx="${ex1 + .8}" cy="${ey - .8}" r=".8" fill="${white ? '#fff' : '#1b1040'}"/><circle cx="${ex2 + .8}" cy="${ey - .8}" r=".8" fill="${white ? '#fff' : '#1b1040'}"/></svg>`;
}

// ---------- Эмодзи → иконки Briz по всему приложению ----------
// Текст в интерфейсе остаётся с эмодзи (удобно в переводах и сообщениях), а на экране
// они автоматически заменяются глянцевыми иконками. Сердечки-украшения и поля ввода не трогаем (.noico).
// Объёмные 3D-иконки: Microsoft Fluent Emoji 3D (MIT), файлы в img/fx. Монетка Briz — своя (coin()).
const fx = name => () => `<img class="fx3d fx-${name}" src="img/fx/${name}.png" alt="" draggable="false">`;
// Остальные значки — обычные эмодзи (на iPhone/Mac они объёмные и реалистичные).
// Свои — только там, где эмодзи плоские: монетка, шарики уровней, «abc», анаграммы, пешка, пазл, лупа, медаль.
const ICO_MAP = {
  '🪙': fx('brizcoin'), '🟢': () => orb('green'), '🟡': () => orb('yellow'), '🔴': () => orb('red'),
  '🔀': fx('shuffle'), '♟': fx('knight'), '🔥': fx('fire3'), '💣': fx('bomb3'), '🔤': fx('abc'), '🧩': fx('puzzle'), '🕵': fx('magnifier'), '🎯': fx('medal'), '📅': fx('calsun'),
  // 3D-иконки владельца (2.01.2027) — везде, включая кнопки и подсказки
  '✅': fx('check3'), '✔': fx('check3'), '✓': fx('check3'), '🏆': fx('trophy3'), '⚔': fx('swords3'), '👋': fx('wave3'), '📨': fx('mail3'), '📩': fx('mail3'), '✉': fx('mail3'), '🤖': fx('robot3'),
};
const ICO_KEEP = new Set(['🪙', '🟢', '🟡', '🔴', '✅', '✔', '✓', '🏆', '⚔', '👋', '📨', '📩', '✉', '🤖']); // эти видны и в «спокойных» местах (кнопки, заголовки, подсказки)
const ICO_RE = new RegExp('(' + Object.keys(ICO_MAP).join('|') + ')️?', 'gu');
function iconize(root) {
  if (!root || root.nodeType === 3 && !root.parentElement) return;
  const nodes = [];
  const walk = document.createTreeWalker(root.nodeType === 3 ? root.parentElement : root, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    ICO_RE.lastIndex = 0;
    if (ICO_RE.test(n.nodeValue) && !n.parentElement.closest('svg, input, textarea, option, .noico, title')) nodes.push(n);
  }
  for (const n of nodes) {
    // «спокойные» места: кнопки, переключатели режимов, подписи — там значки убираем (монетку и шарики уровней оставляем)
    const calm = n.parentElement.closest('.primary, .secondary, .wlang, .langbtn, .sheet-title, #toast');
    const frag = document.createDocumentFragment();
    let last = 0;
    n.nodeValue.replace(ICO_RE, (m, e, i) => {
      if (i > last) frag.appendChild(document.createTextNode(n.nodeValue.slice(last, i)));
      last = i + m.length;
      if (calm && !ICO_KEEP.has(e)) { // значок в «спокойном» месте просто убираем вместе с пробелом после него
        if (n.nodeValue[last] === ' ') last++;
        return m;
      }
      const s = document.createElement('span');
      s.className = 'inl'; s.innerHTML = ICO_MAP[e]();
      frag.appendChild(s);
      return m;
    });
    if (last < n.nodeValue.length) frag.appendChild(document.createTextNode(n.nodeValue.slice(last)));
    n.replaceWith(frag);
  }
}
new MutationObserver(list => {
  for (const m of list) {
    if (m.type === 'characterData') iconize(m.target);
    else m.addedNodes.forEach(x => { if (!(x.closest && x.closest('svg'))) iconize(x); });
  }
}).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
