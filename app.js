'use strict';

// Ссылка на бота — впиши после создания бота в @BotFather, например 'https://t.me/briz_game_bot'
// Ссылка на бота: /start play — бот ответит кнопкой «Играть» (работает и без «главного приложения»)
const BOT_LINK = 'https://t.me/brizgames_bot?start=play';
const BOT_START = payload => 'https://t.me/brizgames_bot?start=' + payload;
// Сервер Briz: сохранение прогресса и «Поделиться» картинкой (код — в папке server/)
const API_URL = 'https://briz.5-129-233-156.sslip.io';

// ---------- Telegram ----------
const tg = window.Telegram ? window.Telegram.WebApp : null;
const inTelegram = !!(tg && tg.initData);
const nativeBack = inTelegram && !!tg.isVersionAtLeast && tg.isVersionAtLeast('6.1');
if (tg) { try { tg.ready(); tg.expand(); } catch (e) {} }

function haptic(kind) { try { tg.HapticFeedback.notificationOccurred(kind); } catch (e) {} }
function tap() { try { tg.HapticFeedback.impactOccurred('light'); } catch (e) {} }
function setBack(show) {
  if (!nativeBack) return;
  try { show ? tg.BackButton.show() : tg.BackButton.hide(); } catch (e) {}
}
if (nativeBack) { try { tg.BackButton.onClick(() => go(PARENT[screen] || 'home')); } catch (e) {} }

// ---------- Утилиты ----------
const $app = document.getElementById('app');
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const mod = (x, m) => ((x % m) + m) % m;
const calm = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;

function toast(msg, kind) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.className = (kind || '') + ' show';
  clearTimeout(toast.timer); toast.timer = setTimeout(() => t.classList.remove('show'), 1800);
}

function plural(n, one, few, many) {
  const a = n % 10, b = n % 100;
  if (a === 1 && b !== 11) return one;
  if (a >= 2 && a <= 4 && (b < 12 || b > 14)) return few;
  return many;
}

// Детерминированный «случай»: у всех игроков в один день одинаковые задания
function hashStr(s) { let h = 2166136261; for (const ch of s) { h ^= ch.codePointAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) >>> 0; let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function shuffled(arr, r) {
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
  return a;
}

// ---------- Эффекты ----------
function confetti() {
  if (calm) return;
  const colors = ['#398BFF', '#22D3B6', '#ffcf54', '#ff737d', '#9166ff', '#42d392'];
  for (let i = 0; i < 40; i++) {
    const el = document.createElement('div');
    el.className = 'confetti';
    el.style.left = Math.random() * 100 + '%';
    el.style.background = colors[i % colors.length];
    el.style.animationDelay = Math.random() * 0.6 + 's';
    el.style.animationDuration = 1.4 + Math.random() * 1.2 + 's';
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 3400);
  }
}

// Всплывающее «+1 🪙» над кнопкой и подпрыгивание счётчика
function floatReward(n, el) {
  const r = el ? el.getBoundingClientRect() : { left: innerWidth / 2, width: 0, top: innerHeight / 2 };
  const s = document.createElement('div');
  s.className = 'plus';
  s.textContent = `+${n} 🪙`;
  s.style.left = r.left + r.width / 2 + 'px';
  s.style.top = r.top + 'px';
  document.body.appendChild(s);
  setTimeout(() => s.remove(), 1000);
  const bal = document.getElementById('bal');
  if (bal) { bal.textContent = `🪙 ${S.balance}`; bal.classList.remove('bump'); void bal.offsetWidth; bal.classList.add('bump'); }
}

// ---------- Дни ----------
function dayKey(d) {
  d = d || new Date();
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
}
function issueNo() { // номер выпуска: 14.12.2026 — №1
  const n = new Date();
  return Math.max(1, Math.floor((Date.UTC(n.getFullYear(), n.getMonth(), n.getDate()) - Date.UTC(2026, 11, 14)) / 86400000) + 1);
}

function dailyQuiz() {
  const order = shuffled(QUIZ.map((_, i) => i), rng(hashStr('quiz-order')));
  return Array.from({ length: 10 }, (_, k) => QUIZ[order[mod(issueNo() * 10 + k, order.length)]]);
}
function dailyWord() {
  const order = shuffled(WORDS, rng(hashStr('word-order')));
  return order[mod(issueNo(), order.length)];
}
function dailyEmoji() {
  const order = shuffled(EMOJI.map((_, i) => i), rng(hashStr('emoji-order')));
  return Array.from({ length: 5 }, (_, k) => EMOJI[order[mod(issueNo() * 5 + k, order.length)]]);
}

// ---------- Сохранение и Briz ----------
// ВНИМАНИЕ: в прототипе очки хранятся на телефоне игрока — их легко подделать.
// В настоящей версии начисление Briz будет делать сервер (наш блокчейн).
const uid = inTelegram && tg.initDataUnsafe && tg.initDataUnsafe.user ? tg.initDataUnsafe.user.id : 'guest';
const KEY = 'briz-state-v1:' + uid; // у каждого аккаунта Telegram свой прогресс
let S;
try { S = JSON.parse(localStorage.getItem(KEY)); } catch (e) { S = null; }
S = migrate(S);

// Проверка и починка сохранения (оно может прийти с сервера или с другого устройства):
// только ожидаемые поля, только конечные числа — так в интерфейс не попадёт ничего лишнего
function migrate(S) {
const DAY = /^\d{4}-\d{2}-\d{2}$/;
const int = v => (typeof v === 'number' && isFinite(v) ? Math.max(0, Math.min(1e9, Math.floor(v))) : 0);
const ms = v => (typeof v === 'number' && isFinite(v) ? Math.max(0, Math.min(1e14, Math.floor(v))) : 0); // время в мс
const isObj = v => !!v && typeof v === 'object' && !Array.isArray(v);
if (!isObj(S) || typeof S.balance !== 'number' || !isObj(S.days))
  S = { balance: 0, days: {}, streak: 0, lastPlayed: null };
S.balance = int(S.balance); S.streak = int(S.streak);
if (typeof S.lastPlayed !== 'string' || !DAY.test(S.lastPlayed)) S.lastPlayed = null;
if (typeof S.frame !== 'string' || !/^[a-z]{1,16}$/.test(S.frame)) delete S.frame;
for (const k of Object.keys(S.days)) {
  const d = S.days[k];
  if (!DAY.test(k) || !isObj(d)) { delete S.days[k]; continue; }
  for (const g of ['quiz', 'emoji']) {
    if (!isObj(d[g])) { delete d[g]; continue; }
    const marks = Array.isArray(d[g].marks) ? d[g].marks.slice(0, 10).map(m => (m ? 1 : 0)) : [];
    d[g] = { i: Math.min(int(d[g].i), 10), correct: Math.min(int(d[g].correct), 10), marks, done: d[g].done === true,
             deadline: ms(d[g].deadline), deadlineFor: int(d[g].deadlineFor) };
  }
  if (isObj(d.word)) {
    const guesses = Array.isArray(d.word.guesses) ? d.word.guesses.filter(w => typeof w === 'string' && /^[а-яё]{5}$/.test(w)).slice(0, 6) : [];
    d.word = { guesses, done: d.word.done === true, won: d.word.won === true };
  } else delete d.word;
  if (d.bonus !== undefined) d.bonus = int(d.bonus);
  for (const x of Object.keys(d)) if (!['quiz', 'emoji', 'word', 'bonus'].includes(x)) delete d[x];
}
S.arcade = isObj(S.arcade) ? { blitz: int(S.arcade.blitz), wordWins: int(S.arcade.wordWins) } : { blitz: 0, wordWins: 0 };
S.bestStreak = int(S.bestStreak);
S.updatedAt = ms(S.updatedAt);
// Поля, появившиеся позже: аркада, лучшая серия, достижения для рамок профиля
if (!S.bestStreakFixed) { // один раз восстанавливаем лучшую серию по истории дней
  const played = Object.keys(S.days).filter(k => S.days[k] && Object.values(S.days[k]).some(g => g && g.done)).sort();
  let best = 0, run = 0, prev = null;
  for (const k of played) {
    const t = Date.parse(k + 'T12:00:00');
    run = prev !== null && Math.round((t - prev) / 86400000) === 1 ? run + 1 : 1;
    best = Math.max(best, run); prev = t;
  }
  S.bestStreak = Math.max(S.bestStreak || 0, S.streak || 0, best);
  S.bestStreakFixed = true;
}
return S;
}
if (S.perfectQuiz === undefined) S.perfectQuiz = Object.values(S.days).some(d => d && d.quiz && d.quiz.correct === 10);

let saveWarned = false;
function save() {
  S.updatedAt = Date.now();
  try { localStorage.setItem(KEY, JSON.stringify(S)); }
  catch (e) { if (!saveWarned) { saveWarned = true; toast('⚠️ Не получается сохранить прогресс'); } }
  schedulePush();
}

// ---------- Сервер: прогресс хранится и на сервере (вход — подпись Telegram) ----------
// У прогресса на сервере есть номер версии (rev). Если с другого телефона успели сохранить раньше,
// сервер отвечает 409 и присылает свою версию — объединяем её со своей и отправляем снова.
let synced = false, syncing = false, pushing = false, pushAgain = false, pushTimer = null, serverRev = 0;
function api(path, body, keepalive) {
  return fetch(API_URL + path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, keepalive: !!keepalive,
    body: JSON.stringify(Object.assign({ initData: tg.initData }, body)),
  }).then(r => (r.ok || r.status === 409 ? r.json().then(data => ({ status: r.status, data })) : Promise.reject(r.status)));
}
function schedulePush() {
  if (!inTelegram || !synced) return; // пока не получили данные с сервера — не перезаписываем их
  clearTimeout(pushTimer);
  pushTimer = setTimeout(pushNow, 1500);
}
function pushNow(keepalive) {
  if (!inTelegram || !synced) return;
  if (pushing) { pushAgain = true; return; }
  clearTimeout(pushTimer); pushTimer = null; pushing = true;
  api('/api/state', { state: S, rev: serverRev }, keepalive).then(({ status, data }) => {
    pushing = false;
    if (status === 409) { applyRemote(data.state); serverRev = data.rev; pushAgain = true; }
    else serverRev = data.rev;
    if (pushAgain) { pushAgain = false; pushNow(); }
  }).catch(() => { pushing = false; pushTimer = setTimeout(pushNow, 20000); }); // нет сети — повторим позже
}

// Объединение: берём лучшее из двух версий (больше прогресса в игре, больше рекорд и т.д.)
const progressOf = g => (g.done ? 100 : 0) + (g.i || (g.guesses ? g.guesses.length : 0));
function mergeState(a, b) {
  a.balance = Math.max(a.balance, b.balance);
  for (const k of Object.keys(b.days)) {
    const da = a.days[k] || (a.days[k] = {}), db = b.days[k];
    for (const g of ['quiz', 'word', 'emoji']) if (db[g] && (!da[g] || progressOf(db[g]) > progressOf(da[g]))) da[g] = db[g];
    if (db.bonus) da.bonus = Math.max(da.bonus || 0, db.bonus);
  }
  if ((b.lastPlayed || '') > (a.lastPlayed || '') || (b.lastPlayed === a.lastPlayed && b.streak > a.streak)) {
    a.lastPlayed = b.lastPlayed; a.streak = b.streak;
  }
  a.bestStreak = Math.max(a.bestStreak, b.bestStreak);
  a.arcade.blitz = Math.max(a.arcade.blitz, b.arcade.blitz);
  a.arcade.wordWins = Math.max(a.arcade.wordWins, b.arcade.wordWins);
  for (const f of ['perfectQuiz', 'onboarded', 'wordTutorial', 'bestStreakFixed']) a[f] = !!(a[f] || b[f]);
  if (b.frame && (b.updatedAt > a.updatedAt || !a.frame)) a.frame = b.frame;
}
function applyRemote(remote) {
  if (!remote || typeof remote !== 'object') return;
  const before = JSON.stringify(S);
  mergeState(S, migrate(remote));
  if (JSON.stringify(S) === before) return;
  try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {}
  shownBalance = null;
  // перерисовать экран с новыми данными (аркадный раунд не трогаем — он не зависит от сохранения)
  if (TABS.some(t => t[0] === screen) || DAILY.includes(screen)) go(screen); // комнату и одиночные раунды не трогаем
}
function syncFromServer() {
  if (!inTelegram || synced || syncing) return;
  syncing = true;
  api('/api/state', {}).then(({ data }) => {
    syncing = false;
    applyRemote(data.state);
    serverRev = data.rev; synced = true;
    pushNow(); // отправляем объединённую версию
  }).catch(() => { syncing = false; setTimeout(syncFromServer, 20000); });
}
document.addEventListener('visibilitychange', () => {
  if (document.hidden) { if (pushTimer) pushNow(true); }
  else syncFromServer();
});
window.addEventListener('online', () => { if (synced) pushNow(); else syncFromServer(); });

function today() { const k = dayKey(); if (!S.days[k]) S.days[k] = {}; return S.days[k]; }
function award(n, el) { S.balance += n; save(); floatReward(n, el); }

function streakNow() {
  const y = new Date(); y.setDate(y.getDate() - 1);
  return (S.lastPlayed === dayKey() || S.lastPlayed === dayKey(y)) ? S.streak : 0;
}
function markPlayed() { // вызывается, когда доиграна любая игра дня
  const k = dayKey();
  if (S.lastPlayed === k) return;
  const y = new Date(); y.setDate(y.getDate() - 1);
  S.streak = S.lastPlayed === dayKey(y) ? S.streak + 1 : 1;
  S.lastPlayed = k;
  S.bestStreak = Math.max(S.bestStreak || 0, S.streak);
  if (S.streak % 7 === 0) { S.balance += 15; today().bonus = 15; setTimeout(() => toast(`🔥 ${S.streak} дней подряд! +15 Briz`, 'gold'), 600); }
  save();
}

// ---------- Навигация ----------
const GAMES = [
  { id: 'quiz', icon: '🧠', title: 'Викторина дня', sub: '10 вопросов: игры, кино, мемы', max: 12 },
  { id: 'word', icon: '🔤', title: 'Слово дня', sub: 'Угадай слово из 5 букв', max: 8 },
  { id: 'emoji', icon: '🎬', title: 'Эмодзи-кино', sub: 'Угадай фильм или игру по эмодзи', max: 5 },
];
const isDone = id => !!(today()[id] && today()[id].done);

let screen = 'home';
let cleanup = null;
let currentDay = dayKey();
// Если за время игры наступила полночь — начинаем новый день с главного экрана
// Аркаду и профиль смена дня не прерывает — только ежедневные игры
const DAILY = ['quiz', 'word', 'emoji'];
function dayChanged() {
  if (dayKey() === currentDay) return false;
  currentDay = dayKey();
  if (!DAILY.includes(screen)) return false;
  toast('🌅 Наступил новый день — новые игры!');
  go('home');
  return true;
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) dayChanged(); });
// Вкладки внизу и куда ведёт «Назад» из каждой игры
const TABS = [['home', '🎮', 'Играть'], ['top', '🏆', 'Рейтинг'], ['profile', '👤', 'Профиль']];
const PARENT = { quiz: 'home', word: 'home', emoji: 'home', blitz: 'home', wordfree: 'home', room: 'home' };
const $tabs = document.getElementById('tabs');
function renderTabs(name) {
  const show = TABS.some(t => t[0] === name);
  $tabs.hidden = !show;
  document.body.classList.toggle('has-tabs', show);
  if (show) $tabs.innerHTML = TABS.map(([id, ic, t]) =>
    `<button class="tab ${id === name ? 'on' : ''}" data-go="${id}" ${id === name ? 'aria-current="page"' : ''}><span>${ic}</span>${t}</button>`).join('');
}
$tabs.addEventListener('click', e => {
  const b = e.target.closest('[data-go]');
  if (b && b.dataset.go !== screen) { tap(); go(b.dataset.go); }
});

function go(name) {
  if (cleanup) { const c = cleanup; cleanup = null; c(name); } // cleanup знает, куда уходим
  screen = name;
  window.scrollTo(0, 0);
  setBack(!!PARENT[name]);
  $app.classList.remove('enter'); void $app.offsetWidth; $app.classList.add('enter');
  if (name === 'arcade') name = screen = 'home'; // старое имя вкладки
  ({ home: renderHome, top: renderTop, room: renderRoom, profile: renderProfile, quiz: renderQuiz, emoji: renderEmoji, blitz: renderBlitz,
     word: () => renderWord(false), wordfree: () => renderWord(true) })[name]();
  renderTabs(name);
}
$app.addEventListener('click', e => {
  const b = e.target.closest('[data-go]');
  if (b) { tap(); go(b.dataset.go); }
});

// Верхняя полоска на экранах игр: «Назад» (вне Telegram) и баланс
const gameBar = () => `<div class="gamebar">
  ${nativeBack ? '<span></span>' : `<button class="back" data-go="${PARENT[screen] || 'home'}">← Назад</button>`}
  <span class="pill" id="bal">🪙 ${S.balance}</span></div>`;

// Кнопка «Дальше» на экране результата — к следующей несыгранной игре
function nextButton() {
  const g = GAMES.find(x => !isDone(x.id));
  return g
    ? `<button class="secondary" data-go="${g.id}">Дальше: ${g.icon} ${g.title} →</button>`
    : '<button class="secondary" data-go="home">На сегодня всё 😎 К играм</button>';
}

// card — данные для картинки: { game, score, rank, rows: ['ggr…'], accent: '#rrggbb' }
function share(text, card) {
  if (card && inTelegram && tg.shareMessage && tg.isVersionAtLeast && tg.isVersionAtLeast('8.0')) {
    const btn = document.getElementById('share');
    if (btn) { btn.disabled = true; btn.textContent = '⏳ Готовлю картинку…'; }
    const done = () => { if (btn) { btn.disabled = false; btn.textContent = '📤 Поделиться в чат'; } };
    api('/api/share', Object.assign({ caption: text.split('\n')[0] + '\nСыграй тоже 👇' }, card))
      .then(({ data }) => {
        done();
        // если Telegram не смог отправить картинку — отправим текстом
        const onFail = () => { tg.offEvent('shareMessageFailed', onFail); shareText(text); };
        tg.onEvent('shareMessageFailed', onFail);
        setTimeout(() => tg.offEvent('shareMessageFailed', onFail), 60000);
        tg.shareMessage(data.id, ok => { if (ok) { tg.offEvent('shareMessageFailed', onFail); haptic('success'); } });
      })
      .catch(() => { done(); shareText(text); });
    return;
  }
  shareText(text);
}
function shareText(text) {
  const url = BOT_LINK || location.origin + location.pathname; // без #tgWebAppData — там личные данные запуска
  if (inTelegram) {
    try { tg.openTelegramLink('https://t.me/share/url?url=' + encodeURIComponent(url) + '&text=' + encodeURIComponent(text)); return; } catch (e) {}
  }
  const full = text + '\n' + url;
  if (navigator.share) { navigator.share({ text: full }).catch(() => {}); return; }
  if (navigator.clipboard) navigator.clipboard.writeText(full).then(() => toast('Скопировано — вставь в чат'), () => toast('Не удалось скопировать'));
  else toast('Поделиться здесь не получится');
}

const LOGO = `<svg class="mark" viewBox="0 0 32 32" aria-hidden="true">
  <defs><linearGradient id="bz" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#398BFF"/><stop offset="1" stop-color="#22D3B6"/></linearGradient></defs>
  <rect width="32" height="32" rx="9" fill="url(#bz)"/>
  <path d="M6 13c3-3 6-3 9 0s6 3 9 0" stroke="#fff" stroke-opacity=".6" stroke-width="2.4" fill="none" stroke-linecap="round"/>
  <path d="M6 20c3-4 6-4 9 0s6 4 9 0" stroke="#fff" stroke-width="3" fill="none" stroke-linecap="round"/></svg>`;

// ---------- Шапка вкладок: логотип, баланс, серия ----------
let shownBalance = null; // какой баланс видели в прошлый раз — чтобы анимировать рост
let weekOpen = false;    // раскрыта ли неделя серии (по нажатию на 🔥)

function topBar() {
  const st = streakNow();
  const inWeek = st === 0 ? 0 : (st % 7 || 7);
  const playedToday = S.lastPlayed === dayKey();
  return `<header class="top">
      <div class="logo">${LOGO}<span class="logo-text">Briz</span></div>
      <div class="chips">
        <span class="chip" id="homebal">🪙 ${shownBalance ?? S.balance}</span>
        <button class="chip" id="streakchip" aria-expanded="${weekOpen}" aria-label="Серия: ${st} ${plural(st, 'день', 'дня', 'дней')} подряд">
          <span class="${playedToday ? 'fire' : 'fire off'}">🔥</span> ${st}</button>
      </div>
    </header>
    <section class="week" id="week" ${weekOpen ? '' : 'hidden'}>
      <div class="dots">${Array.from({ length: 7 }, (_, i) =>
        `<span class="dot ${i < inWeek ? 'on' : ''}">${i === 6 ? '🎁' : ''}</span>`).join('')}</div>
      <div class="small">🔥 ${st} ${plural(st, 'день', 'дня', 'дней')} подряд · ${inWeek === 7 ? 'бонус +15 Briz получен! 🎉' : `ещё ${7 - inWeek} ${plural(7 - inWeek, 'день', 'дня', 'дней')} до +15 Briz`}</div>
    </section>`;
}

function afterTop() {
  const chip = document.getElementById('streakchip'), wk = document.getElementById('week');
  chip.onclick = () => { weekOpen = !weekOpen; wk.hidden = !weekOpen; chip.setAttribute('aria-expanded', weekOpen); tap(); };
  // Баланс «докручивается» до нового значения
  const from = shownBalance ?? S.balance, to = S.balance, hb = document.getElementById('homebal');
  shownBalance = to;
  if (to > from && !calm) {
    const t0 = performance.now();
    const step = t => {
      const k = Math.min(1, (t - t0) / 700);
      hb.textContent = `🪙 ${Math.round(from + (to - from) * k)}`;
      if (k < 1) requestAnimationFrame(step); else hb.classList.add('bump');
    };
    requestAnimationFrame(step);
  } else hb.textContent = `🪙 ${to}`;
}

// Волна внизу большой карточки — как в логотипе
const WAVE = `<svg class="wave" viewBox="0 0 400 40" preserveAspectRatio="none" aria-hidden="true">
  <path d="M0 22c50-18 100-18 150 0s100 18 150 0 70-12 100-6v24H0z" fill="currentColor"/></svg>`;

// ---------- Вкладка «Играть» (главный экран) ----------
const MODES = {
  bomb: { icon: '💣', title: 'Бомба', rule: 'Назови слово, в котором есть слог. Не успел — бомба взрывается, минус жизнь.' },
  chain: { icon: '🔗', title: 'Цепочка', rule: 'Слово на последнюю букву предыдущего. Как «в слова», только с бомбой!' },
};
let mpMode = 'bomb';
let openRooms = [];
const modeChips = (cur, attr, disabled) => `<div class="modes" role="radiogroup">${Object.entries(MODES).map(([id, m]) =>
  `<button class="mchip ${id === cur ? 'on' : ''}" ${attr}="${id}" role="radio" aria-checked="${id === cur}" ${disabled ? 'disabled' : ''}>${m.icon} ${m.title}</button>`).join('')}</div>`;

function renderHome() {
  currentDay = dayKey(); // главный экран и так рисует новый день — без повторного перехода
  const d = today();
  const status = {
    quiz: d.quiz && d.quiz.done ? `${d.quiz.correct}/10` : d.quiz && d.quiz.i ? `${d.quiz.i}/10` : null,
    word: d.word && d.word.done ? (d.word.won ? `${d.word.guesses.length}/6` : 'мимо') : d.word && d.word.guesses.length ? `${d.word.guesses.length}/6` : null,
    emoji: d.emoji && d.emoji.done ? `${d.emoji.correct}/5` : d.emoji && d.emoji.i ? `${d.emoji.i}/5` : null,
  };
  const doneCount = GAMES.filter(g => isDone(g.id)).length;
  const firstVisit = !S.onboarded;
  const m = MODES[mpMode];

  $app.innerHTML = `${topBar()}
    ${firstVisit ? `<section class="onboard">
      <b>👋 Привет! Это Briz</b>
      <div>💣 Играй с друзьями в «Бомбу» — позови их одной кнопкой</div>
      <div>📅 Каждый день — 3 новые игры и 🪙 Briz за победы</div>
      <div>🔥 Играй каждый день — за 7 дней подряд бонус</div>
      <button class="primary" id="gotit">Погнали!</button>
    </section>` : ''}

    <section class="mp">
      <div class="mp-head"><span class="mp-icon" aria-hidden="true">${m.icon}</span>
        <div><b>${m.title}</b><small>Слова на скорость · 2–8 игроков</small></div></div>
      ${modeChips(mpMode, 'data-mode')}
      <p class="mp-rule">${m.rule}</p>
      <button class="primary big" id="mpfriend">👥 Играть с другом</button>
      <button class="secondary" id="mpquick">⚡ Быстрая игра</button>
    </section>
    <div id="openrooms"></div>

    <div class="sec-head"><h3 class="h">📅 Игры дня</h3><span class="small">Выпуск №${issueNo()} · ${doneCount} из 3</span></div>
    <div class="tiles" style="--n:3">
      ${GAMES.map(g => `
        <button class="tile g-${g.id} press ${isDone(g.id) ? 'done' : ''}" data-go="${g.id}">
          <span class="ticon" aria-hidden="true">${g.icon}</span>
          <b>${g.title}</b>
          <span class="tstatus">${isDone(g.id) ? '✓ ' + status[g.id] : status[g.id] ? '▶ ' + status[g.id] : '+' + g.max + ' 🪙'}</span>
        </button>`).join('')}
    </div>
    <div class="nextline">${doneCount === 3 ? 'Все игры дня пройдены 😎 · ' : ''}Новые через <b id="cd">--:--:--</b></div>

    <h3 class="h">🎯 Одному</h3>
    <div class="games">
      <button class="game g-blitz press" data-go="blitz"><span class="gicon">⚡</span>
        <span class="gtext"><b>Блиц</b><small>60 секунд: вопросы и эмодзи подряд</small></span>
        <span class="gstatus">${S.arcade.blitz ? '🏆 ' + S.arcade.blitz : 'Новое'}</span></button>
      <button class="game g-wordfree press" data-go="wordfree"><span class="gicon">🔤</span>
        <span class="gtext"><b>Слово без лимита</b><small>Новое слово каждый раз</small></span>
        <span class="gstatus">${S.arcade.wordWins ? '✓ ' + S.arcade.wordWins : 'Новое'}</span></button>
    </div>
    <p class="note">Briz — игровые очки, денежной ценности не имеют.</p>`;

  const gotit = document.getElementById('gotit');
  if (gotit) gotit.onclick = () => { S.onboarded = true; save(); go('home'); };
  $app.querySelectorAll('[data-mode]').forEach(b => b.onclick = () => { mpMode = b.dataset.mode; tap(); go('home'); });
  document.getElementById('mpfriend').onclick = () => { tap(); playWithFriend(); };
  document.getElementById('mpquick').onclick = () => { tap(); quickPlay(); };
  afterTop();
  drawOpenRooms();

  const cd = document.getElementById('cd');
  const tick = () => {
    const now = new Date(), nx = new Date(now); nx.setHours(24, 0, 0, 0);
    if (dayKey() !== currentDay) return go('home');
    const s = Math.floor((nx - now) / 1000);
    cd.textContent = [s / 3600, (s % 3600) / 60, s % 60].map(x => String(Math.floor(x)).padStart(2, '0')).join(':');
  };
  tick();
  const timer = setInterval(tick, 1000);
  // список открытых комнат обновляем каждые 5 секунд, пока открыт этот экран
  const askRooms = () => { if (inTelegram && !document.hidden) send({ t: 'rooms' }); };
  askRooms();
  const roomsTimer = setInterval(askRooms, 5000);
  cleanup = () => { clearInterval(timer); clearInterval(roomsTimer); };
}

function drawOpenRooms() {
  const el = document.getElementById('openrooms');
  if (!el) return;
  const list = openRooms.slice(0, 5);
  el.innerHTML = list.length ? `<div class="sec-head"><h3 class="h">🟢 Открытые комнаты</h3></div>
    <div class="orooms">${list.map(r => `<div class="oroom">
      <span class="oicon" aria-hidden="true">${(MODES[r.mode] || MODES.bomb).icon}</span>
      <span class="otext"><b>${esc(r.host)}</b><small>${(MODES[r.mode] || MODES.bomb).title} · ${r.players}/8 · ${r.state === 'lobby' ? 'ждут игроков' : 'идёт игра'}</small></span>
      <button class="ojoin" data-join="${esc(r.code)}">${r.state === 'lobby' ? 'Войти' : 'Смотреть'}</button></div>`).join('')}</div>` : '';
  el.querySelectorAll('[data-join]').forEach(b => b.onclick = () => { tap(); joinRoom(b.dataset.join); });
}

// ---------- Общий экран результата ----------
function resultScreen({ emoji, score, title, bar, earned, good, shareText, actions, card }) {
  $app.innerHTML = `${gameBar()}
    <div class="result">
      <div class="result-emoji">${emoji}</div>
      <h2>${score}</h2>
      <div class="rank">${title}</div>
      ${bar ? `<div class="bar">${bar}</div>` : ''}
      ${earned != null ? `<div class="earned">+${earned} 🪙 Briz</div>` : ''}
      <button class="primary" id="share">📤 Поделиться в чат</button>
      ${actions || nextButton()}
    </div>`;
  document.getElementById('share').onclick = () => share(shareText, card);
  if (good) confetti();
}

// Кнопки-ответы для викторины и эмодзи-кино
// allow() — проверка перед приёмом ответа (например, не вышло ли время); false — клик не засчитан
function answerButtons(opts, correct, onAnswer, allow) {
  const buttons = [...$app.querySelectorAll('.opt')];
  let answered = false;
  // b = null — время вышло: просто показываем правильный ответ
  const reveal = b => {
    if (answered) return;
    answered = true;
    const ok = !!b && opts[+b.dataset.k] === correct;
    buttons.forEach(x => {
      if (opts[+x.dataset.k] === correct) x.classList.add('right');
      else if (x === b) x.classList.add('wrong');
      else x.classList.add('dim');
      x.disabled = true;
    });
    if (ok) haptic('success'); else haptic('error');
    onAnswer(ok, b);
  };
  buttons.forEach(b => b.addEventListener('click', () => {
    if (answered || dayChanged() || (allow && !allow())) return;
    reveal(b);
  }));
  return reveal;
}

// ---------- Таймер на вопрос ----------
// Срок ответа сохраняется: если выйти и зайти снова, время не начнётся заново
const Q_TIME = 15;
const timerBar = (label) => `<div class="qtimer" id="qtw"><div class="track"><div class="fill" id="qt"></div></div><span class="num" id="qtn">${label}</span></div>`;
function drawTimer(leftMs, totalMs, lowMs) {
  const f = document.getElementById('qt'), n = document.getElementById('qtn'), w = document.getElementById('qtw');
  if (!f) return;
  f.style.transform = `scaleX(${leftMs / totalMs})`;
  const sec = Math.ceil(leftMs / 1000);
  w.classList.toggle('low', leftMs <= lowMs);
  n.textContent = (leftMs <= lowMs ? '⏳ ' : '') + sec + ' с';
}
function questionTimer(st, onTimeout) {
  if (!st.deadline || st.deadlineFor !== st.i) { st.deadline = Date.now() + Q_TIME * 1000; st.deadlineFor = st.i; save(); }
  let stopped = false;
  const tick = () => {
    if (stopped) return;
    if (dayChanged()) return stop(); // вопрос вчерашнего дня не засчитываем
    const left = Math.max(0, st.deadline - Date.now());
    drawTimer(left, Q_TIME * 1000, 5000);
    if (left <= 0) { stop(); onTimeout(); }
  };
  const iv = setInterval(tick, 100);
  const stop = () => { stopped = true; clearInterval(iv); };
  tick();
  return stop;
}

// Общая логика вопроса с таймером для викторины и эмодзи-кино
// next(fn) — показать следующий вопрос через секунду; отменяется при уходе с экрана
function timedAnswers(st, opts, correct, onAnswer) {
  let stop = () => {}, pending = null;
  const next = fn => { pending = setTimeout(() => { if (!dayChanged()) fn(); }, 1100); };
  const reveal = answerButtons(opts, correct, (ok, btn) => {
    stop();
    if (!btn) toast('⏰ Время вышло');
    onAnswer(ok, btn, next);
  }, () => {
    if (Date.now() < st.deadline) return true;
    reveal(null); // время уже вышло, просто интервал не успел заметить
    return false;
  });
  stop = questionTimer(st, () => reveal(null));
  cleanup = () => { stop(); clearTimeout(pending); };
}

// ---------- Викторина ----------
function quizTitle(n) {
  return n === 10 ? 'Живая Википедия 🧠' : n >= 8 ? 'Мозг чата' : n >= 5 ? 'Крепкий игрок' : n >= 3 ? 'Есть куда расти' : 'Угадывал на вайбе 😅';
}

function renderQuiz() {
  const d = today();
  if (!d.quiz) { d.quiz = { i: 0, correct: 0, marks: [] }; save(); }
  const st = d.quiz;
  if (st.done) {
    const bar = st.marks.map(m => (m ? '🟩' : '🟥')).join('');
    return resultScreen({
      emoji: st.correct >= 8 ? '🏆' : st.correct >= 5 ? '👏' : '💪', score: `${st.correct} из 10`,
      title: quizTitle(st.correct), bar, earned: st.correct + 2, good: st.correct >= 7,
      card: { game: `Викторина №${issueNo()}`, score: `${st.correct} из 10`, rank: quizTitle(st.correct), rows: [st.marks.map(m => (m ? 'g' : 'r')).join('')], accent: '#B49AFF' },
      shareText: `Briz · Викторина №${issueNo()}: ${st.correct}/10 — ${quizTitle(st.correct)}\n${bar}`,
    });
  }

  const q = dailyQuiz()[st.i];
  const opts = shuffled(q.a, rng(hashStr(dayKey() + '|q|' + st.i)));
  $app.innerHTML = `${gameBar()}
    <div class="progress"><div style="width:${st.i * 10}%"></div></div>
    <div class="meta"><span class="tag">${esc(q.c)}</span><span>Вопрос ${st.i + 1} из 10</span></div>
    ${timerBar(Q_TIME + ' с')}
    <h2 class="question">${esc(q.q)}</h2>
    <div class="options">${opts.map((o, k) => `<button class="opt" data-k="${k}">${esc(o)}</button>`).join('')}</div>
    <div class="score">Правильных: ${st.correct}</div>`;

  timedAnswers(st, opts, q.a[0], (ok, btn, next) => {
    st.marks.push(ok ? 1 : 0);
    st.i++;
    if (ok) { st.correct++; award(1, btn); }
    if (st.i >= 10) { st.done = true; S.balance += 2; if (st.correct === 10) S.perfectQuiz = true; markPlayed(); }
    save();
    next(renderQuiz);
  });
}

// ---------- Слово дня ----------
const KB = ['йцукенгшщзхъ', 'фывапролджэ', 'ячсмитьбю'];
const REVEAL_MS = 1500; // сколько длится переворот строки

function scoreGuess(guess, answer) { // correct — на месте, present — есть в слове, absent — нет
  const res = Array(5).fill('absent'), left = {};
  for (let i = 0; i < 5; i++) {
    if (guess[i] === answer[i]) res[i] = 'correct';
    else left[answer[i]] = (left[answer[i]] || 0) + 1;
  }
  for (let i = 0; i < 5; i++) {
    if (res[i] !== 'correct' && left[guess[i]] > 0) { res[i] = 'present'; left[guess[i]]--; }
  }
  return res;
}

function wordTitle(st) {
  if (!st.won) return 'В следующий раз получится 💪';
  return ['', 'Читер? 👀', 'Гений', 'Мастер слов', 'Уверенно', 'На грани', 'Фух! 😮‍💨'][st.guesses.length];
}

let lastFreeWord = null;
// free = «Слово без лимита» из аркады: случайное слово, без Briz, не сохраняется
function renderWord(free) {
  const myScreen = free ? 'wordfree' : 'word';
  let st, answer;
  if (free) {
    const pool = WORDS.filter(w => w !== dailyWord() && w !== lastFreeWord); // без слова дня и без повтора
    st = { guesses: [], done: false, won: false };
    answer = lastFreeWord = pool[Math.floor(Math.random() * pool.length)];
  } else {
    const d = today();
    if (!d.word) { d.word = { guesses: [], done: false, won: false }; save(); }
    st = d.word;
    answer = dailyWord();
  }
  let cur = '';
  let revealRow = -1; // строка, которую сейчас переворачиваем
  let busy = false;   // во время переворота ввод заблокирован
  const timers = [];  // отменяем при выходе с экрана

  function keyStates() {
    const rank = { absent: 1, present: 2, correct: 3 }, ks = {};
    st.guesses.forEach(g => scoreGuess(g, answer).forEach((s, i) => {
      if (!ks[g[i]] || rank[s] > rank[ks[g[i]]]) ks[g[i]] = s;
    }));
    return ks;
  }

  function draw() {
    let rows = '';
    for (let r = 0; r < 6; r++) {
      const g = st.guesses[r];
      let cells = '';
      if (g) {
        const sc = scoreGuess(g, answer);
        for (let i = 0; i < 5; i++) cells += `<div class="cell ${sc[i]} ${r === revealRow ? 'reveal' : ''}" style="--i:${i}">${esc(g[i])}</div>`;
      } else if (r === st.guesses.length && !st.done) {
        for (let i = 0; i < 5; i++) cells += `<div class="cell ${cur[i] ? 'filled' : ''} ${cur[i] && i === cur.length - 1 ? 'pop' : ''}">${cur[i] || ''}</div>`;
      } else cells = '<div class="cell"></div>'.repeat(5);
      const win = st.won && r === st.guesses.length - 1 ? 'win' : '';
      rows += `<div class="row ${win}" ${r === st.guesses.length ? 'id="currow"' : ''}>${cells}</div>`;
    }
    const ks = revealRow >= 0 ? keyStatesBefore() : keyStates();
    const kb = KB.map((line, li) => `<div class="krow">
        ${li === 2 ? '<button class="key wide" data-key="enter">ОК</button>' : ''}
        ${[...line].map(ch => `<button class="key ${ks[ch] || ''}" data-key="${ch}">${ch}</button>`).join('')}
        ${li === 2 ? '<button class="key wide" data-key="back">⌫</button>' : ''}
      </div>`).join('');
    const legend = !S.wordTutorial
      ? '<div class="legend"><span><i class="lg correct"></i>на месте</span><span><i class="lg present"></i>есть в слове</span><span><i class="lg absent"></i>нет</span></div>'
      : '';

    $app.innerHTML = `${gameBar()}
      <h2 class="title">${free ? 'Слово без лимита' : 'Слово дня №' + issueNo()}</h2>
      ${legend}
      <div class="wlay"><div class="grid">${rows}</div>
      ${st.done ? '' : `<div class="kb">${kb}</div>`}</div>`;
  }

  // Пока строка переворачивается, клавиатура показывает старые цвета — без спойлеров
  function keyStatesBefore() {
    const saved = st.guesses;
    st.guesses = saved.slice(0, -1);
    const ks = keyStates();
    st.guesses = saved;
    return ks;
  }

  function finish() {
    const icons = { correct: '🟩', present: '🟨', absent: '⬛' };
    const pic = st.guesses.map(g => scoreGuess(g, answer).map(s => icons[s]).join('')).join('\n');
    const rows = st.guesses.map(g => scoreGuess(g, answer).map(s => ({ correct: 'g', present: 'y', absent: 'x' })[s]).join(''));
    const card = { game: free ? 'Слово без лимита' : `Слово дня №${issueNo()}`, score: st.won ? `${st.guesses.length} из 6` : 'X из 6',
      rank: st.won ? wordTitle(st).replace(/[^\p{L}\p{N} !?.,-]/gu, '').trim() : 'Не сдаюсь!', rows, accent: '#5FE0B0' };
    if (free) return resultScreen({
      emoji: st.won ? '🎉' : '🤔',
      score: st.won ? `${st.guesses.length} из 6` : answer.toUpperCase(),
      title: st.won ? wordTitle(st) : 'Слово было: ' + answer.toUpperCase(),
      bar: pic.replace(/\n/g, '<br>'), earned: null, good: st.won,
      shareText: `Briz · Слово без лимита: ${st.won ? st.guesses.length : 'X'}/6\n${pic}`, card,
      actions: '<button class="secondary" data-go="wordfree">🔤 Ещё слово</button><button class="secondary" data-go="home">🎮 К играм</button>',
    });
    resultScreen({
      emoji: st.won ? '🎉' : '🤔',
      score: st.won ? `${st.guesses.length} из 6` : answer.toUpperCase(),
      title: st.won ? wordTitle(st) : 'Слово было: ' + answer.toUpperCase() + '. ' + wordTitle(st),
      bar: pic.replace(/\n/g, '<br>'), earned: st.won ? 9 - st.guesses.length : 0, good: st.won,
      shareText: `Briz · Слово дня №${issueNo()}: ${st.won ? st.guesses.length : 'X'}/6\n${pic}`, card,
    });
  }

  function press(k) {
    if (st.done || busy || dayChanged()) return;
    if (k === 'enter') return submit();
    if (k === 'back') { cur = cur.slice(0, -1); return draw(); }
    if (cur.length < 5) { cur += k; tap(); draw(); }
  }

  function submit() {
    if (cur.length < 5) {
      toast('Нужно 5 букв');
      haptic('warning');
      const row = document.getElementById('currow');
      if (row) { row.classList.remove('shake'); void row.offsetWidth; row.classList.add('shake'); }
      return;
    }
    if (cur !== answer && typeof WORDS5 !== 'undefined' && !WORDS5.has(cur)) {
      toast('Такого слова нет в словаре');
      haptic('warning');
      const row = document.getElementById('currow');
      if (row) { row.classList.remove('shake'); void row.offsetWidth; row.classList.add('shake'); }
      return;
    }
    st.guesses.push(cur);
    const won = cur === answer;
    cur = '';
    revealRow = st.guesses.length - 1;
    if (won || st.guesses.length >= 6) {
      st.done = true; st.won = won;
      S.wordTutorial = true;
      if (free) { if (won) S.arcade.wordWins = (S.arcade.wordWins || 0) + 1; }
      else { if (won) S.balance += 9 - st.guesses.length; markPlayed(); }
    }
    save();
    busy = true;
    draw();
    timers.push(setTimeout(() => {
      busy = false; revealRow = -1;
      if (screen !== myScreen) return;
      if (st.done) { haptic(st.won ? 'success' : 'error'); timers.push(setTimeout(finish, st.won ? 700 : 300)); }
      else draw();
    }, calm ? 0 : REVEAL_MS));
  }

  const onClick = e => { const b = e.target.closest('[data-key]'); if (b) press(b.dataset.key); };
  const onKey = e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === 'Enter') return press('enter');
    if (e.key === 'Backspace') return press('back');
    const ch = e.key.toLowerCase().replace('ё', 'е');
    if (/^[а-я]$/.test(ch)) press(ch);
  };
  $app.addEventListener('click', onClick);
  document.addEventListener('keydown', onKey);
  cleanup = () => { timers.forEach(clearTimeout); $app.removeEventListener('click', onClick); document.removeEventListener('keydown', onKey); };

  if (st.done) finish(); else draw();
}

// ---------- Эмодзи-кино ----------
function emojiOptions(p, r) { // правильный ответ + 3 неправильных, лучше из той же категории
  let wrong = shuffled(EMOJI.filter(x => x.c === p.c && x.a !== p.a).map(x => x.a), r).slice(0, 3);
  if (wrong.length < 3) wrong = wrong.concat(shuffled(EMOJI.filter(x => x.c !== p.c).map(x => x.a), r).slice(0, 3 - wrong.length));
  return shuffled([p.a, ...wrong], r);
}

function emojiTitle(n) { return n === 5 ? 'Киноман 🍿' : n >= 3 ? 'Насмотренный' : 'Пора в кино 🎟️'; }

function renderEmoji() {
  const d = today();
  if (!d.emoji) { d.emoji = { i: 0, correct: 0, marks: [] }; save(); }
  const st = d.emoji;
  if (st.done) {
    const bar = st.marks.map(m => (m ? '🟩' : '🟥')).join('');
    return resultScreen({
      emoji: '🎬', score: `${st.correct} из 5`, title: emojiTitle(st.correct), bar,
      earned: st.correct, good: st.correct >= 4,
      card: { game: `Эмодзи-кино №${issueNo()}`, score: `${st.correct} из 5`, rank: emojiTitle(st.correct), rows: [st.marks.map(m => (m ? 'g' : 'r')).join('')], accent: '#FFB36B' },
      shareText: `Briz · Эмодзи-кино №${issueNo()}: ${st.correct}/5 — ${emojiTitle(st.correct)}\n${bar}`,
    });
  }

  const p = dailyEmoji()[st.i];
  const opts = emojiOptions(p, rng(hashStr(dayKey() + '|e|' + st.i)));

  $app.innerHTML = `${gameBar()}
    <div class="progress"><div style="width:${st.i * 20}%"></div></div>
    <div class="meta"><span class="tag">${esc(p.c)}</span><span>${st.i + 1} из 5</span></div>
    ${timerBar(Q_TIME + ' с')}
    <div class="emoji-big">${p.e}</div>
    <div class="options">${opts.map((o, k) => `<button class="opt" data-k="${k}">${esc(o)}</button>`).join('')}</div>`;

  timedAnswers(st, opts, p.a, (ok, btn, next) => {
    st.marks.push(ok ? 1 : 0);
    st.i++;
    if (ok) { st.correct++; award(1, btn); }
    if (st.i >= 5) { st.done = true; markPlayed(); }
    save();
    next(renderEmoji);
  });
}

// ---------- Блиц: 60 секунд, вопросы и эмодзи вперемешку ----------
const BLITZ_MS = 60000;
function renderBlitz() {
  const pool = [
    ...QUIZ.map(q => ({ c: q.c, q: q.q, a: q.a[0], opts: () => shuffled(q.a, Math.random) })),
    ...EMOJI.map(p => ({ c: p.c, e: p.e, a: p.a, opts: () => emojiOptions(p, Math.random) })),
  ];
  const order = shuffled(pool, Math.random);
  const end = Date.now() + BLITZ_MS;
  const timers = [];
  let i = 0, score = 0, miss = 0, over = false;

  function draw() {
    const it = order[i % order.length], opts = it.opts();
    $app.innerHTML = `${gameBar()}
      ${timerBar('60 с')}
      <div class="meta"><span class="tag">${esc(it.c)}</span><span>⚡ Очки: <b>${score}</b></span></div>
      ${it.e ? `<div class="emoji-big">${it.e}</div>` : `<h2 class="question">${esc(it.q)}</h2>`}
      <div class="options">${opts.map((o, k) => `<button class="opt" data-k="${k}">${esc(o)}</button>`).join('')}</div>`;
    tick();
    answerButtons(opts, it.a, ok => {
      if (over) return;
      if (ok) score++; else miss++;
      i++;
      timers.push(setTimeout(() => { if (!over && screen === 'blitz') draw(); }, ok ? 350 : 800));
    }, () => {
      if (Date.now() < end) return true;
      finish(); // клик после 60 секунд не засчитываем
      return false;
    });
  }
  function tick() {
    const left = Math.max(0, end - Date.now());
    drawTimer(left, BLITZ_MS, 10000);
    if (left <= 0 && !over) finish();
  }
  function stop() { over = true; clearInterval(iv); timers.forEach(clearTimeout); }
  function finish() {
    stop();
    const rec = S.arcade.blitz || 0, isRec = score > rec;
    if (isRec) { S.arcade.blitz = score; save(); }
    haptic(isRec ? 'success' : 'warning');
    resultScreen({
      emoji: isRec && score ? '🏆' : '⚡', score: `${score} ${plural(score, 'очко', 'очка', 'очков')}`,
      title: isRec && score ? 'Новый рекорд!' : `Рекорд: ${rec}`,
      bar: `<span class="small">${miss ? `Ошибок: ${miss}` : 'Без ошибок!'}</span>`, earned: null, good: isRec && score > 0,
      shareText: `Briz · Блиц ⚡ ${score} ${plural(score, 'очко', 'очка', 'очков')} за 60 секунд. Побьёшь?`,
      card: { game: 'Блиц · 60 секунд', score: `${score} ${plural(score, 'очко', 'очка', 'очков')}`, rank: isRec && score ? 'Новый рекорд!' : 'Побьёшь?', rows: [], accent: '#FFD166' },
      actions: '<button class="secondary" data-go="blitz">⚡ Ещё раз</button><button class="secondary" data-go="home">🎮 К играм</button>',
    });
  }
  const iv = setInterval(tick, 100);
  cleanup = stop;
  draw();
}

// ---------- Вкладка «Профиль» ----------
// Рамки аватара открываются достижениями (не покупаются)
const FRAMES = [
  { id: 'breeze', name: 'Бриз', ring: 'conic-gradient(#398BFF, #22D3B6, #398BFF)', need: 'есть у всех', test: () => true },
  { id: 'fire', name: 'Огонь', ring: 'conic-gradient(#ff6b6b, #ffb443, #ff6b6b)', need: 'серия 3 дня', test: s => s.best >= 3 },
  { id: 'brain', name: 'Эрудит', ring: 'conic-gradient(#9166ff, #ff7ad9, #9166ff)', need: '10 из 10 в викторине', test: () => S.perfectQuiz },
  { id: 'bolt', name: 'Молния', ring: 'conic-gradient(#ffe066, #ff914d, #ffe066)', need: '15 очков в блице', test: s => s.blitz >= 15 },
  { id: 'gold', name: 'Золото', ring: 'conic-gradient(#f7d774, #b8860b, #fff3b0, #b8860b, #f7d774)', need: '100 Briz', test: () => S.balance >= 100 },
  { id: 'neon', name: 'Неон', ring: 'conic-gradient(#00f5d4, #9b5de5, #f15bb5, #00f5d4)', need: 'серия 7 дней', test: s => s.best >= 7 },
];

function profileStats() {
  const days = Object.values(S.days);
  return {
    best: Math.max(S.bestStreak || 0, streakNow()),
    daysPlayed: days.filter(d => d && Object.values(d).some(g => g && g.done)).length,
    wordsWon: days.filter(d => d && d.word && d.word.won).length + (S.arcade.wordWins || 0),
    blitz: S.arcade.blitz || 0,
  };
}

let tryFrame = null; // рамка, которую сейчас примеряют (ещё не открыта)
function renderProfile() {
  const u = inTelegram && tg.initDataUnsafe && tg.initDataUnsafe.user || null;
  const name = u ? [u.first_name, u.last_name].filter(Boolean).join(' ') : 'Гость';
  const s = profileStats();
  const frames = FRAMES.map(f => Object.assign({}, f, { open: !!f.test(s) }));
  const cur = frames.find(f => f.id === S.frame && f.open) || frames[0];
  const trying = frames.find(f => f.id === tryFrame && !f.open) || null;
  const shown = trying || cur;
  const lvl = Math.floor(Math.sqrt(S.balance / 5)) + 1, from = 5 * (lvl - 1) ** 2, to = 5 * lvl ** 2;
  const stat = (ic, v, t) => `<div class="pstat"><b>${ic} ${v}</b><span class="small">${t}</span></div>`;

  $app.innerHTML = `${topBar()}
    <section class="pcard">
      <div class="avatar ${trying ? 'trying' : ''}" style="--ring:${shown.ring}"><div>${esc((name[0] || '?').toUpperCase())}
        ${u && u.photo_url ? `<img src="${esc(u.photo_url)}" alt="" referrerpolicy="no-referrer" onerror="this.remove()">` : ''}</div></div>
      ${trying ? `<div class="tryon">👀 Примерка: <b>${trying.name}</b> · откроется: ${trying.need}
        <button class="tryoff" id="tryoff">Снять</button></div>` : ''}
      <div class="pname">${esc(name)}</div>
      ${u && u.username ? `<div class="small">@${esc(u.username)}</div>` : ''}
      <div class="lvl">
        <div class="lvl-head"><b>Уровень ${lvl}</b><span class="small">${S.balance} / ${to} 🪙</span></div>
        <div class="progress"><div style="width:${Math.round((S.balance - from) / (to - from) * 100)}%"></div></div>
      </div>
      ${WAVE}
    </section>

    <div class="pstats">
      ${stat('🪙', S.balance, 'Briz')}
      ${stat('🔥', s.best, 'лучшая серия')}
      ${stat('📅', s.daysPlayed, plural(s.daysPlayed, 'день в игре', 'дня в игре', 'дней в игре'))}
      ${stat('🔤', s.wordsWon, 'слов угадано')}
      ${stat('⚡', s.blitz, 'рекорд блица')}
      ${stat('🖼️', frames.filter(f => f.open).length + '/' + frames.length, 'рамок')}
    </div>

    <h3 class="h">Рамки</h3>
    <div class="frames">${frames.map(f => `
      <button class="frame ${f.open ? '' : 'locked'} ${f.id === cur.id ? 'sel' : ''} ${trying && f.id === trying.id ? 'try' : ''}" data-frame="${f.id}">
        <i style="--ring:${f.ring}"></i><b>${f.name}</b>
        <small>${f.open ? (f.id === cur.id ? '✓ Надета' : 'Надеть') : trying && f.id === trying.id ? '👀 Примеряю' : '🔒 ' + f.need}</small></button>`).join('')}
    </div>
    <p class="note">${inTelegram ? 'Прогресс сохраняется на сервере Briz — он не пропадёт при смене телефона.' : 'Вне Telegram прогресс хранится только в этом браузере.'}</p>`;

  $app.querySelectorAll('[data-frame]').forEach(b => b.onclick = () => {
    const f = frames.find(x => x.id === b.dataset.frame);
    if (!f.open) { tryFrame = tryFrame === f.id ? null : f.id; tap(); renderProfile(); window.scrollTo({ top: 0, behavior: calm ? 'auto' : 'smooth' }); return; }
    tryFrame = null;
    if (S.frame === f.id) return renderProfile();
    S.frame = f.id; save(); haptic('success'); renderProfile();
  });
  const off = document.getElementById('tryoff');
  if (off) off.onclick = () => { tryFrame = null; tap(); renderProfile(); };
  afterTop();
}

// Можно открыть экран сразу по ссылке: index.html#word, #arcade, #profile
// ---------- Мультиплеер: соединение с сервером ----------
const WS_URL = API_URL.replace(/^http/, 'ws') + '/ws';
let ws = null, wsOpen = false, wsQueue = [], myId = null, wsRetry = 0;
let R = null;              // текущая комната (как её видит сервер)
let wantRoom = false;      // ждём комнату после «создать/войти»
let autoInvite = false;    // после создания сразу открыть «позвать друзей»
let roomAt = 0;            // когда пришло состояние (для обратного отсчёта)

function net() {
  if (!inTelegram) return false;
  if (ws && ws.readyState <= 1) return true;
  ws = new WebSocket(WS_URL);
  ws.onopen = () => ws.send(JSON.stringify({ initData: tg.initData, frame: S.frame || 'breeze' }));
  ws.onmessage = e => { let m; try { m = JSON.parse(e.data); } catch (x) { return; } onNet(m); };
  ws.onclose = () => {
    wsOpen = false; ws = null;
    if (screen === 'room') setTimeout(() => { if (screen === 'room') net(); }, Math.min(5000, 700 * ++wsRetry));
  };
  return true;
}
function send(m) {
  if (!inTelegram) return;
  if (wsOpen) ws.send(JSON.stringify(m));
  else { if (['create', 'join', 'quick'].includes(m.t)) wsQueue = [m]; net(); } // игровые команды без связи не копим
}
function needTelegram() {
  if (inTelegram) return false;
  toast('Игра с друзьями работает внутри Telegram');
  return true;
}
function playWithFriend() {
  if (needTelegram()) return;
  wantRoom = true; autoInvite = true; R = null;
  send({ t: 'create', mode: mpMode, public: false });
  go('room');
}
function quickPlay() {
  if (needTelegram()) return;
  wantRoom = true; autoInvite = false; R = null;
  send({ t: 'quick', mode: mpMode });
  go('room');
}
function joinRoom(code) {
  if (needTelegram()) return;
  wantRoom = true; autoInvite = false; R = null;
  send({ t: 'join', code });
  go('room');
}

function onNet(m) {
  if (m.t === 'hello') {
    wsOpen = true; wsRetry = 0; myId = m.me;
    if (screen === 'room' && !wantRoom && !m.room) { // пока нас не было, комната закрылась
      toast('Комната закрылась'); R = null; go('home');
    }
    const q = wsQueue; wsQueue = [];
    q.forEach(x => ws.send(JSON.stringify(x)));
    if (screen === 'home') ws.send(JSON.stringify({ t: 'rooms' }));
  } else if (m.t === 'room') {
    const prev = R;
    R = m.room; roomAt = Date.now();
    if (screen === 'room') updateRoom(prev);
    if (wantRoom) {
      wantRoom = false;
      if (autoInvite && R.host === myId) { autoInvite = false; inviteFriends(); }
    }
  } else if (m.t === 'rooms') {
    openRooms = Array.isArray(m.list) ? m.list : [];
    if (screen === 'home') drawOpenRooms();
  } else if (m.t === 'typing') {
    if (R) R.typing = m.text;
    const el = document.getElementById('rtyping');
    if (el) el.textContent = m.text;
  } else if (m.t === 'word') onWord(m);
  else if (m.t === 'boom') onBoom(m);
  else if (m.t === 'error') {
    toast(m.text);
    if (screen === 'room' && !R) { wantRoom = false; go('home'); }
  }
}

let inviting = false;
function inviteFriends() {
  if (!R || inviting) return;
  const link = BOT_START('r_' + R.code);
  const plain = () => tg.openTelegramLink('https://t.me/share/url?url=' + encodeURIComponent(link) +
    '&text=' + encodeURIComponent(`Го в «${MODES[R.mode].title}»! ${MODES[R.mode].icon} Жми — и ты сразу в моей комнате`));
  if (tg.shareMessage && tg.isVersionAtLeast && tg.isVersionAtLeast('8.0')) {
    inviting = true;
    const code = R.code;
    api('/api/invite', { code })
      .then(({ data }) => { if (R && R.code === code && screen === 'room') tg.shareMessage(data.id); })
      .catch(() => { if (R && R.code === code) plain(); })
      .finally(() => { inviting = false; });
  } else plain();
}

// ---------- Экран комнаты ----------
const frameRing = id => (FRAMES.find(f => f.id === id) || FRAMES[0]).ring;
const ava = (p, cls) => `<span class="mava ${cls || ''}" style="--ring:${frameRing(p.frame)}"><span>${esc((p.name || '?')[0].toUpperCase())}</span></span>`;
const hearts = p => '❤️'.repeat(Math.max(0, p.lives)) + '🖤'.repeat(Math.max(0, 3 - p.lives));
const promptText = r => r.mode === 'chain' ? `на «${r.prompt.toUpperCase()}»` : r.prompt.toUpperCase();

function renderRoom() {
  if (!R) net();
  $app.innerHTML = `<div class="gamebar">
      ${nativeBack ? '<span></span>' : '<button class="back" data-go="home">← Выйти</button>'}
      <span class="pill" id="rcode">${R ? 'Комната ' + R.code : '…'}</span></div>
    <div id="rbody">${R ? '' : '<div class="rwait">⏳ Подключаемся…</div>'}</div>`;
  if (R) updateRoom(null);
  const iv = setInterval(() => {
    const el = document.getElementById('rauto');
    if (el && R && R.autostartIn != null) el.textContent = Math.max(0, R.autostartIn - Math.floor((Date.now() - roomAt) / 1000));
  }, 500);
  cleanup = next => {
    clearInterval(iv);
    if (next === 'room') return; // перерисовка той же комнаты — не выходим
    wsQueue = []; send({ t: 'leave' }); R = null; wantRoom = false; autoInvite = false;
  };
}

function updateRoom(prev) {
  const body = document.getElementById('rbody');
  if (!body || !R) return;
  document.getElementById('rcode').textContent = 'Комната ' + R.code;
  const meP = R.players.find(p => p.id === myId);
  const isHost = R.host === myId;
  const myTurn = R.state === 'play' && R.turn === myId;
  const sameTurn = prev && prev.state === R.state && prev.turnNo === R.turnNo && prev.code === R.code;

  if (R.state === 'play') {
    const turnP = R.players.find(p => p.id === R.turn) || {};
    const queue = `<div class="pqueue">${R.players.filter(p => !p.spectator).map(p => `
      <div class="pq ${p.id === R.turn ? 'turn' : ''} ${p.alive ? '' : 'dead'} ${p.online ? '' : 'off'}">
        ${ava(p)}<b>${esc(p.name)}${p.id === myId ? ' (ты)' : ''}</b><small>${p.alive ? hearts(p) : '💀'}</small></div>`).join('')}</div>`;
    const zone = `<div class="bombzone ${myTurn ? 'mine' : ''}">
        <div class="bomb" id="rbomb" aria-hidden="true">💣</div>
        <div class="prompt">${promptText(R)}</div>
        <div class="typing" id="rtyping">${esc(R.typing || '')}</div>
        <div class="turnlabel">${myTurn ? '🔥 Твой ход!' : esc(turnP.name || '') + ' думает…'}</div>
      </div>`;
    // поле ввода создаём один раз на всю партию: так на телефоне не пропадает клавиатура
    if (!document.getElementById('winput')) {
      body.innerHTML = `<div id="rq"></div><div id="rz"></div><div id="rnote"></div>
        <form class="wform" id="wform">
          <input id="winput" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" enterkeyhint="send"
            maxlength="30" aria-label="Твоё слово">
          <button class="primary" aria-label="Отправить">➤</button></form>`;
      const inp = document.getElementById('winput');
      let last = 0;
      inp.oninput = () => {
        if (!R || R.turn !== myId) return;
        const t = Date.now();
        if (t - last > 120) { last = t; send({ t: 'type', text: inp.value }); }
      };
      document.getElementById('wform').onsubmit = e => {
        e.preventDefault();
        const w = inp.value.trim();
        if (w && R && R.turn === myId) send({ t: 'word', word: w, turn: R.turnNo });
      };
    }
    document.getElementById('rq').innerHTML = queue;
    document.getElementById('rz').innerHTML = zone;
    const inp = document.getElementById('winput'), form = document.getElementById('wform');
    const canPlay = meP && meP.alive && !meP.spectator;
    form.hidden = !canPlay;
    inp.readOnly = !myTurn;
    inp.placeholder = myTurn ? (R.mode === 'chain' ? 'Слово на «' + R.prompt.toUpperCase() + '»' : 'Слово с «' + R.prompt.toUpperCase() + '»') : 'Ждём свой ход…';
    form.classList.toggle('wait', !myTurn);
    document.getElementById('rnote').innerHTML = meP && meP.spectator ? '<p class="small center">👀 Ты смотришь — сыграешь со следующей партии</p>'
      : meP && !meP.alive ? '<p class="small center">💀 Ты выбыл — болей за остальных</p>' : '';
    if (!sameTurn) {
      if (!myTurn) inp.value = '';
      if (myTurn) { haptic('warning'); inp.focus(); }
    }
    return;
  }

  if (R.state === 'over') {
    const w = R.players.find(p => p.id === R.winner);
    const iWon = R.winner === myId;
    if (prev && prev.state === 'play') { iWon ? (haptic('success'), confetti()) : haptic('error'); }
    body.innerHTML = `<div class="result">
      <div class="result-emoji">${iWon ? '🏆' : '💥'}</div>
      <h2>${iWon ? 'Победа!' : w ? esc(w.name) + ' победил' : 'Ничья'}</h2>
      <div class="rank">Слов в партии: ${R.used}</div>
      ${isHost ? '<button class="primary" id="again">🔁 Ещё раз</button>' : '<p class="small">Ждём, когда ведущий начнёт новую партию…</p>'}
      <button class="secondary" id="invite">📨 Позвать ещё друзей</button>
      <button class="secondary" data-go="home">Выйти</button></div>`;
    const ag = document.getElementById('again');
    if (ag) ag.onclick = () => { tap(); send({ t: 'again' }); };
    document.getElementById('invite').onclick = () => { tap(); inviteFriends(); };
    return;
  }

  // лобби
  const online = R.players.filter(p => p.online).length;
  body.innerHTML = `<section class="lobby">
      ${modeChips(R.mode, 'data-rmode', !isHost)}
      <p class="mp-rule">${MODES[R.mode].rule}</p>
      <div class="plist">${R.players.map(p => `<div class="pl ${p.online ? '' : 'off'}">${ava(p, 'big')}
        <b>${esc(p.name)}${p.id === R.host ? ' 👑' : ''}</b><small>${p.id === myId ? 'это ты' : p.online ? 'в комнате' : 'переподключается…'}</small></div>`).join('')}
        ${R.players.length < 8 ? '<button class="pl add" id="invite2"><span class="mava big"><span>＋</span></span><b>Позвать</b><small>друга</small></button>' : ''}</div>
      ${R.public ? (R.autostartIn != null ? `<p class="center">⏱ Игра начнётся через <b id="rauto">${R.autostartIn}</b> сек</p>`
        : '<p class="small center">🔎 Ищем соперников… Можно позвать друга — так быстрее</p>') : ''}
      <button class="primary big" id="invite">📨 Позвать друзей</button>
      ${isHost ? `<button class="secondary" id="start" ${online < 2 ? 'disabled' : ''}>${online < 2 ? 'Начать можно вдвоём' : '▶ Начать игру'}</button>`
        : '<p class="small center">Ждём, когда ведущий 👑 начнёт игру</p>'}
    </section>`;
  body.querySelectorAll('[data-rmode]').forEach(b => b.onclick = () => { tap(); send({ t: 'mode', mode: b.dataset.rmode }); });
  document.getElementById('invite').onclick = () => { tap(); inviteFriends(); };
  const inv2 = document.getElementById('invite2');
  if (inv2) inv2.onclick = () => { tap(); inviteFriends(); };
  const st = document.getElementById('start');
  if (st) st.onclick = () => { tap(); send({ t: 'start' }); };
  if (prev && prev.players.length < R.players.length) haptic('success'); // кто-то зашёл
}

function onWord(m) {
  if (m.id === myId) {
    const inp = document.getElementById('winput');
    if (m.ok) { if (inp) inp.value = ''; haptic('success'); }
    else {
      toast(m.reason); haptic('error');
      const f = document.getElementById('wform');
      if (f) { f.classList.remove('shake'); void f.offsetWidth; f.classList.add('shake'); }
    }
  } else if (m.ok) {
    const el = document.getElementById('rtyping');
    if (el) { el.textContent = '✓ ' + m.word; el.classList.add('okword'); }
  }
}

function onBoom(m) {
  const z = document.getElementById('rz');
  if (z && !calm) {
    const b = document.createElement('div');
    b.className = 'boom'; b.textContent = '💥';
    z.appendChild(b);
    setTimeout(() => b.remove(), 900);
  }
  if (m.id === myId) { haptic('error'); toast('💥 Бомба взорвалась у тебя!'); }
  else try { tg.HapticFeedback.impactOccurred('heavy'); } catch (e) {}
}

// ---------- Вкладка «Рейтинг» ----------
let topMode = 'bomb';
function renderTop() {
  $app.innerHTML = `${topBar()}
    <h2 class="h">🏆 Рейтинг</h2>
    <p class="small sub">Победы в игре с людьми. Их считает сервер — подделать нельзя.</p>
    ${modeChips(topMode, 'data-tmode')}
    <div id="toplist" class="toplist"><p class="small center">${inTelegram ? 'Загружаем…' : 'Рейтинг доступен в Telegram'}</p></div>`;
  afterTop();
  $app.querySelectorAll('[data-tmode]').forEach(b => b.onclick = () => { topMode = b.dataset.tmode; tap(); renderTop(); });
  if (!inTelegram) return;
  const mode = topMode;
  api('/api/top', { game: mode }).then(({ data }) => {
    const el = document.getElementById('toplist');
    if (!el || screen !== 'top' || mode !== topMode) return;
    const rows = data.top.map((r, i) => `<div class="trow ${r.me ? 'me' : ''}">
        <span class="tplace">${['🥇', '🥈', '🥉'][i] || i + 1}</span>${ava(r)}
        <b>${esc(r.name)}${r.me ? ' (ты)' : ''}</b><span class="twins">${r.wins} 🏆</span></div>`).join('');
    el.innerHTML = `<div class="tme">Ты: <b>${data.me.wins}</b> ${plural(data.me.wins, 'победа', 'победы', 'побед')} из ${data.me.games} ${plural(data.me.games, 'игры', 'игр', 'игр')}${data.me.place ? ` · место <b>${data.me.place}</b>` : ''}
      <span class="small"> · сейчас онлайн: ${data.online}</span></div>
      ${rows || '<p class="small center">Пока никто не побеждал — стань первым! 💣</p>'}
      <button class="primary" id="topplay">💣 Сыграть</button>`;
    document.getElementById('topplay').onclick = () => go('home');
  }).catch(() => {
    const el = document.getElementById('toplist');
    if (el) el.innerHTML = '<p class="small center">Не удалось загрузить — проверь интернет</p>';
  });
}

// Открыть экран по ссылке (#word, #profile…) или комнату по приглашению (?startapp=r_КОД)
const START = [...GAMES.map(g => g.id), 'top', 'profile', 'blitz', 'wordfree'];
// комната приходит либо в start_param (прямая ссылка), либо в ?room= (кнопка от бота)
const startParam = inTelegram && tg.initDataUnsafe && tg.initDataUnsafe.start_param || '';
const roomParam = (new URLSearchParams(location.search).get('room') || '').toUpperCase();
const inviteCode = /^r_[A-Z0-9]{5}$/.test(startParam) ? startParam.slice(2) : /^[A-Z0-9]{5}$/.test(roomParam) ? roomParam : '';
if (inviteCode) {
  S.onboarded = true; // по приглашению — сразу в комнату, без приветствия
  joinRoom(inviteCode);
} else go(START.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'home');
syncFromServer();
