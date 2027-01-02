'use strict';

// Ссылка на бота — впиши после создания бота в @BotFather, например 'https://t.me/briz_game_bot'
// Ссылка на бота: /start play — бот ответит кнопкой «Играть» (работает и без «главного приложения»)
const BOT_LINK = 'https://t.me/brizgames_bot?start=play';
// Если у бота включено главное приложение — ссылка сразу открывает игру (startapp), иначе — чат с ботом (start)
let mainApp = (() => { try { return localStorage.getItem('briz-main') === '1'; } catch (e) { return false; } })();
let botInline = (() => { try { return localStorage.getItem('briz-inline') === '1'; } catch (e) { return false; } })();
// на компьютере — через инлайн-режим бота: выбираешь чат, уходит карточка с кнопкой
const inlineShare = q => !['ios', 'android', 'android_x'].includes(tg.platform) && botInline && tg.switchInlineQuery && tg.isVersionAtLeast && tg.isVersionAtLeast('6.7')
  ? (tg.switchInlineQuery(q, ['users', 'groups']), true) : false;
// Отправить заготовленное сообщение с кнопкой; если Telegram не смог — запасной способ
function sendPrepared(id, fallback) {
  const onFail = e => { tg.offEvent('shareMessageFailed', onFail); if (!e || e.error !== 'USER_DECLINED') fallback(); };
  tg.onEvent('shareMessageFailed', onFail);
  setTimeout(() => tg.offEvent('shareMessageFailed', onFail), 120000);
  try { tg.shareMessage(id, ok => { tg.offEvent('shareMessageFailed', onFail); if (ok) { toast(t('shared')); haptic('success'); } }); }
  catch (e) { tg.offEvent('shareMessageFailed', onFail); fallback(); }
}
const BOT_START = payload => `https://t.me/brizgames_bot?${mainApp ? 'startapp' : 'start'}=${payload}`;
// Сервер Briz: сохранение прогресса и «Поделиться» картинкой (код — в папке server/)
const API_URL = 'https://briz.5-129-233-156.sslip.io';

// ---------- Telegram ----------
const tg = window.Telegram ? window.Telegram.WebApp : null;
const inTelegram = !!(tg && tg.initData);
const nativeBack = inTelegram && !!tg.isVersionAtLeast && tg.isVersionAtLeast('6.1');
if (tg) {
  try { tg.ready(); tg.expand(); } catch (e) {}
  // На весь экран (Telegram 8.0+, телефон и компьютер). Отступы сверху — под кнопки Telegram (см. --tg-*-safe-area-inset-* в style.css)
  try { if (tg.isVersionAtLeast && tg.isVersionAtLeast('8.0') && tg.requestFullscreen && !tg.isFullscreen && localStorage.getItem('briz-fs') !== '0') tg.requestFullscreen(); } catch (e) {}
  const fsClass = () => document.body && document.body.classList.toggle('fs', !!tg.isFullscreen);
  try { tg.onEvent('fullscreenChanged', fsClass); document.addEventListener('DOMContentLoaded', fsClass); fsClass(); } catch (e) {}
  try { if (tg.disableVerticalSwipes) tg.disableVerticalSwipes(); } catch (e) {} // свайп вниз не сворачивает игру (мешал попадать в поле ввода)
  try { tg.setHeaderColor('#11203a'); tg.setBackgroundColor('#11203a'); tg.setBottomBarColor && tg.setBottomBarColor('#11203a'); } catch (e) {} // шапка Telegram — в цвет Briz
}

function haptic(kind) { try { tg.HapticFeedback.notificationOccurred(kind); } catch (e) {} }
function tap() { try { tg.HapticFeedback.impactOccurred('light'); } catch (e) {} }
function setBack(show) {
  if (!nativeBack) return;
  try { show ? tg.BackButton.show() : tg.BackButton.hide(); } catch (e) {}
}
if (nativeBack) { try { tg.BackButton.onClick(() => { if (document.getElementById('sheet')) return closeSheet(); go(PARENT[screen] || 'home'); }); } catch (e) {} }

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
  if (bal) { bal.textContent = `🪙 ${coins()}`; bal.classList.remove('bump'); void bal.offsetWidth; bal.classList.add('bump'); }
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

// Темы вопросов
const QCATS = ['sci', 'chem', 'phys', 'hist', 'geo', 'art', 'film', 'music', 'sport', 'nature', 'tech', 'food', 'games', 'health'];
const qcat = c => QCATS.includes(c) ? t('qc_' + c) : c;
const QALL = typeof QDB !== 'undefined' && QDB.length ? QDB : QUIZ.map(q => Object.assign({ d: 1 }, q));
// Викторина дня: 4 лёгких, 4 средних, 2 сложных — от простого к сложному, каждый день новые
// В смешанных подборках «Игр» берём примерно треть — их в базе в разы больше, чем в других темах
const qBalanced = qs => qs.filter(q => q.c !== 'games' || hashStr(q.q) % 3 === 0);
function dailyQuiz() {
  const plan = [[1, 4], [2, 4], [3, 2]], out = [];
  for (const [d, n] of plan) {
    const all = qBalanced(quizPool()); // на языке интерфейса (русская или английская база)
    let pool = all.filter(q => q.d === d);
    if (pool.length < n) pool = all;
    const order = shuffled(pool.map((_, i) => i), rng(hashStr('quiz-order-' + d)));
    for (let k = 0; k < n; k++) out.push(pool[order[mod(issueNo() * n + k, order.length)]]);
  }
  return out;
}
// Загадываемые русские слова: большой список (extra.js), до выпуска №8 включительно — старый короткий (чтобы слово уже начатого дня не сменилось)
const WORDS_RU_ALL = typeof WORDS_RU !== 'undefined' && WORDS_RU.length > 100 ? WORDS_RU : WORDS;
function dailyWord() {
  const list = issueNo() <= 8 ? WORDS : WORDS_RU_ALL;
  const order = shuffled(list, rng(hashStr(list === WORDS ? 'word-order' : 'word-order-2')));
  return order[mod(issueNo(), order.length)];
}
// Слово дня на английском (список подгружается: wordsen.js)
// без неприличных слов (WORDS_EN_BAD в extra.js) — с выпуска №9, чтобы не сменилось слово уже идущего дня
const wordsEnOk = () => typeof WORDS_EN_BAD !== 'undefined' && WORDS_EN_BAD.length ? (() => { const b = new Set(WORDS_EN_BAD); return WORDS_EN.filter(w => !b.has(w)); })() : WORDS_EN;
function dailyWordEn() {
  const list = issueNo() <= 8 ? WORDS_EN : wordsEnOk();
  const order = shuffled(list, rng(hashStr(list === WORDS_EN ? 'word-order-en' : 'word-order-en-2')));
  return order[mod(issueNo(), order.length)];
}
// короткий текст на двух языках (остальные языки интерфейса — английский)
const L2 = (ru, en) => (LANG === 'ru' ? ru : en);
const ptsWord = n => LANG === 'ru' ? plural(n, 'очко', 'очка', 'очков') : (n === 1 ? 'point' : 'points');
const myWordLang = () => S.wordLang === 'en' || S.wordLang === 'ru' ? S.wordLang : (LANG === 'ru' ? 'ru' : 'en');
const KB_EN = ['qwertyuiop', 'asdfghjkl', 'zxcvbnm'];
// Эмодзи-кино: старые загадки + новая база (по сложности); каждый день 5 новых, от простого к сложному
// Эмодзи-кино на языке интерфейса: английские загадки — EMOJI_EN (emojidb.js), иначе русские
const EALL_RU = (() => {
  const seen = new Set(), out = [];
  for (const x of [...EMOJI.map(e => Object.assign({ d: 1 }, e)), ...(typeof EMOJI2 !== 'undefined' ? EMOJI2 : [])]) {
    const k = x.a.toLowerCase(); if (!seen.has(k)) { seen.add(k); out.push(x); }
  }
  return out;
})();
const EMOJI_EN_SET = typeof EMOJI_EN !== 'undefined' ? new Set(EMOJI_EN) : null;
const emojiAll = () => (LANG !== 'ru' && typeof EMOJI_EN !== 'undefined' && EMOJI_EN.length >= 50 ? EMOJI_EN : EALL_RU);
const emojiHasLang = () => LANG === 'ru' || emojiAll() !== EALL_RU;
function dailyEmoji() {
  const plan = [[1, 2], [2, 2], [3, 1]], out = [];
  for (const [d, n] of plan) {
    const all = emojiAll();
    let pool = all.filter(q => q.d === d);
    if (pool.length < n * 3) pool = all;
    const order = shuffled(pool.map((_, i) => i), rng(hashStr('emoji-order-' + d)));
    for (let k = 0; k < n; k++) {
      let x = pool[order[mod(issueNo() * n + k, order.length)]];
      if (out.includes(x)) x = pool[order[mod(issueNo() * n + k + 1, order.length)]];
      out.push(x);
    }
  }
  return out;
}

// ---------- Сохранение и Briz ----------
// ВНИМАНИЕ: в прототипе очки хранятся на телефоне игрока — их легко подделать.
// В настоящей версии начисление Briz будет делать сервер (наш блокчейн).
const uid = inTelegram && tg.initDataUnsafe && tg.initDataUnsafe.user ? tg.initDataUnsafe.user.id : 'guest';
const KEY = 'briz-state-v1:' + uid; // у каждого аккаунта Telegram свой прогресс
let S;
try { S = JSON.parse(localStorage.getItem(KEY)); } catch (e) { S = null; }
S = migrate(S);
// Язык интерфейса: выбранный в профиле, иначе язык Telegram, иначе английский
const tgLang = (inTelegram && tg.initDataUnsafe.user && tg.initDataUnsafe.user.language_code || navigator.language || 'ru').slice(0, 2).toLowerCase();
setLang(LANGS_ON.includes(S.lang) ? S.lang : LANGS_ON.includes(tgLang) ? tgLang : ['uk', 'be', 'kk', 'uz', 'ky', 'tg'].includes(tgLang) ? 'ru' : 'en');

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
if (!Array.isArray(S.earnQ)) S.earnQ = []; else S.earnQ = S.earnQ.filter(x => isObj(x) && typeof x.e === 'string').slice(-200);
if (typeof S.lastPlayed !== 'string' || !DAY.test(S.lastPlayed)) S.lastPlayed = null;
if (typeof S.frame !== 'string' || !/^[a-z]{1,16}$/.test(S.frame)) delete S.frame;
if (typeof S.lang !== 'string' || !/^[a-z]{2}$/.test(S.lang)) delete S.lang;
// Магазин: купленное и надетое. paid — сколько заплачено за каждую вещь (цены могут меняться)
delete S.spent;
S.paid = isObj(S.paid) ? S.paid : {};
for (const k of Object.keys(S.paid)) if (!/^[a-z]{1,8}:[a-z]{1,16}$/.test(k)) delete S.paid[k]; else S.paid[k] = Math.min(int(S.paid[k]), 10000);
S.owned = Array.isArray(S.owned) ? [...new Set(S.owned.filter(x => typeof x === 'string' && /^[a-z]{1,8}:[a-z]{1,16}$/.test(x)))].slice(0, 300) : [];
const eq = isObj(S.eq) ? S.eq : {};
S.eq = {};
for (const k of ['heart', 'tile', 'chess']) if (typeof eq[k] === 'string' && /^[a-z]{1,16}$/.test(eq[k])) S.eq[k] = eq[k];
if (typeof S.wlang !== 'string' || !/^[a-z]{2}$/.test(S.wlang)) delete S.wlang;
for (const k of Object.keys(S.days)) {
  const d = S.days[k];
  if (!DAY.test(k) || !isObj(d)) { delete S.days[k]; continue; }
  for (const g of ['quiz', 'emoji']) {
    if (!isObj(d[g])) { delete d[g]; continue; }
    const marks = Array.isArray(d[g].marks) ? d[g].marks.slice(0, 10).map(m => (m ? 1 : 0)) : [];
    d[g] = { i: Math.min(int(d[g].i), 10), correct: Math.min(int(d[g].correct), 10), marks, done: d[g].done === true,
             deadline: ms(d[g].deadline), deadlineFor: int(d[g].deadlineFor) };
  }
  for (const [g, re] of [['word', /^[а-яё]{5}$/], ['worden', /^[a-z]{5}$/]]) {
    if (isObj(d[g])) {
      const guesses = Array.isArray(d[g].guesses) ? d[g].guesses.filter(w => typeof w === 'string' && re.test(w)).slice(0, 6) : [];
      d[g] = { guesses, done: d[g].done === true, won: d[g].won === true };
    } else delete d[g];
  }
  if (d.bonus !== undefined) d.bonus = int(d.bonus);
  if (d.solo !== undefined) d.solo = Math.min(int(d.solo), 20);
  for (const x of Object.keys(d)) if (!['quiz', 'emoji', 'word', 'worden', 'bonus', 'solo'].includes(x)) delete d[x];
}
S.arcade = isObj(S.arcade) ? { blitz: int(S.arcade.blitz), wordWins: int(S.arcade.wordWins), tquiz: Math.min(int(S.arcade.tquiz), 10), emoji: Math.min(int(S.arcade.emoji), 10) } : { blitz: 0, wordWins: 0, tquiz: 0, emoji: 0 };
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
  catch (e) { if (!saveWarned) { saveWarned = true; toast(L2('⚠️ Не получается сохранить прогресс', '⚠️ Can\'t save progress')); } }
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
  // баланс Briz — с сервера (applyEarned), из сохранений не берём
  a.owned = [...new Set([...a.owned, ...b.owned])];
  for (const k of Object.keys(b.paid || {})) a.paid[k] = Math.max(a.paid[k] || 0, b.paid[k]);
  if (b.updatedAt > a.updatedAt) a.eq = Object.assign({}, a.eq, b.eq);
  for (const k of Object.keys(b.days)) {
    const da = a.days[k] || (a.days[k] = {}), db = b.days[k];
    for (const g of ['quiz', 'word', 'worden', 'emoji']) if (db[g] && (!da[g] || progressOf(db[g]) > progressOf(da[g]))) da[g] = db[g];
    if (db.bonus) da.bonus = Math.max(da.bonus || 0, db.bonus);
    if (db.solo) da.solo = Math.max(da.solo || 0, db.solo);
  }
  if ((b.lastPlayed || '') > (a.lastPlayed || '') || (b.lastPlayed === a.lastPlayed && b.streak > a.streak)) {
    a.lastPlayed = b.lastPlayed; a.streak = b.streak;
  }
  a.bestStreak = Math.max(a.bestStreak, b.bestStreak);
  a.arcade.blitz = Math.max(a.arcade.blitz, b.arcade.blitz);
  a.arcade.wordWins = Math.max(a.arcade.wordWins, b.arcade.wordWins);
  a.arcade.tquiz = Math.max(a.arcade.tquiz || 0, b.arcade.tquiz || 0);
  a.arcade.emoji = Math.max(a.arcade.emoji || 0, b.arcade.emoji || 0);
  for (const f of ['perfectQuiz', 'onboarded', 'wordTutorial', 'bestStreakFixed']) a[f] = !!(a[f] || b[f]);
  for (const f of ['frame', 'lang', 'wlang']) if (b[f] && (b.updatedAt > a.updatedAt || !a[f])) a[f] = b[f];
}
function applyRemote(remote) {
  if (!remote || typeof remote !== 'object') return;
  const before = JSON.stringify(S);
  mergeState(S, migrate(remote));
  if (JSON.stringify(S) === before) return;
  if (S.lang && S.lang !== LANG) setLang(S.lang);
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
  }).catch(st => { syncing = false; if (st === 401) return authExpired(); setTimeout(syncFromServer, 20000); });
}
document.addEventListener('visibilitychange', () => {
  if (document.hidden) { if (pushTimer) pushNow(true); }
  else syncFromServer();
});
window.addEventListener('online', () => { if (synced) pushNow(); else syncFromServer(); });

function today() { const k = dayKey(); if (!S.days[k]) S.days[k] = {}; return S.days[k]; }
// Briz за одиночные игры: не больше 20 в день (чтобы нельзя было бесконечно «фармить»)
const SOLO_CAP = 20;
function soloAward(n, unlimited) {
  const d = today();
  if (unlimited) { earn('wordfree', n); return n; } // «Слово без лимита» — свой лимит на сервере
  const k = Math.max(0, Math.min(n, SOLO_CAP - (d.solo || 0)));
  if (!k) return 0;
  d.solo = (d.solo || 0) + k; earn('solo', k);
  return k;
}
// Сколько Briz можно потратить: заработано минус потрачено в магазине
const coins = () => Math.max(0, S.balance - spentOn());
// Цены, по которым вещи продавались до 14.12.2026 (для старых покупок без записи о цене)
const OLD_PRICES = { 'frame:ice': 60, 'frame:sakura': 80, 'frame:toxic': 100, 'frame:space': 150, 'frame:rainbow': 200,
  'heart:orange': 15, 'heart:yellow': 15, 'heart:green': 15, 'heart:blue': 15, 'heart:purple': 15, 'heart:star': 40, 'heart:bolt': 40,
  'heart:pizza': 40, 'heart:flower': 40, 'heart:cat': 60, 'heart:gem': 60, 'heart:fire': 80, 'heart:crown': 100,
  'tile:candy': 40, 'tile:ice': 40, 'tile:neon': 40, 'tile:pixel': 60, 'tile:gold': 80, 'tile:lava': 80, 'tile:matrix': 100,
  'bomb:dyn': 30, 'bomb:egg': 30, 'bomb:melon': 40, 'bomb:pumpkin': 40, 'bomb:ball': 40, 'bomb:alien': 60, 'bomb:planet': 80, 'bomb:dragon': 120, 'bomb:ufo': 150,
  'boom:tomato': 30, 'boom:party': 40, 'boom:fireworks': 40, 'boom:volcano': 60, 'boom:comet': 60, 'boom:rainbow': 60, 'boom:ghost': 80, 'boom:skull': 100, 'boom:star': 120 };
function spentOn() { // сумма реально заплаченного — одинакова на всех устройствах
  let sum = 0;
  for (const key of S.owned) sum += S.paid[key] !== undefined ? S.paid[key] : (OLD_PRICES[key] || 0);
  return sum;
}
function award(n, el, src) { earn(src || 'quiz', n); floatReward(n, el); }
// ---------- Briz считает сервер ----------
// Здесь баланс меняется сразу (чтобы было видно), а событие уходит на сервер. Сервер проверяет лимиты
// и присылает свой итог — он и главный. Неотправленные события ждут связи в S.earnQ.
function earn(src, n) {
  if (!(n >= 0)) return;
  if (n) S.balance += n;
  (S.earnQ = S.earnQ || []).push({ e: (Date.now().toString(36) + Math.random().toString(36).slice(2, 8)).slice(0, 20), s: src, n, d: dayKey() });
  S.earnQ = S.earnQ.slice(-200);
  save(); flushEarn();
}
function flushEarn() {
  if (S.earnQ && S.earnQ.length && wsOpen && ws && ws.readyState === 1) ws.send(JSON.stringify({ t: 'earn', list: S.earnQ.slice(0, 10) })); // небольшими пачками
}
function applyEarned(total) { // итог сервера + то, что ещё не дошло
  const pending = (S.earnQ || []).reduce((a, x) => a + (x.n || 0), 0);
  S.balance = Math.max(0, total + pending);
  try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {}
  const hb = document.getElementById('homebal'), b = document.getElementById('bal');
  if (hb) hb.textContent = '🪙 ' + coins();
  if (b) b.textContent = '🪙 ' + coins();
}

function streakNow() {
  const y = new Date(); y.setDate(y.getDate() - 1);
  return (S.lastPlayed === dayKey() || S.lastPlayed === dayKey(y)) ? S.streak : 0;
}
function markPlayed() { // вызывается, когда доиграна любая игра (с 2.01.2027: не только игра дня, но и одиночная, и с друзьями)
  const k = dayKey();
  if (S.lastPlayed === k) return;
  const y = new Date(); y.setDate(y.getDate() - 1);
  S.streak = S.lastPlayed === dayKey(y) ? S.streak + 1 : 1;
  S.lastPlayed = k;
  S.bestStreak = Math.max(S.bestStreak || 0, S.streak);
  earn('day', 0); // сервер отмечает день в серии
  save();
}

// ---------- Навигация ----------
const GAMES = [
  { id: 'quiz', icon: '🧠', get title() { return t('g_quiz'); }, get sub() { return t('g_quiz_sub'); }, max: 12 },
  { id: 'word', icon: '🔤', get title() { return t('g_word'); }, get sub() { return t('g_word_sub'); }, max: 8 },
  { id: 'emoji', icon: '🎬', get title() { return t('g_emoji'); }, get sub() { return t('g_emoji_sub'); }, max: 5 },
];
// «Слово дня» — на выбранном языке (word или worden)
const dayGame = (d, id) => d[id === 'word' && myWordLang() === 'en' ? 'worden' : id];
const isDone = id => !!(dayGame(today(), id) && dayGame(today(), id).done);

let screen = 'home', firstViewSent = false;
let cleanup = null;
let currentDay = dayKey();
// Если за время игры наступила полночь — начинаем новый день с главного экрана
// Аркаду и профиль смена дня не прерывает — только ежедневные игры
const DAILY = ['quiz', 'word', 'emoji'];
function dayChanged() {
  if (dayKey() === currentDay) return false;
  currentDay = dayKey();
  if (!DAILY.includes(screen)) return false;
  toast(t('new_day'));
  go('home');
  return true;
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) dayChanged(); });
// Вкладки внизу и куда ведёт «Назад» из каждой игры
// Розыгрыши: вкладка 🎁 всегда; когда розыгрыша нет — «Пока розыгрышей нет, подпишись на канал» (решение владельца 1.01.2027)
const GW = { end: Date.UTC(2026, 11, 31, 21), hideAt: Date.UTC(2027, 0, 3, 21),
  prizes: [{ img: 'img/gw/stocking.png', name: 'Xmas Stocking' }, { img: 'img/gw/snakebox.png', name: 'Snake Box' }] };
const gwOn = () => Date.now() < GW.hideAt;
const TABS = [['home', '🎮', 'tab_play'], ['friends', '👥', 'tab_friends'], ['giveaway', '🎁', 'tab_gw'], ['top', '🏆', 'tab_top'], ['shop', '🛒', 'tab_shop'], ['profile', '👤', 'tab_profile']]; // конкурсы — баннер на главной и кнопка в профиле
const PARENT = { quiz: 'home', word: 'home', emoji: 'home', blitz: 'home', wordfree: 'home', tquiz: 'home', emojifree: 'home', contests: 'profile', mod: 'profile', room: 'home', lies: 'home', groups: 'home', detective: 'home', about: 'home', aboutnew: 'about', aboutplay: 'home' };
const $tabs = document.getElementById('tabs');
// Значки вкладок: «Друзья» — цветная плитка, «Профиль» — твоя аватарка в рамке
function tabIcon(id, ic) {
  const TI = { home: ['play', '#2f8cff'], friends: ['friends', '#ff8a1f'], giveaway: ['gift', '#ff3b55'], top: ['top', '#9b3dff'], shop: ['shop', '#22d3c5'] }[id];
  if (TI) return `<i class="noico tabico tabimg" style="--tc:${TI[1]}"><img src="img/tab/${TI[0]}.png" alt="" draggable="false"></i>`;
  if (id === 'profile') {
    const u = inTelegram && tg.initDataUnsafe.user;
    const nm = myNick || (u && u.first_name) || '?';
    return `<i class="noico tabico">${ava({ id: myTgId, av: myAv, name: nm, frame: S.frame || 'breeze' }, 'tabava')}</i>`;
  }
  return ic;
}
function renderTabs(name) {
  const show = TABS.some(t => t[0] === name);
  $tabs.hidden = !show;
  document.body.classList.toggle('has-tabs', show);
  if (show) $tabs.innerHTML = TABS.map(([id, ic, key]) =>
    `<button class="tab ${id === name ? 'on' : ''}" data-go="${id}" ${id === name ? 'aria-current="page"' : ''}><span>${tabIcon(id, ic)}</span>${key === 'tab_gw' ? L2('Розыгрыш', 'Giveaway') : t(key)}${id === 'friends' && FR.incoming.length ? `<em class="badge">${FR.incoming.length}</em>` : ''}</button>`).join('');
}
$tabs.addEventListener('click', e => {
  const b = e.target.closest('[data-go]');
  if (b && b.dataset.go !== screen) { tap(); go(b.dataset.go); }
});

var screenAt = 0; // когда открыли текущий экран — для «сколько пробыл»
// Аналитика (решение владельца 2.01.2027 — собирать как можно больше, чтобы улучшать игру): каждое нажатие, сворачивание, ошибки
(function analytics() {
  let lastClick = 0, hiddenAt = 0;
  const label = el => {
    if (el.id) return '#' + el.id;
    for (const k of Object.keys(el.dataset || {})) return k + '=' + String(el.dataset[k]).slice(0, 20);
    return (el.getAttribute('aria-label') || el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 28) || el.className.split(' ')[0] || el.tagName;
  };
  document.addEventListener('click', e => {
    const el = e.target.closest && e.target.closest('button, a, [data-go], [role="button"], .press, .chip, label, input[type="checkbox"]');
    if (!el) return;
    const now = Date.now(); if (now - lastClick < 150) return; lastClick = now;
    track('click', typeof screen === 'string' ? screen : '', label(el));
  }, true);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { hiddenAt = Date.now(); track('hide', screen, { sec: screenAt ? Math.round((Date.now() - screenAt) / 1000) : 0 }); }
    else { track('show', screen, { away: hiddenAt ? Math.round((Date.now() - hiddenAt) / 1000) : 0 }); }
  });
  let errs = 0;
  window.addEventListener('error', e => { if (errs++ < 5) track('err', screen, String(e.message || '').slice(0, 150) + ' @' + String(e.lineno || '')); });
  window.addEventListener('unhandledrejection', e => { if (errs++ < 5) track('err', screen, 'promise: ' + String((e.reason && e.reason.message) || e.reason || '').slice(0, 140)); });
})();
function go(name) {
  const same = name === screen; // перерисовка того же экрана (выбрал уровень и т.п.) — не прыгаем наверх
  if (!same) closeSheet(); // перерисовка того же экрана шторку не закрывает
  if (cleanup) { const c = cleanup; cleanup = null; c(name); } // cleanup знает, куда уходим
  if (!same && screen && screenAt) { const sec = Math.round((Date.now() - screenAt) / 1000); if (sec >= 1) track('leave', screen, { sec, to: name }); }
  if (!same || !screenAt) screenAt = Date.now();
  if (!same || !firstViewSent) track('view', name === 'arcade' ? 'home' : name);
  firstViewSent = true;
  screen = name;
  $app.dataset.screen = name === 'arcade' ? 'home' : name; // на компьютере ширина зависит от экрана (см. style.css)
  const y = window.scrollY;
  setBack(!!PARENT[name]);
  if (!same) { window.scrollTo(0, 0); $app.classList.remove('enter'); void $app.offsetWidth; $app.classList.add('enter'); }
  if (name === 'arcade') name = screen = 'home'; // старое имя вкладки
  ({ home: renderHome, giveaway: renderGiveaway, contests: renderContests, lies: renderLies, detective: renderDetective, about: renderAbout, aboutnew: renderAboutNew, aboutplay: renderAboutPlay, tquiz: renderTquiz, emojifree: renderEmojiFree, mod: renderMod, groups: renderGroups, friends: renderFriends, shop: renderShop, top: renderTop, room: renderRoom, profile: renderProfile, quiz: renderQuiz, emoji: renderEmoji, blitz: renderBlitz,
     word: () => renderWord(false), wordfree: () => renderWord(true) })[name]();
  renderTabs(name);
  if (same) window.scrollTo(0, y);
  if (name === 'home' && !same) { giftAskHold = false; setTimeout(maybeGiftAsk, 900); } // вернулись на главную после игры — можно предложить
}
$app.addEventListener('click', e => {
  const b = e.target.closest('[data-go]');
  if (b) { tap(); go(b.dataset.go); }
});

// Верхняя полоска на экранах игр: «Назад» (вне Telegram) и баланс
const gameBar = () => `<div class="gamebar">
  ${nativeBack ? '<span></span>' : `<button class="back" data-go="${PARENT[screen] || 'home'}">${t('back')}</button>`}
  <span class="pill" id="bal">🪙 ${coins()}</span></div>`;

// Кнопка «Дальше» на экране результата — к следующей несыгранной игре
function nextButton() {
  const g = GAMES.find(x => !isDone(x.id));
  return g
    ? `<button class="secondary" data-go="${g.id}">${t('next', { g: g.icon + ' ' + g.title })}</button>`
    : `<button class="secondary" data-go="home">${t('day_done')}</button>`;
}

// card — данные для картинки: { game, score, rank, rows: ['ggr…'], accent: '#rrggbb' }
function share(text, card) {
  if (card && inTelegram && tg.shareMessage && tg.isVersionAtLeast && tg.isVersionAtLeast('8.0')) {
    const btn = document.getElementById('share');
    if (btn) { btn.disabled = true; btn.textContent = t('share_wait'); }
    const done = () => { if (btn) { btn.disabled = false; btn.textContent = t('share'); } };
    api('/api/share', Object.assign({ caption: text.split('\n')[0] + '\n' + t('share_cap') }, card))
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
  if (navigator.clipboard) navigator.clipboard.writeText(full).then(() => toast(t('copied')), () => toast(t('copy_fail')));
  else toast(t('share_fail'));
}

// Логотип: стеклянная плитка с неоновыми волнами (как на эскизе)
const LOGO = `<svg class="mark" viewBox="0 0 64 64" aria-hidden="true">
  <defs>
    <linearGradient id="bzg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1f5fff"/><stop offset=".55" stop-color="#0b9fe0"/><stop offset="1" stop-color="#16f2e2"/></linearGradient>
    <linearGradient id="bzs" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".5"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <clipPath id="bzc"><rect x="4" y="4" width="56" height="56" rx="17"/></clipPath>
    <filter id="bzglow" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="1.8" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  </defs>
  <rect x="4" y="4" width="56" height="56" rx="17" fill="url(#bzg)"/>
  <g clip-path="url(#bzc)"><path d="M4 47c12-6 24 2 36 4s16-1 20-3v-4c-6 4-12 5-20 3S16 40 4 43z" fill="#7ff4ff" opacity=".28"/>
  <path d="M8 21c6-11 18-15 34-13 7 1 12 4 15 8-12-5-30-6-49 5z" fill="url(#bzs)"/></g>
  <rect x="4.6" y="4.6" width="54.8" height="54.8" rx="16.4" fill="none" stroke="#b5fbff" stroke-opacity=".75" stroke-width="1.2"/>
  <g filter="url(#bzglow)" fill="none" stroke-linecap="round">
    <path d="M15 31c5-6 11-8 17-4s11 6 17-2" stroke="#e8fdff" stroke-opacity=".9" stroke-width="5"/>
    <path d="M14 42c5-6 11-8 18-4s12 6 18-2" stroke="#fff" stroke-width="6"/>
  </g></svg>`;

// ---------- Шапка вкладок: логотип, баланс, серия ----------
let shownBalance = null; // какой баланс видели в прошлый раз — чтобы анимировать рост
let weekOpen = false;    // раскрыта ли неделя серии (по нажатию на 🔥)

function streakLine(st, inWeek) { // «🔥 2 дня подряд · завтра +5 Briz»
  const next = (st <= 7 ? [[2, 3], [3, 5], [7, 15]] : [[7, 15]]).find(([d]) => d > inWeek); // +3 и +5 — только в первую неделю
  const rest = !next ? t('bonus_got') : next[0] - inWeek === 1 ? L2(`завтра +${next[1]} Briz`, `tomorrow +${next[1]} Briz`)
    : L2(`ещё ${next[0] - inWeek} ${t_n('days', next[0] - inWeek)} до +${next[1]} Briz`, `${next[0] - inWeek} more days to +${next[1]} Briz`);
  return t('streak_line', { n: st, days: t_n('days', st), rest });
}
function topBar() {
  const st = streakNow();
  const inWeek = st === 0 ? 0 : (st % 7 || 7);
  const playedToday = S.lastPlayed === dayKey();
  return `<header class="top">
      <div class="logo">${LOGO}<span class="logo-text">Briz</span></div>
      <div class="chips">
        <span class="chip" id="homebal">🪙 ${shownBalance ?? coins()}</span>
        <button class="chip" id="streakchip" aria-expanded="${weekOpen}" aria-label="${t('streak_aria', { n: st })}">
          <span class="${playedToday ? 'fire' : 'fire off'}">🔥</span> ${st}</button>
        <button class="chip langchip" id="langchip" aria-label="${t('ui_lang')}">${langFlag(LANG)}</button>
      </div>
    </header>
    <section class="week" id="week" ${weekOpen ? '' : 'hidden'}>
      <b class="wk-title">${L2('🔥 Серия дней', '🔥 Day streak')}</b>
      <p class="small wk-hint">${L2('Сыграй любую игру — с друзьями, одну или игру дня — и день засчитан. Подарки: 2-й день +3 Briz, 3-й +5, 7-й +15. Пропустил день — серия начинается заново.', 'Play any game — with friends, solo or a daily one — and the day counts. Gifts: day 2 +3 Briz, day 3 +5, day 7 +15. Miss a day and the streak starts over.')}</p>
      <div class="dots">${Array.from({ length: 7 }, (_, i) =>
        `<span class="dot ${i < inWeek ? 'on' : ''}">${(st <= 7 ? { 1: '+3', 2: '+5', 6: '🎁' } : { 6: '🎁' })[i] || ''}</span>`).join('')}</div>
      <div class="small">${streakLine(st, inWeek)}</div>
    </section>`;
}

// Язык интерфейса: сменить в любой момент (кнопка с флагом вверху) или выбрать при первом запуске
function setUiLang(v) {
  if (!LANGS_ON.includes(v)) return;
  S.lang = v; setLang(v); save(); haptic('success'); closeSheet(); go(screen);
}
function openLangSheet() {
  openSheet('🌐 ' + t('ui_lang'), `<div class="langpick">${LANGS_ON.map(l => `<button class="${l === LANG ? 'primary' : 'secondary'}" data-uil="${l}">${langFlag(l)} ${(LANGS.find(x => x[0] === l) || ['', '', l])[2]}</button>`).join('')}</div>`,
    el => el.querySelectorAll('[data-uil]').forEach(b => b.onclick = () => setUiLang(b.dataset.uil)));
}
function afterTop() {
  const lc = document.getElementById('langchip');
  if (lc) lc.onclick = () => { tap(); openLangSheet(); };
  const chip = document.getElementById('streakchip'), wk = document.getElementById('week');
  chip.onclick = () => { weekOpen = !weekOpen; wk.hidden = !weekOpen; chip.setAttribute('aria-expanded', weekOpen); tap(); };
  // Баланс «докручивается» до нового значения
  const from = shownBalance ?? coins(), to = coins(), hb = document.getElementById('homebal');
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
  bomb: { icon: '💣', get title() { return t('mode_bomb'); }, get rule() { return t('rule_bomb'); } },
  chain: { icon: '🔗', get title() { return t('mode_chain'); }, get rule() { return t('rule_chain'); } },
  anagram: { icon: '🔀', get title() { return t('mode_anagram'); }, get rule() { return t('rule_anagram'); } },
  quiz: { icon: '🧠', get title() { return t('mode_quiz'); }, get rule() { return t('rule_quiz'); } },
  math: { icon: '🧮', get title() { return t('mode_math'); }, get rule() { return t('rule_math'); } },
  draw: { icon: '🎨', get title() { return L2('Крокодил', 'Draw & guess'); }, get rule() { return L2('Один рисует загаданное слово, остальные угадывают в поле ввода. Кто угадал быстрее — больше очков, художнику — очки за каждого угадавшего. Рисуют все по очереди.', 'One player draws a secret word, everyone else guesses. Faster guesses score more, and the artist scores for every correct guess. Everyone takes turns drawing.'); } },
  chess: { icon: '♟️', get title() { return t('mode_chess'); }, get rule() { return t('rule_chess'); } },
};
// 3D-иконки игр (img/gi, от владельца 26.12): маленькие — webp 128, крупные для комнаты — png 256
const GI = { draw: 'crocodile', quiz: 'quiz', bomb: 'bomb', anagram: 'anagrams', chain: 'chain', math: 'math', chess: 'chess' };
const GI_DAILY = { quiz: 'daily-quiz', word: 'daily-word', emoji: 'daily-cinema' };
const gi = (name, cls) => `<img class="gi ${cls || ''}" src="img/gi/${name}.webp" alt="" draggable="false">`;
const giMode = (mode, cls) => GI[mode] ? gi(GI[mode], cls) : (MODES[mode] || MODES.bomb).icon;
const giBig = name => `<img class="gi big" src="img/gi/l/${name}.png" alt="" draggable="false">`;
const giHead = (name, text) => `<span class="gih">${gi(name)}${String(text).replace(/^\S+\s/, '')}</span>`; // заголовок: иконка вместо эмодзи
let mpMode = ['bomb', 'chain', 'draw', 'anagram', 'quiz', 'math', 'chess'].includes(S.mpMode) ? S.mpMode : 'draw';
const WORD_MODES = ['bomb', 'chain', 'draw', 'anagram', 'quiz', 'math'];   // словесные режимы (карточка «Бомба»)
const LEVELS = ['easy', 'normal', 'hard'];                // уровень «Бомбы» и «Цепочки»
const TCS = ['1+0', '3+2', '5+0', '10+0'];                // время шахматной партии
const myLevel = () => LEVELS.includes(S.level) ? S.level : 'normal';
const myBotLv = () => LEVELS.includes(S.botLevel) ? S.botLevel : 'easy';
// своё фото — прямо из данных Telegram (быстрее и работает, даже если сервер не смог его взять)
const myPhoto = (() => { try { const u = tg && tg.initDataUnsafe && tg.initDataUnsafe.user; return u && /^https:\/\/t\.me\/i\/userpic\//.test(u.photo_url || '') ? u.photo_url : ''; } catch (e) { return ''; } })();
// своё фото из Telegram; если не загрузилось — пробуем фото с сервера, потом буква
const myPhotoImg = sig => `<img class="avimg" src="${esc(myPhoto)}" alt="" referrerpolicy="no-referrer" data-alt="${sig && myTgId ? esc(`${API_URL}/avatar/${encodeURIComponent(myTgId)}?s=${encodeURIComponent(sig)}&v=3`) : ''}" onerror="if(this.dataset.alt){this.src=this.dataset.alt;this.dataset.alt=''}else this.remove()">`;
// Флаг страны из кода (RU → 🇷🇺)
const flagOf = cc => /^[A-Z]{2}$/.test(cc || '') ? String.fromCodePoint(...[...cc].map(c => 0x1F1A5 + c.charCodeAt(0))) : '';
let myCc = '', myCcHide = false, myCcManual = false;
const parseTc = v => { const m = /^(\d{1,2})\+(\d{1,2})$/.exec(v || ''); return m && +m[1] >= 1 && +m[1] <= 60 && +m[2] <= 30 ? `${+m[1]}+${+m[2]}` : null; };
const myTc = () => parseTc(S.chessTc) || '5+0';
const tcLabel = v => TCS.includes(v) ? t('tc_' + v.replace('+', '_')) : `${v.split('+')[0]} ${t('tc_min')}${+v.split('+')[1] ? ' + ' + v.split('+')[1] + ' ' + t('b_sec') : ''}`;
// ряд выбора времени: готовые варианты + «Своё»
const tcChips = (cur, attr, disabled) => chips(TCS.includes(cur) ? TCS : [...TCS, cur], cur, attr, v => '⏱ ' + tcLabel(v), disabled)
  .replace(/<\/div>$/, disabled ? '</div>' : `<button class="mchip lvlchip" data-tccustom="${attr}">⚙️ ${t('tc_custom')}</button></div>`);
function pickCustomTc(cur, onPick) {
  let [m, i] = cur.split('+').map(Number);
  const draw = el => { el.querySelector('#tcm').textContent = m; el.querySelector('#tci').textContent = i; };
  openSheet('⏱ ' + t('tc_custom'), `<div class="tcpick">
      <div class="tcrow"><span>${t('tc_minutes')}</span><button class="stp" data-d="m-">−</button><b id="tcm"></b><button class="stp" data-d="m+">+</button></div>
      <div class="tcrow"><span>${t('tc_inc')}</span><button class="stp" data-d="i-">−</button><b id="tci"></b><button class="stp" data-d="i+">+</button></div>
    </div><button class="primary big" id="tcok">${t('tc_ok')}</button>`, el => {
    draw(el);
    el.querySelectorAll('[data-d]').forEach(b => b.onclick = () => {
      tap(); const d = b.dataset.d;
      if (d === 'm+') m = Math.min(60, m + (m >= 10 ? 5 : 1)); if (d === 'm-') m = Math.max(1, m - (m > 10 ? 5 : 1));
      if (d === 'i+') i = Math.min(30, i + 1); if (d === 'i-') i = Math.max(0, i - 1);
      draw(el);
    });
    el.querySelector('#tcok').onclick = () => { closeSheet(); onPick(`${m}+${i}`); };
  });
}
const chips = (list, cur, attr, label, disabled) => `<div class="modes setchips" role="radiogroup">${list.map(v =>
  `<button class="mchip lvlchip ${v === cur ? 'on' : ''}" ${attr}="${v}" role="radio" aria-checked="${v === cur}" ${disabled ? 'disabled' : ''}>${label(v)}</button>`).join('')}</div>`;
const langFlag = l => (LANGS.find(x => x[0] === l) || ['', '🌐'])[1];
// Кнопка выбора языка (в стиле приложения) — открывает нижнюю шторку со списком
const langSelect = (cur, id, disabled) => {
  const l = LANGS.find(x => x[0] === cur) || LANGS[0];
  return `<button class="langbtn" id="${id}" data-cur="${l[0]}" ${disabled ? 'disabled' : ''}>${l[1]} ${l[2]}${disabled ? '' : ' <i>▾</i>'}</button>`;
};
function bindLang(id, onPick) {
  const b = document.getElementById(id);
  if (b) b.onclick = () => { tap(); pickLang(b.dataset.cur, onPick); };
}
function pickLang(cur, onPick) {
  openSheet(t('lang_pick'), LANGS.filter(l => LANGS_ON.includes(l[0])).map(([c, f, n]) =>
    `<button class="sheet-opt ${c === cur ? 'on' : ''}" data-v="${c}"><span>${f}</span>${n}${c === cur ? '<i>✓</i>' : ''}</button>`).join(''),
  el => el.querySelectorAll('[data-v]').forEach(o => o.onclick = () => { closeSheet(); onPick(o.dataset.v); }));
}
const wordLang = () => LANGS_ON.includes(S.wlang) ? S.wlang : LANG; // язык слов — по умолчанию как интерфейс

// ---------- Нижняя шторка (выбор языка, друзья, приглашения) ----------
function openSheet(title, html, bind) {
  closeSheet();
  if (nativeBack) { try { tg.BackButton.show(); } catch (e) {} }
  const d = document.createElement('div');
  d.className = 'sheet-wrap'; d.id = 'sheet';
  d.innerHTML = `<div class="sheet" role="dialog" aria-modal="true" aria-label="${esc(title)}">
    <div class="sheet-grip"></div><div class="sheet-title">${title}</div><div class="sheet-body">${html}</div></div>`;
  d.onclick = e => { if (e.target === d) closeSheet(); };
  document.body.appendChild(d);
  if (bind) bind(d);
}
function closeSheet() {
  const d = document.getElementById('sheet');
  if (!d) return;
  if (rankedWait && d.querySelector('#rkcancel')) { send({ t: 'rq_leave' }); rankedWait = null; } // закрыли поиск — выходим из очереди
  d.remove();
  setBack(!!PARENT[screen]); // вернуть кнопку «Назад» как была
  if (screen === 'home' && !giftAskHold) setTimeout(maybeGiftAsk, 700); // окно подарков ждало, пока закроют другую шторку
}

// Аватарка из Telegram (сервер берёт её у бота); если фото нет — остаётся буква
const avaImg = (id, sig) => inTelegram && id && sig ? `<img class="avimg" src="${API_URL}/avatar/${encodeURIComponent(id)}?s=${encodeURIComponent(sig)}&v=3" alt="" loading="lazy" onerror="this.remove()">` : '';
let myNick = (() => { try { return localStorage.getItem('briz-nick') || ''; } catch (e) { return ''; } })(); // ник в игре
let myAv = (() => { try { return localStorage.getItem('briz-av') || ''; } catch (e) { return ''; } })(); // подпись ссылки на мою аватарку
const IOS = (tg && tg.platform === 'ios') || /iPhone|iPad|iPod/.test(navigator.userAgent);
const myTgId = inTelegram && tg.initDataUnsafe.user ? tg.initDataUnsafe.user.id : null;
let openRooms = [];
const modeChips = (cur, attr, disabled) => `<div class="modes-lbl small">${t('pick_game')}</div><div class="modes gamegrid" role="radiogroup" aria-label="${t('pick_game')}">${Object.entries(MODES).filter(([id]) => WORD_MODES.includes(id)).map(([id, m]) =>
  `<button class="mchip ${id === cur ? 'on' : ''}" ${attr}="${id}" role="radio" aria-checked="${id === cur}" ${disabled ? 'disabled' : ''}><span class="mci">${giMode(id)}</span><span>${m.title}</span></button>`).join('')}</div>`;

// Игры с друзьями на главной: выбрал игру — и одна кнопка. Настройки — в комнате у ведущего
const HOME_MODES = ['bomb', 'chain', 'draw', 'anagram', 'quiz', 'math', 'chess'];
// «Найти игру»: быстрый поиск, рейтинговая игра и открытые комнаты — в одной шторке
function openFind() {
  openSheet(noEmo(t('open_rooms')), `<div id="openrooms"></div>`);
  drawOpenRooms();
  if (inTelegram) send({ t: 'rooms' });
}
// Шахматы с ботом: уровень и время — в шторке
function openBotSheet() {
  const draw = el => {
    el.querySelector('.sheet-body').innerHTML = `
      <div class="setrow"><span class="small">🤖 ${t('bot_lvl')}</span>${chips(LEVELS, myBotLv(), 'data-botlv', v => t('lvl_' + v))}</div>
      <div class="setrow"><span class="small">${t('tc_label')}</span>${tcChips(myTc(), 'data-tc')}</div>
      <button class="primary big" id="botgo">▶ ${t('vs_bot')}</button>`;
    el.querySelectorAll('[data-botlv]').forEach(b => b.onclick = () => { tap(); S.botLevel = b.dataset.botlv; save(); draw(el); });
    el.querySelectorAll('[data-tc]').forEach(b => b.onclick = () => { tap(); S.chessTc = b.dataset.tc; save(); draw(el); });
    el.querySelectorAll('[data-tccustom]').forEach(b => b.onclick = () => { tap(); pickCustomTc(myTc(), v => { S.chessTc = v; save(); openBotSheet(); }); });
    el.querySelector('#botgo').onclick = () => { tap(); closeSheet(); botGame(); };
  };
  openSheet('♟️ ' + t('vs_bot'), '', draw);
}

function renderHome() {
  currentDay = dayKey(); // главный экран и так рисует новый день — без повторного перехода
  const d = Object.assign({}, today(), { word: dayGame(today(), 'word') });
  const status = {
    quiz: d.quiz && d.quiz.done ? `${d.quiz.correct}/10` : d.quiz && d.quiz.i ? `${d.quiz.i}/10` : null,
    word: d.word && d.word.done ? (d.word.won ? `${d.word.guesses.length}/6` : L2('мимо', 'miss')) : d.word && d.word.guesses.length ? `${d.word.guesses.length}/6` : null,
    emoji: d.emoji && d.emoji.done ? `${d.emoji.correct}/5` : d.emoji && d.emoji.i ? `${d.emoji.i}/5` : null,
  };
  const doneCount = GAMES.filter(g => isDone(g.id)).length;
  // приветствие новичка убрано (совет GPT + Qwen, 26.12): сразу видно, во что играть
  if (!HOME_MODES.includes(mpMode)) mpMode = 'draw';
  const m = MODES[mpMode];
  const solo = [
    ['blitz', gi('blitz'), t('blitz'), S.arcade.blitz ? '🏆 ' + S.arcade.blitz : t('solo_bz')],
    ['wordfree', gi('word-unlimited'), t('wordfree'), S.arcade.wordWins ? '✓ ' + S.arcade.wordWins : t('solo_wf_s')],
    ['tquiz', gi('quiz-topics'), t('tquiz'), S.arcade.tquiz ? '🏆 ' + S.arcade.tquiz + '/10' : t('solo_810')],
    ['emojifree', gi('emoji-cinema'), t('emojifree'), S.arcade.emoji ? '🏆 ' + S.arcade.emoji + '/10' : t('solo_810')],
    ['detective', gi('detective'), L2('Мини-детектив', 'Mini detective'), S.arcade.detective ? '🏆 ' + S.arcade.detective + '/3' : L2('кто лжёт?', 'who is lying?')],
    ['lies', gi('true-false'), t('lies'), t('solo_45')],
    ['botchess', gi('chess-bot'), t('vs_bot'), '🤖 ' + t('lvl_' + myBotLv())],
  ];

  const detOk = typeof DETECTIVE_N !== 'undefined' && DETECTIVE_N[LANG === 'ru' ? 'ru' : 'en'] > 0; // плитка детектива — когда дела готовы
  if (!detOk) solo.splice(solo.findIndex(x => x[0] === 'detective'), 1);
  // Главная (26.12, по просьбе владельца): все игры сразу видны маленькими плитками, без свёрток
  const MP_ORDER = ['draw', 'quiz', 'bomb', 'anagram', 'chain', 'math', 'chess'].filter(id => HOME_MODES.includes(id));
  // пустые места в последнем ряду (по 4 в ряд) — плитка «Скоро», чтобы сетка была ровной
  const soon = n => Array.from({ length: (4 - n % 4) % 4 }, () => `<div class="gtile soon" aria-hidden="true"><span class="mi">${gi('soon')}</span><b>${L2('Скоро', 'Soon')}</b><small>${L2('новая игра', 'new game')}</small></div>`).join('');
  const mini = (attr, ic, title, sub) => `<button class="gtile press" ${attr}><span class="mi" aria-hidden="true">${ic}</span><b>${title}</b>${sub != null ? `<small>${sub}</small>` : ''}</button>`;
  $app.innerHTML = `${topBar()}
    ${gwBanner()}<div id="cbanner"></div>
    <div class="homecols">
    <section class="mp homemp hc-friends">
      <div class="mp-head"><span class="mp-icon noico" aria-hidden="true">${ico('friends', 'orange', 44)}</span>
        <div><b>${t('with_friends')}</b><small>${L2('Выбери игру — и отправь другу ссылку', 'Pick a game and send a friend the link')}</small></div></div>
      <div class="minis">${MP_ORDER.map(id => mini(`data-fmode="${id}"`, giMode(id), MODES[id].title)).join('')}${soon(MP_ORDER.length)}</div>
      <button class="linkbtn mpcode" id="mpcode">🔑 ${L2('Войти по коду комнаты', 'Join by room code')}</button>
      <form class="codeform" id="codeform" hidden>
        <input id="codein" maxlength="5" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="${t('code_ph')}" aria-label="${t('code_ph')}">
        <button class="primary">${t('code_go')}</button>
      </form>
    </section>
    <section class="hc-open" id="homerooms"></section>
    <div class="hc-daily">
    <div class="sec-head"><h3 class="h">${giHead('daily-header', t('daily'))}</h3><span class="small">${t('daily_meta', { n: issueNo(), d: doneCount })}</span></div>
    <div class="tiles" style="--n:3">
      ${GAMES.map(g => `
        <button class="tile g-${g.id} press ${isDone(g.id) ? 'done' : ''}" data-go="${g.id}">
          <span class="ticon" aria-hidden="true">${GI_DAILY[g.id] ? gi(GI_DAILY[g.id]) : g.icon}</span>
          <b>${g.title}${g.id === 'emoji' && !emojiHasLang() ? ' 🇷🇺' : ''}</b>
          <span class="tstatus">${isDone(g.id) ? '✓ ' + status[g.id] : status[g.id] ? '▶ ' + status[g.id] : '+' + g.max + ' 🪙'}</span>
        </button>`).join('')}
    </div>
    <div class="nextline">${doneCount === 3 ? t('all_done') : ''}${t('new_in')} <b id="cd">--:--:--</b></div>
    <button class="aqbanner press" data-go="about"><span class="aq-ic" aria-hidden="true">🪞</span>
      <span><b>${L2('Викторина про меня', 'About me quiz')}</b><small>${L2('Кто из друзей знает тебя лучше всех?', 'Which friend knows you best?')}</small></span><span aria-hidden="true">→</span></button>
    <div class="hc-solo2">
    <h3 class="h">${giHead('solo-header', t('solo'))}</h3>
    <div class="minis">${solo.map(([id, ic, title]) => mini(id === 'botchess' ? 'id="botchess"' : `data-go="${id}"`, ic, title)).join('')}${soon(solo.length)}</div>
    </div>
    </div>
    <div class="hc-more">
    <h3 class="h">${giHead('ranked-header', '🏆 ' + t('ranked'))}</h3>
    <div class="minis">${mini('id="rkbomb"', gi('ranked-bomb'), t('mode_bomb'), `${t('rating')}: ${myRatings.bomb}`)}${mini('id="rkchess"', gi('ranked-chess'), t('mode_chess'), `${t('rating')}: ${myRatings.chess}`)}</div>
    </div></div>
    <p class="note">${t('money')}</p>`;

  $app.querySelectorAll('[data-fmode]').forEach(b => b.onclick = () => { tap(); mpMode = b.dataset.fmode; S.mpMode = mpMode; save(); playWithFriend(mpMode); });
  document.getElementById('botchess').onclick = () => { tap(); openBotSheet(); };
  document.getElementById('rkbomb').onclick = () => { tap(); rankedSearch('bomb'); };
  document.getElementById('rkchess').onclick = () => { tap(); rankedSearch('chess'); };
  const cf = document.getElementById('codeform'), ci = document.getElementById('codein');
  document.getElementById('mpcode').onclick = () => { tap(); cf.hidden = !cf.hidden; if (!cf.hidden) ci.focus(); };
  ci.oninput = () => { ci.value = ci.value.toUpperCase().replace(/[^A-Z0-9]/g, ''); };
  cf.onsubmit = e => {
    e.preventDefault();
    if (!/^[A-Z0-9]{5}$/.test(ci.value)) { toast(t('code_bad')); haptic('warning'); return; }
    joinRoom(ci.value);
  };
  afterTop();
  drawOpenRooms();
  drawContestBanner();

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

function drawRanks() {
  const b = document.querySelector('#rkbomb small'), c = document.querySelector('#rkchess small');
  if (b) b.textContent = `${t('rating')}: ${myRatings.bomb}`;
  if (c) c.textContent = `${t('rating')}: ${myRatings.chess}`;
}
const roomCapOf = r => (BOARD_MODES.includes(r.mode) ? 2 : 8);
const oroomRow = r => {
  const ps = Array.isArray(r.ps) ? r.ps : [];
  return `<div class="oroom2">
    <span class="or-ic" aria-hidden="true">${giMode(r.mode)}</span>
    <span class="or-t"><b>${(MODES[r.mode] || MODES.bomb).title}</b>
      <span class="or-m"><span class="or-ps">${ps.map(p => ava(p, 'stk')).join('')}</span><em>${r.players}/${roomCapOf(r)}</em>${r.state === 'lobby' ? '' : `<i>${t('r_play')}</i>`}${r.mode !== 'math' && r.mode !== 'chess' && r.lang ? `<i>${langFlag(r.lang)}</i>` : ''}</span></span>
    <button class="or-go ${r.state === 'lobby' ? '' : 'watch'}" data-join="${esc(r.code)}">${r.state === 'lobby' ? t('enter') : t('watch')}</button></div>`;
};
// «Быстрая игра»: есть открытая комната, где ждут, — заходим в самую полную; иначе быстрый поиск в последней выбранной игре
function quickAny() {
  const r = openRooms.filter(x => x.state === 'lobby' && x.players < roomCapOf(x)).sort((a, b) => b.players - a.players)[0];
  if (r) joinRoom(r.code); else quickPlay(mpMode);
}
function drawOpenRooms() {
  const bind = el => el.querySelectorAll('[data-join]').forEach(b => b.onclick = () => { tap(); joinRoom(b.dataset.join); });
  const home = document.getElementById('homerooms');
  if (home) { // главная: до 3 комнат (сначала те, где ждут), «Быстрая игра» и «Создать комнату»
    const list = openRooms.slice(0, 3);
    home.innerHTML = `<div class="sec-head"><h3 class="h"><i class="odot" aria-hidden="true"></i>${noEmo(t('open_rooms'))}</h3>
        ${openRooms.length > 3 ? `<button class="linkbtn oall" id="oall">${L2('Все', 'All')} ${openRooms.length} →</button>` : ''}</div>
      ${list.length ? `<div class="olist">${list.map(oroomRow).join('')}</div>`
        : `<div class="olist oempty2"><span>${L2('Сейчас никто не ждёт. Создай комнату — её увидят все, и к тебе зайдут.', 'Nobody is waiting right now. Create a room — everyone will see it and join.')}</span></div>`}
      <button class="primary big oquick" id="oquick">⚡ ${L2('Быстрая игра', 'Quick game')}</button>
      <button class="linkbtn omake" id="omake"><svg class="li" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><path d="M12 8v8M8 12h8"/></svg>${L2('Создать комнату', 'Create a room')}</button>`;
    bind(home);
    home.querySelector('#oquick').onclick = () => { tap(); quickAny(); };
    home.querySelector('#omake').onclick = () => { tap(); createOpenRoom(); };
    const all = home.querySelector('#oall');
    if (all) all.onclick = () => { tap(); openFind(); };
  }
  const el = document.getElementById('openrooms');
  if (!el) return;
  el.innerHTML = openRooms.length ? `<div class="olist">${openRooms.map(oroomRow).join('')}</div>`
    : `<div class="oempty"><span class="small">${t('no_rooms')}</span><button class="secondary" id="mkpublic">${t('create_public')}</button></div>`;
  bind(el);
  const mk = document.getElementById('mkpublic');
  if (mk) mk.onclick = () => { tap(); closeSheet(); createOpenRoom(); };
}

// ---------- Общий экран результата ----------
const CARD_EMO = { abc: '🔤', brain: '🧠', clapper: '🎬', bolt: '⚡', magnifier: '🕵️', puzzle: '🧩',
  'word-unlimited': '🔤', 'daily-quiz': '🧠', 'quiz-topics': '🧠', 'daily-cinema': '🎬', 'emoji-cinema': '🎬', blitz: '⚡', 'true-false': '🕵️', detective: '🕵️' }; // имена иконок карточки (сервер рисует 3D-иконки игр)
// отметки верно/неверно → строки по 5 квадратиков (как сетка в «Слове»)
const marksRows = marks => { const s = marks.map(m => (m ? 'g' : 'r')).join(''), out = []; for (let i = 0; i < s.length; i += 5) out.push(s.slice(i, i + 5)); return out; };
// звание по доле верных (для режимов без своего)
const scoreTitle = (c, n) => quizTitle(Math.round(c / Math.max(n, 1) * 10)).replace(/[^\p{L}\p{N} !?.,-]/gu, '').trim();
const trackedEnds = new Set();
function resultScreen({ emoji, score, title, bar, earned, good, shareText, actions, card, tiles }) {
  markPlayed(); // любая доигранная игра продлевает серию
  { const g = screen === 'word' && myWordLang() === 'en' ? 'worden' : screen, k = g + '|' + dayKey() + '|' + (shareText || score);
    if (!trackedEnds.has(k) && !sessionStorage.getItem('briz-end|' + k)) { trackedEnds.add(k); try { sessionStorage.setItem('briz-end|' + k, '1'); } catch (e) {}
      const daily = ['word', 'worden', 'quiz', 'emoji'].includes(g), d = today();
      if (!daily || !d['end_' + g]) { if (daily) { d['end_' + g] = 1; save(); } track('end', g, { score: String(card && card.score || score || '').slice(0, 30), win: !!good }); } } }
  // карточка в стиле картинки, которой делятся: сетка «Слова» или квадратики верно/неверно
  tiles = tiles || (card && card.rows) || [];
  const top = card ? `<section class="rcard ${good ? 'won' : 'lost'}">
      <div class="rc-head"><span class="rc-logo"><img src="icon.svg" alt=""> Briz</span><span class="rc-game">${CARD_EMO[card.icon] || '🎮'} ${esc(card.game)}</span></div>
      <div class="rc-body"><div class="rc-text"><b class="rc-score">${esc(card.score || score)}</b><span class="rc-rank">${title}</span></div>
      ${tiles.length ? `<div class="wres">${tiles.map(r => `<div class="wrow">${[...r].map(c => `<i class="wt ${c}"></i>`).join('')}</div>`).join('')}</div>` : ''}</div>
      ${bar && !tiles.length ? `<div class="rc-extra">${bar}</div>` : ''}
    </section>` : '';
  $app.innerHTML = `${gameBar()}
    <div class="result">${top}
      ${card ? '' : `<div class="result-emoji">${emoji}</div>
      <h2>${score}</h2>
      <div class="rank">${title}</div>
      ${bar ? `<div class="bar">${bar}</div>` : ''}`}
      ${earned != null ? `<div class="earned">+${earned} 🪙 Briz</div>` : ''}
      <button class="primary" id="share">${t('share')}</button>
      ${actions || nextButton()}
      ${notifyAskHtml()}
    </div>`;
  document.getElementById('share').onclick = () => share(shareText, card);
  bindNotifyAsk();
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
  n.textContent = (leftMs <= lowMs ? '⏳ ' : '') + sec + ' ' + t('b_sec');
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
    if (!btn) toast(L2('⏰ Время вышло', '⏰ Time\'s up'));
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
  return LANG === 'ru' ? (n === 10 ? 'Живая Википедия 🧠' : n >= 8 ? 'Мозг чата' : n >= 5 ? 'Крепкий игрок' : n >= 3 ? 'Есть куда расти' : 'Угадывал на вайбе 😅')
    : (n === 10 ? 'Walking Wikipedia 🧠' : n >= 8 ? 'Big brain' : n >= 5 ? 'Solid player' : n >= 3 ? 'Room to grow' : 'Pure vibes 😅');
}

function renderQuiz() {
  const d = today();
  if (!d.quiz) { d.quiz = { i: 0, correct: 0, marks: [] }; save(); }
  const st = d.quiz;
  if (st.done) {
    const bar = st.marks.map(m => (m ? '🟩' : '🟥')).join('');
    return resultScreen({
      emoji: st.correct >= 8 ? '🏆' : st.correct >= 5 ? '👏' : '💪', score: t('res_of', { n: st.correct, m: 10 }),
      title: quizTitle(st.correct), bar, earned: st.correct + 2, good: st.correct >= 7,
      card: { game: `${L2('Викторина', 'Quiz')} №${issueNo()}`, icon: 'daily-quiz', score: t('res_of', { n: st.correct, m: 10 }), rank: quizTitle(st.correct), rows: marksRows(st.marks), accent: '#B49AFF' },
      shareText: `Briz · ${L2('Викторина', 'Quiz')} №${issueNo()}: ${st.correct}/10 — ${quizTitle(st.correct)}\n${bar}`,
    });
  }

  const q = dailyQuiz()[st.i];
  const opts = shuffled(q.a, rng(hashStr(dayKey() + '|q|' + st.i)));
  $app.innerHTML = `${gameBar()}
    <div class="progress"><div style="width:${st.i * 10}%"></div></div>
    <div class="meta"><span class="tag">${esc(qcat(q.c))}</span><span>${L2('Вопрос', 'Question')} ${t('res_of', { n: st.i + 1, m: 10 })}</span></div>
    ${timerBar(Q_TIME + ' ' + t('b_sec'))}
    <h2 class="question">${esc(q.q)}</h2>
    <div class="options">${opts.map((o, k) => `<button class="opt" data-k="${k}">${esc(o)}</button>`).join('')}</div>
    <div class="score">${L2('Правильных', 'Correct')}: ${st.correct}</div>`;

  timedAnswers(st, opts, q.a[0], (ok, btn, next) => {
    st.marks.push(ok ? 1 : 0);
    st.i++;
    if (ok) { st.correct++; award(1, btn); }
    if (st.i >= 10) { st.done = true; earn('quiz', 2); if (st.correct === 10) S.perfectQuiz = true; markPlayed(); }
    save();
    next(renderQuiz);
  });
}

// ---------- Слово дня ----------
const KB = ['йцукенгшщзхъ', 'фывапролджэ', 'ячсмитьбю'];
const REVEAL_MS = 1500; // сколько длится переворот строки

function scoreGuess(guess, answer) { // correct — на месте, present — есть в слове, absent — нет
  const L = answer.length, res = Array(L).fill('absent'), left = {};
  for (let i = 0; i < L; i++) {
    if (guess[i] === answer[i]) res[i] = 'correct';
    else left[answer[i]] = (left[answer[i]] || 0) + 1;
  }
  for (let i = 0; i < L; i++) {
    if (res[i] !== 'correct' && left[guess[i]] > 0) { res[i] = 'present'; left[guess[i]]--; }
  }
  return res;
}

function wordTitle(st) {
  if (!st.won) return L2('В следующий раз получится 💪', 'Next time for sure 💪');
  return (LANG === 'ru' ? ['', 'Читер? 👀', 'Гений', 'Мастер слов', 'Уверенно', 'На грани', 'Фух! 😮‍💨'] : ['', 'Cheater? 👀', 'Genius', 'Word master', 'Confident', 'Close call', 'Phew! 😮‍💨'])[st.guesses.length];
}

let lastFreeWord = null;
// free = «Слово без лимита» из аркады: случайное слово, без Briz, не сохраняется
// большой список слов для проверки — подгружаем только когда открыли «Слово»
function loadWords5x() {
  if (typeof WORDS5X !== 'undefined' || document.getElementById('w5x')) return;
  const sc = document.createElement('script'); sc.id = 'w5x'; sc.src = 'words5x.js?v=1'; document.head.appendChild(sc);
}
// «Слово без лимита»: обычный (5 букв) или сложный (8 букв) режим
const wfHard = () => S.wfLen === 8;
function loadWords8(done) {
  if (typeof WORDS8 !== 'undefined') return done();
  let sc = document.getElementById('w8');
  if (!sc) { sc = document.createElement('script'); sc.id = 'w8'; sc.src = 'words8.js?v=1'; document.head.appendChild(sc); }
  sc.addEventListener('load', done, { once: true });
  sc.addEventListener('error', () => { sc.remove(); toast(t('send_offline')); }, { once: true });
}
function loadWordsEn(done) {
  if (typeof WORDS_EN !== 'undefined') return done();
  let sc = document.getElementById('wen');
  if (!sc) { sc = document.createElement('script'); sc.id = 'wen'; sc.src = 'wordsen.js?v=1'; document.head.appendChild(sc); }
  sc.addEventListener('load', done, { once: true });
  sc.addEventListener('error', () => { sc.remove(); toast(t('send_offline')); }, { once: true });
}
function loadWords8En(done) {
  if (typeof WORDS8_EN !== 'undefined') return done();
  let sc = document.getElementById('w8en');
  if (!sc) { sc = document.createElement('script'); sc.id = 'w8en'; sc.src = 'words8en.js?v=1'; document.head.appendChild(sc); }
  sc.addEventListener('load', done, { once: true });
  sc.addEventListener('error', () => { sc.remove(); toast(t('send_offline')); }, { once: true });
}
let wfReady = false; // «Слово без лимита»: сначала экран выбора языка и сложности, потом игра
function wordSetup() {
  const WL = myWordLang(), L = wfHard() ? 8 : 5;
  $app.innerHTML = `${gameBar()}
    <h2 class="title">🔤 ${t('wordfree')}</h2>
    <section class="mp wsetup">
      <div class="setrow"><span class="small">${t('words_lang')}:</span>${chips(['ru', 'en'], WL, 'data-wlang', v => v === 'ru' ? '🇷🇺 Русский' : '🇬🇧 English')}</div>
      <div class="setrow"><span class="small">${t('lvl_label')}</span>${chips(['5', '8'], String(L), 'data-wflen', v => t('wf_' + v))}</div>
      <button class="primary big" id="wfgo">▶ ${t('tquiz_go')}</button>
    </section>`;
  $app.querySelectorAll('[data-wlang]').forEach(b => b.onclick = () => { tap(); S.wordLang = b.dataset.wlang === 'en' ? 'en' : 'ru'; save(); wordSetup(); });
  $app.querySelectorAll('[data-wflen]').forEach(b => b.onclick = () => { tap(); S.wfLen = +b.dataset.wflen === 8 ? 8 : 5; save(); wordSetup(); });
  document.getElementById('wfgo').onclick = () => { tap(); wfReady = true; go('wordfree'); };
}
function renderWord(free) {
  if (free && !wfReady) { cleanup = next => { if (next !== 'wordfree') wfReady = false; }; return wordSetup(); }
  const WL = myWordLang(), EN = WL === 'en';
  if (!EN) loadWords5x();
  const myScreen = free ? 'wordfree' : 'word';
  const L = free && wfHard() ? 8 : 5;
  const loading = () => { $app.innerHTML = `${gameBar()}<h2 class="title">${free ? t('wordfree') : t('g_word')}</h2><p class="center small">⏳</p>`; };
  const again = () => { if (screen === myScreen) renderWord(free); };
  if (EN && typeof WORDS_EN === 'undefined') { loading(); return loadWordsEn(again); }
  if (L === 8 && !EN && typeof WORDS8 === 'undefined') { loading(); return loadWords8(again); }
  if (L === 8 && EN && typeof WORDS8_EN === 'undefined') { loading(); return loadWords8En(again); }
  const KEYS = EN ? KB_EN : KB;
  let st, answer;
  if (free) {
    const pool = (L === 8 ? (EN ? WORDS8_EN : WORDS8) : EN ? wordsEnOk() : WORDS_RU_ALL).filter(w => w !== (EN ? dailyWordEn() : dailyWord()) && w !== lastFreeWord); // без слова дня и без повтора
    st = { guesses: [], done: false, won: false };
    answer = lastFreeWord = pool[Math.floor(Math.random() * pool.length)];
  } else {
    const d = today(), key = EN ? 'worden' : 'word';
    if (!d[key]) { d[key] = { guesses: [], done: false, won: false }; save(); }
    st = d[key];
    answer = EN ? dailyWordEn() : dailyWord();
  }
  const dayTitle = `${t('g_word')}${EN && LANG === 'ru' ? ' (EN)' : !EN && LANG !== 'ru' ? ' (RU)' : ''} №${issueNo()}`;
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
        for (let i = 0; i < L; i++) cells += `<div class="cell ${sc[i]} ${r === revealRow ? 'reveal' : ''}" style="--i:${i}">${esc(g[i])}</div>`;
      } else if (r === st.guesses.length && !st.done) {
        for (let i = 0; i < L; i++) cells += `<div class="cell ${cur[i] ? 'filled' : ''} ${cur[i] && i === cur.length - 1 ? 'pop' : ''}">${cur[i] || ''}</div>`;
      } else cells = '<div class="cell"></div>'.repeat(L);
      const win = st.won && r === st.guesses.length - 1 ? 'win' : '';
      rows += `<div class="row ${win}" ${r === st.guesses.length ? 'id="currow"' : ''}>${cells}</div>`;
    }
    const ks = revealRow >= 0 ? keyStatesBefore() : keyStates();
    const kb = KEYS.map((line, li) => `<div class="krow">
        ${[...line].map(ch => `<button class="key ${ks[ch] || ''}" data-key="${ch}">${ch}</button>`).join('')}${li === KEYS.length - 1 ? `<button class="key wback" data-key="back" aria-label="${t('w_erase')}">⌫</button>` : ''}
      </div>`).join('');
    const legend = !S.wordTutorial
      ? `<div class="legend"><span><i class="lg correct"></i>${L2('на месте', 'right spot')}</span><span><i class="lg present"></i>${L2('есть в слове', 'in the word')}</span><span><i class="lg absent"></i>${L2('нет', 'not in word')}</span></div>`
      : '';

    $app.innerHTML = `${gameBar()}
      <h2 class="title">${free ? t('wordfree') : dayTitle}</h2>
      ${free ? `<div class="wfinfo small">${EN ? '🇬🇧 English' : '🇷🇺 Русский'} · ${t('wf_' + L)}</div>`
        : !st.guesses.length && !st.done ? `<div class="wfmode">${chips(['ru', 'en'], WL, 'data-wlang', v => v === 'ru' ? '🇷🇺 Русский' : '🇬🇧 English')}</div>` : ''}
      ${legend}
      <div class="wlay"><div class="grid ${L === 8 ? 'w8' : ''}">${rows}</div>
      ${st.done ? '' : `<div class="kb"><div class="wacts"><button class="key wide wok" data-key="enter">${t('w_check')} ✓</button></div>${kb}</div>`}</div>`;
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
    const card = { icon: 'word-unlimited', game: free ? t('wordfree') + (EN ? ' · EN' : '') + (L === 8 ? ' · 8' : '') : dayTitle, score: t('res_of', { n: st.won ? st.guesses.length : 'X', m: 6 }),
      rank: st.won ? wordTitle(st).replace(/[^\p{L}\p{N} !?.,-]/gu, '').trim() : L2('Не сдаюсь!', 'Not giving up!'), rows, accent: '#5FE0B0' };
    if (free) card.words = st.guesses.map(g => g.toUpperCase()); // в «Слове без лимита» — с буквами (в «Слове дня» не раскрываем ответ)
    if (free) return resultScreen({
      emoji: st.won ? '🎉' : '🤔',
      score: t('res_of', { n: st.won ? st.guesses.length : 'X', m: 6 }),
      title: st.won ? wordTitle(st) : L2('Слово было: ', 'The word was: ') + '<b>' + esc(answer.toUpperCase()) + '</b>',
      tiles: rows, earned: st.earned || null, good: st.won,
      shareText: `Briz · ${t('wordfree')}${L === 8 ? ' (8)' : ''}: ${st.won ? st.guesses.length : 'X'}/6\n${pic}`, card,
      actions: `<button class="secondary" data-go="wordfree">🔤 ${t('again')}</button><button class="secondary" data-go="home">${t('to_games')}</button>`,
    });
    resultScreen({
      emoji: st.won ? '🎉' : '🤔',
      score: t('res_of', { n: st.won ? st.guesses.length : 'X', m: 6 }),
      title: st.won ? wordTitle(st) : L2('Слово было: ', 'The word was: ') + '<b>' + esc(answer.toUpperCase()) + '</b>',
      tiles: rows, earned: st.won ? 9 - st.guesses.length : 0, good: st.won,
      shareText: `Briz · ${dayTitle}: ${st.won ? st.guesses.length : 'X'}/6\n${pic}`, card,
      actions: `${nextButton()}<button class="secondary" id="wother">${EN ? L2('🇷🇺 Слово дня на русском', '🇷🇺 Word of the day in Russian') : L2('🇬🇧 Слово дня на английском', '🇬🇧 Word of the day in English')}</button>`,
    });
    const wo = document.getElementById('wother');
    if (wo) wo.onclick = () => { tap(); S.wordLang = EN ? 'ru' : 'en'; save(); go('word'); };
  }

  function press(k) {
    if (st.done || busy || dayChanged()) return;
    if (k === 'enter') return submit();
    if (k === 'back') { cur = cur.slice(0, -1); return draw(); }
    if (cur.length < L) { cur += k; tap(); draw(); }
  }

  function submit() {
    if (cur.length < L) {
      toast(L2(`Нужно ${L} букв`, `Need ${L} letters`));
      haptic('warning');
      const row = document.getElementById('currow');
      if (row) { row.classList.remove('shake'); void row.offsetWidth; row.classList.add('shake'); }
      return;
    }
    if (cur !== answer && (EN ? !(L === 8 ? WORDS8_EN_X : WORDS_EN_X).has(cur) : L === 8 ? !WORDS8X.has(cur) : typeof WORDS5 !== 'undefined' && !WORDS5.has(cur) && !(typeof WORDS5X !== 'undefined' && WORDS5X.has(cur)))) {
      toast(L2('Такого слова нет в словаре', 'Not in the word list'));
      haptic('warning'); track('input', free ? 'wordfree' : 'word', { w: cur, ok: false, n: st.guesses.length + 1 });
      const row = document.getElementById('currow');
      if (row) { row.classList.remove('shake'); void row.offsetWidth; row.classList.add('shake'); }
      return;
    }
    st.guesses.push(cur);
    const won = cur === answer;
    track('input', free ? 'wordfree' : 'word', { w: cur, win: won, n: st.guesses.length });
    cur = '';
    revealRow = st.guesses.length - 1;
    if (won || st.guesses.length >= 6) {
      st.done = true; st.won = won;
      S.wordTutorial = true;
      if (free) { if (won) { S.arcade.wordWins = (S.arcade.wordWins || 0) + 1; st.earned = soloAward(7 - st.guesses.length + (L === 8 ? 2 : 0), true); } } // с 1-й попытки +6 … с 6-й +1; 8 букв — ещё +2
      else { if (won) earn(EN ? 'worden' : 'word', 9 - st.guesses.length); markPlayed(); }
    }
    save();
    busy = true;
    draw();
    timers.push(setTimeout(() => {
      busy = false; revealRow = -1;
      if (screen !== myScreen) return;
      if (st.done) { haptic(st.won ? 'success' : 'error'); timers.push(setTimeout(finish, st.won ? 700 : 300)); }
      else draw();
    }, calm ? 0 : REVEAL_MS + (L - 5) * 250));
  }

  const onClick = e => {
    const wl = e.target.closest('[data-wlang]');
    if (wl && wl.dataset.wlang === WL) return;
    if (wl) { tap(); S.wordLang = wl.dataset.wlang === 'en' ? 'en' : 'ru'; save(); return go(myScreen); }
    const m = e.target.closest('[data-wflen]');
    if (m && +m.dataset.wflen === L) return;
    if (m && !m.disabled) { tap(); S.wfLen = +m.dataset.wflen === 8 ? 8 : 5; save(); return go(myScreen); }
    const b = e.target.closest('[data-key]'); if (b) press(b.dataset.key);
  };
  const onKey = e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === 'Enter') return press('enter');
    if (e.key === 'Backspace') return press('back');
    const ch = e.key.toLowerCase().replace('ё', 'е');
    if (EN ? /^[a-z]$/.test(ch) : /^[а-я]$/.test(ch)) press(ch);
  };
  $app.addEventListener('click', onClick);
  document.addEventListener('keydown', onKey);
  cleanup = next => { timers.forEach(clearTimeout); $app.removeEventListener('click', onClick); document.removeEventListener('keydown', onKey); if (next !== 'wordfree') wfReady = false; };

  if (st.done) finish(); else draw();
}

// ---------- Эмодзи-кино ----------
function emojiOptions(p, r) { // правильный ответ + 3 неправильных, лучше из той же категории
  const all = EMOJI_EN_SET && EMOJI_EN_SET.has(p) ? EMOJI_EN : EALL_RU; // варианты — из той же базы, что и загадка
  let wrong = shuffled(all.filter(x => x.c === p.c && x.a !== p.a).map(x => x.a), r).slice(0, 3);
  if (wrong.length < 3) wrong = wrong.concat(shuffled(all.filter(x => x.c !== p.c).map(x => x.a), r).slice(0, 3 - wrong.length));
  return shuffled([p.a, ...wrong], r);
}

function emojiTitle(n) { return LANG === 'ru' ? (n === 5 ? 'Киноман 🍿' : n >= 3 ? 'Насмотренный' : 'Пора в кино 🎟️') : (n === 5 ? 'Movie buff 🍿' : n >= 3 ? 'Well-watched' : 'Time for the cinema 🎟️'); }

function renderEmoji() {
  const d = today();
  if (!d.emoji) { d.emoji = { i: 0, correct: 0, marks: [] }; save(); }
  const st = d.emoji;
  if (st.done) {
    const bar = st.marks.map(m => (m ? '🟩' : '🟥')).join('');
    return resultScreen({
      emoji: '🎬', score: t('res_of', { n: st.correct, m: 5 }), title: emojiTitle(st.correct), bar,
      earned: st.correct, good: st.correct >= 4,
      card: { game: `${t('emojifree')} №${issueNo()}`, icon: 'daily-cinema', score: t('res_of', { n: st.correct, m: 5 }), rank: emojiTitle(st.correct), rows: marksRows(st.marks), accent: '#FFB36B' },
      shareText: `Briz · ${t('emojifree')} №${issueNo()}: ${st.correct}/5 — ${emojiTitle(st.correct)}\n${bar}`,
    });
  }

  const p = dailyEmoji()[st.i];
  const opts = emojiOptions(p, rng(hashStr(dayKey() + '|e|' + st.i)));

  $app.innerHTML = `${gameBar()}
    <div class="progress"><div style="width:${st.i * 20}%"></div></div>
    <div class="meta"><span class="tag">${esc(p.c)}</span><span>${t('res_of', { n: st.i + 1, m: 5 })}</span></div>
    ${timerBar(Q_TIME + ' ' + t('b_sec'))}
    <div class="emoji-big">${p.e}</div>
    <div class="options">${opts.map((o, k) => `<button class="opt" data-k="${k}">${esc(o)}</button>`).join('')}</div>`;

  timedAnswers(st, opts, p.a, (ok, btn, next) => {
    st.marks.push(ok ? 1 : 0);
    st.i++;
    if (ok) { st.correct++; award(1, btn, 'emoji'); }
    if (st.i >= 5) { st.done = true; markPlayed(); }
    save();
    next(renderEmoji);
  });
}

// Что уже показывали в одиночных играх — только на этом устройстве (на сервер не уходит)
const seenGet = k => { try { return new Set(JSON.parse(localStorage.getItem('briz_seen_' + k) || '[]')); } catch (e) { return new Set(); } };
function seenAdd(k, h, max) {
  const a = [...seenGet(k)].filter(x => x !== h); a.push(h);
  try { localStorage.setItem('briz_seen_' + k, JSON.stringify(a.slice(-max))); } catch (e) {}
}
// Сначала новые, потом (если не хватает) давно виденные
const pickFresh = (all, n, key, keyOf) => {
  const seen = seenGet(key), fresh = all.filter(x => !seen.has(keyOf(x))), old = all.filter(x => seen.has(keyOf(x)));
  const pos = new Map([...seen].map((h, i) => [h, i])); old.sort((a, b) => pos.get(keyOf(a)) - pos.get(keyOf(b)));
  return [...shuffled(fresh, Math.random), ...old].slice(0, n);
};

// ---------- Эмодзи-кино без лимита: раунды по 10 загадок, можно выбрать категорию ----------
let efGen = 0;
function renderEmojiFree() {
  const EA = emojiAll(), gen = ++efGen, cats = [...new Set(EA.map(x => x.c))].filter(c => EA.filter(x => x.c === c).length >= 10); // категории, где хватает на раунд
  const cur = cats.includes(S.ecat) ? S.ecat : 'all';
  $app.innerHTML = `${gameBar()}
    <h2 class="title">🎬 ${t('emojifree')}</h2>
    <section class="mp"><div class="setrow"><span class="small">${t('qc_label')}</span>${chips(['all', ...cats], cur, 'data-ec', v => v === 'all' ? t('qc_all') : esc(v))}</div>
      <button class="primary big" id="efgo">▶ ${t('tquiz_go')}</button></section>`;
  $app.querySelectorAll('[data-ec]').forEach(b => b.onclick = () => { tap(); S.ecat = b.dataset.ec; save(); renderEmojiFree(); });
  document.getElementById('efgo').onclick = () => {
    tap();
    const pool = EA.filter(x => cur === 'all' || x.c === cur);
    play(shuffled(pickFresh(pool, 10, 'emo', x => hashStr(x.e + x.a)), Math.random));
  };
  function play(sets) {
    let i = 0, correct = 0;
    const marks = [];
    const draw = () => {
      const p = sets[i], opts = emojiOptions(p, Math.random);
      $app.innerHTML = `${gameBar()}
        <div class="progress"><div style="width:${i * 10}%"></div></div>
        <div class="meta"><span class="tag">${esc(p.c)}</span><span>${i + 1} / ${sets.length}</span></div>
        <div class="emoji-big">${p.e}</div>
        <div class="options">${opts.map((o, k) => `<button class="opt" data-k="${k}">${esc(o)}</button>`).join('')}</div>`;
      answerButtons(opts, p.a, ok => {
        seenAdd('emo', hashStr(p.e + p.a), 1000);
        if (ok) correct++;
        marks.push(ok ? 1 : 0);
        setTimeout(() => { if (screen !== 'emojifree' || gen !== efGen) return; i++; i < sets.length ? draw() : finish(); }, ok ? 900 : 1600);
      });
    };
    const finish = () => {
      const n = sets.length, good = correct >= Math.ceil(n * 0.8);
      const earned = good ? soloAward(1) : 0;
      if (good && !earned) setTimeout(() => toast(t('solo_cap')), 1600);
      if (n === 10) { S.arcade.emoji = Math.max(S.arcade.emoji || 0, correct); save(); }
      const bar = marks.map(m => (m ? '🟩' : '🟥')).join('');
      resultScreen({
        emoji: good ? '🍿' : '🤔', score: t('res_of', { n: correct, m: n }), title: scoreTitle(correct, n), bar, earned: earned || null, good,
        card: { game: t('emojifree'), icon: 'emoji-cinema', score: t('res_of', { n: correct, m: n }), rank: scoreTitle(correct, n), rows: marksRows(marks), accent: '#FFB36B' },
        shareText: `Briz · ${t('emojifree')}: ${correct}/${n}\n${bar}`,
        actions: `<button class="secondary" data-go="emojifree">${t('again')}</button><button class="secondary" data-go="home">${t('to_games')}</button>`,
      });
    };
    draw();
  }
}

// ---------- Викторина по темам: сколько угодно раундов по 10 вопросов ----------
const quizPool = () => LANG === 'en' && typeof QDB_EN !== 'undefined' && QDB_EN.length ? QDB_EN : QALL;
let tqGen = 0;
function renderTquiz() {
  const gen = ++tqGen, lvD = { easy: 1, normal: 2, hard: 3 };
  $app.innerHTML = `${gameBar()}
    <h2 class="title">🧠 ${t('tquiz')}</h2>
    <section class="mp">${topicChips(myTopic(), 'data-tq')}
      <div class="setrow"><span class="small">${t('lvl_label')}</span>${chips(LEVELS, myLevel(), 'data-tl', v => t('lvl_' + v))}</div>
      <button class="primary big" id="tqgo">▶ ${t('tquiz_go')}</button></section>`;
  $app.querySelectorAll('[data-tq]').forEach(b => b.onclick = () => { tap(); S.qtopic = toggleTopic(myTopic(), b.dataset.tq); save(); renderTquiz(); });
  $app.querySelectorAll('[data-tl]').forEach(b => b.onclick = () => { tap(); S.level = b.dataset.tl; save(); renderTquiz(); });
  document.getElementById('tqgo').onclick = () => {
    tap();
    const topic = myTopic(), d = lvD[myLevel()];
    const base = topic === 'all' ? qBalanced(quizPool()) : quizPool();
    let pool = base.filter(q => inTopic(topic, q.c) && q.d === d);
    if (pool.length < 10) pool = base.filter(q => inTopic(topic, q.c));
    play(shuffled(pickFresh(pool, 10, 'tq', q => hashStr(q.q)), Math.random));
  };
  function play(sets) {
    let i = 0, correct = 0;
    const marks = [];
    const draw = () => {
      const q = sets[i], opts = shuffled(q.a, Math.random);
      $app.innerHTML = `${gameBar()}
        <div class="progress"><div style="width:${i * 10}%"></div></div>
        <div class="meta"><span class="tag">${esc(qcat(q.c))}</span><span>${i + 1} / ${sets.length}</span></div>
        <h2 class="question">${esc(q.q)}</h2>
        <div class="options">${opts.map((o, k) => `<button class="opt" data-k="${k}">${esc(o)}</button>`).join('')}</div>`;
      answerButtons(opts, q.a[0], ok => {
        seenAdd('tq', hashStr(q.q), 3000);
        if (ok) correct++;
        marks.push(ok ? 1 : 0);
        setTimeout(() => { if (screen !== 'tquiz' || gen !== tqGen) return; i++; i < sets.length ? draw() : finish(); }, ok ? 900 : 1600);
      });
    };
    const finish = () => {
      const n = sets.length, good = correct >= Math.ceil(n * 0.8);
      const earned = good ? soloAward(1) : 0;
      if (good && !earned) setTimeout(() => toast(t('solo_cap')), 1600);
      S.arcade.tquiz = Math.max(S.arcade.tquiz || 0, correct); save();
      const bar = marks.map(m => (m ? '🟩' : '🟥')).join('');
      resultScreen({
        emoji: good ? '🧠' : '🤔', score: t('res_of', { n: correct, m: n }), title: scoreTitle(correct, n), bar, earned: earned || null, good,
        card: { game: t('tquiz'), icon: 'quiz-topics', score: t('res_of', { n: correct, m: n }), rank: scoreTitle(correct, n), rows: marksRows(marks), accent: '#B49AFF' },
        shareText: `Briz · ${t('tquiz')}: ${correct}/${n}\n${bar}`,
        actions: `<button class="secondary" data-go="tquiz">${t('again')}</button><button class="secondary" data-go="home">${t('to_games')}</button>`,
      });
    };
    draw();
  }
}

// ---------- Блиц: 60 секунд, вопросы и эмодзи вперемешку ----------
const BLITZ_MS = 60000;
function renderBlitz() {
  const pool = [
    ...quizPool().map(q => ({ c: qcat(q.c), q: q.q, a: q.a[0], opts: () => shuffled(q.a, Math.random) })),
    ...(emojiHasLang() ? emojiAll() : []).map(p => ({ c: p.c, e: p.e, a: p.a, opts: () => emojiOptions(p, Math.random) })), // фильмы — только русские названия
  ];
  const order = shuffled(pool, Math.random);
  const end = Date.now() + BLITZ_MS;
  const timers = [];
  let i = 0, score = 0, miss = 0, over = false;

  function draw() {
    const it = order[i % order.length], opts = it.opts();
    $app.innerHTML = `${gameBar()}
      ${timerBar('60 ' + t('b_sec'))}
      <div class="meta"><span class="tag">${esc(it.c)}</span><span>⚡ ${t('pts_label')}: <b>${score}</b></span></div>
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
    const accurate = score + miss >= 5 && score / (score + miss) >= 0.7; // 70% верных — +1 Briz
    const earned = accurate ? soloAward(1) : 0;
    if (accurate && !earned) setTimeout(() => toast(t('solo_cap')), 1600);
    if (isRec) { S.arcade.blitz = score; save(); }
    haptic(isRec ? 'success' : 'warning');
    resultScreen({
      emoji: isRec && score ? '🏆' : '⚡', score: `${score} ${ptsWord(score)}`,
      title: isRec && score ? L2('Новый рекорд!', 'New record!') : `${L2('Рекорд', 'Record')}: ${rec}`,
      bar: `<span class="small">${miss ? '✗ ' + miss : '✓'}</span>`, earned: earned || null, good: isRec && score > 0,
      shareText: `Briz · Блиц ⚡ ${score} ${ptsWord(score)} ${L2('за 60 секунд. Побьёшь?', 'in 60 seconds. Can you beat it?')}`,
      card: { game: L2('Блиц · 60 секунд', 'Blitz · 60 seconds'), icon: 'blitz', score: `${score} ${ptsWord(score)}`, rank: isRec && score ? L2('Новый рекорд!', 'New record!') : 'Побьёшь?', rows: [], accent: '#FFD166' },
      actions: `<button class="secondary" data-go="blitz">${t('again')}</button><button class="secondary" data-go="home">${t('to_games')}</button>`,
    });
  }
  const iv = setInterval(tick, 100);
  cleanup = stop;
  draw();
}

// ---------- Правда или ложь (одному): из трёх фактов найди ложный ----------
function renderLies() {
  const lg = LANG === 'en' ? 'en' : 'ru';
  const all = [...LIES[lg], ...(typeof LIES2 !== 'undefined' && LIES2[lg] ? LIES2[lg] : [])];
  const sets = shuffled(pickFresh(all, 5, 'lies', x => hashStr(x.f)), Math.random); // сначала ещё не виденные
  let i = 0, correct = 0;
  const marks = [];
  function draw() {
    const set = sets[i];
    const opts = shuffled([set.f, ...set.t], Math.random);
    $app.innerHTML = `${gameBar()}
      <div class="progress"><div style="width:${i * 20}%"></div></div>
      <div class="meta"><span class="tag">🕵️ ${t('lies')}</span><span>${i + 1} / 5</span></div>
      <h2 class="question">${t('lies_q')}</h2>
      <div class="options">${opts.map((o, k) => `<button class="opt" data-k="${k}">${esc(o)}</button>`).join('')}</div>
      <div id="why"></div>`;
    answerButtons(opts, set.f, ok => {
      seenAdd('lies', hashStr(set.f), 2000);
      if (ok) correct++;
      marks.push(ok ? 1 : 0);
      document.getElementById('why').innerHTML = `<div class="whybox"><b>${ok ? t('right') : t('wrong')}</b> ${esc(set.why)}</div>
        <button class="primary" id="nx">${t('next_q')}</button>`;
      document.getElementById('nx').onclick = () => { i++; if (i < 5) draw(); else finish(); };
    });
  }
  function finish() {
    const earned = correct >= 4 ? soloAward(1) : 0;
    if (correct >= 4 && !earned) setTimeout(() => toast(t('solo_cap')), 1600);
    const bar = marks.map(m => (m ? '🟩' : '🟥')).join('');
    resultScreen({
      emoji: correct >= 4 ? '🕵️' : '🤔', score: t('res_of', { n: correct, m: 5 }), title: scoreTitle(correct, 5), bar, earned: earned || null, good: correct >= 4,
      card: { game: t('lies'), icon: 'true-false', score: t('res_of', { n: correct, m: 5 }), rank: scoreTitle(correct, 5), rows: marksRows(marks), accent: '#7FD6FF' },
      shareText: `Briz · ${t('lies')}: ${correct}/5\n${bar}`,
      actions: `<button class="secondary" data-go="lies">${t('again')}</button><button class="secondary" data-go="home">${t('to_games')}</button>`,
    });
  }
  draw();
}

// ---------- «Викторина про меня»: друзья угадывают твои ответы ----------
// Вопросы — из банка aboutq.js (номер = место в списке). Ответы автора хранит сервер и показывает игроку только после его ответов.
const AQ = { mine: null, code: '', cur: null, draft: null, picks: [], picksFor: '' };
const aqLang = () => (LANG === 'ru' ? 'ru' : 'en');
const aqQ = (lang, id) => id && typeof id === 'object' ? [id.q, id.o] : (ABOUT_Q[lang] || ABOUT_Q.en)[id] || ['?', ['—', '—', '—', '—']]; // число — вопрос из банка, объект — свой вопрос
const aqItem = (lang, x) => x[0] === -1 ? [x[2], x[3]] : aqQ(lang, x[0]); // сохранённая запись автора: [номер, ответ] или [-1, ответ, текст, варианты]
function onAbout(m) {
  if (m.t === 'aq_mine') { AQ.mine = m; if (screen === 'about' || (screen === 'aboutnew' && AQ.draft && AQ.draft.sent)) { AQ.draft = null; go('about'); } return; }
  if (m.t === 'aq_quiz' && m.code === AQ.code) { AQ.cur = m; if (screen === 'aboutplay') renderAboutPlay(); }
}
function aqShare(code) {
  const link = BOT_START('q_' + code);
  const text = L2('🪞 Насколько хорошо ты меня знаешь? Пройди мою викторину в Briz!', '🪞 How well do you know me? Take my quiz in Briz!');
  try { tg.openTelegramLink('https://t.me/share/url?url=' + encodeURIComponent(link) + '&text=' + encodeURIComponent(text)); }
  catch (e) { navigator.clipboard && navigator.clipboard.writeText(link); toast(L2('Ссылка скопирована', 'Link copied')); }
  track('share', 'about');
}
const aqTitle = (n, m) => { const r = n / m; return r >= .9 ? L2('Лучший друг 💛', 'Best friend 💛') : r >= .7 ? L2('Знает тебя отлично', 'Knows you well') : r >= .4 ? L2('Неплохо знает', 'Knows you a bit') : L2('Только знакомятся', 'Just getting to know you'); };
function renderAbout() {
  if (!inTelegram) { $app.innerHTML = `${gameBar()}<p class="center">${t('need_tg')}</p>`; return; }
  if (!AQ.mine) { send({ t: 'aq_mine' }); $app.innerHTML = `${gameBar()}<p class="center small" style="margin-top:40px">${t('loading')}</p>`; return; }
  const q = AQ.mine.quiz, res = AQ.mine.results || [];
  $app.innerHTML = `${gameBar()}
    <section class="aqhero"><div class="aq-big">🪞</div><h2>${L2('Викторина про меня', 'About me quiz')}</h2>
      <p class="small">${L2('Ответь на 10 вопросов о себе, отправь друзьям — и узнай, кто знает тебя лучше всех.', 'Answer 10 questions about yourself, send it to friends and see who knows you best.')}</p>
      ${q ? `<button class="primary big" id="aqshare">📨 ${L2('Отправить друзьям', 'Send to friends')}</button>
        <button class="secondary" id="aqre">🔄 ${L2('Создать заново', 'Make a new one')}</button>`
      : `<button class="primary big" data-go="aboutnew">✨ ${L2('Создать викторину', 'Create my quiz')}</button>`}
    </section>
    ${q ? `<h3 class="h">${L2('Кто знает тебя лучше', 'Who knows you best')} · ${res.length}</h3>
      ${res.length ? `<div class="aqtop">${res.map((r, i) => `<div class="aqrow"><span class="aqn">${i + 1}</span><b>${esc(r.name)}</b><span class="aqs">${r.score}/10</span></div>`).join('')}</div>`
        : `<p class="small center">${L2('Пока никто не прошёл. Отправь ссылку друзьям или в чат!', 'Nobody yet. Send the link to friends or a group chat!')}</p>`}
      <h3 class="h">${L2('Твои ответы', 'Your answers')}</h3>
      <div class="aqlist">${q.qs.map(x => { const a = x[1], [qq, o] = aqItem(q.lang, x); return `<div class="aqli"><small>${esc(qq)}</small><b>${esc(o[a])}</b></div>`; }).join('')}</div>` : ''}`;
  const sh = document.getElementById('aqshare'); if (sh) sh.onclick = () => { tap(); aqShare(q.code); };
  const re = document.getElementById('aqre'); if (re) re.onclick = () => { tap(); AQ.draft = null; go('aboutnew'); };
}
function renderAboutNew() {
  const lang = aqLang(), bank = ABOUT_Q[lang];
  if (!AQ.draft) AQ.draft = { ids: shuffled(bank.map((_, i) => i), Math.random).slice(0, 10), ans: [], i: 0, lang };
  const d = AQ.draft;
  if (d.i >= 10) {
    $app.innerHTML = `${gameBar()}<h2 class="title">🪞 ${L2('Проверь ответы', 'Check your answers')}</h2>
      <div class="aqlist">${d.ids.map((id, k) => { const [qq, o] = aqQ(lang, id); return `<button class="aqli press" data-edit="${k}"><small>${esc(qq)}</small><b>${esc(o[d.ans[k]])}</b></button>`; }).join('')}</div>
      <button class="primary big" id="aqsave">${L2('Готово — получить ссылку', 'Done — get my link')}</button>`;
    $app.querySelectorAll('[data-edit]').forEach(b => b.onclick = () => { d.i = +b.dataset.edit; d.back = true; tap(); renderAboutNew(); });
    document.getElementById('aqsave').onclick = () => {
      if (!wsOpen) return toast(t('connecting'));
      d.sent = true; tap(); send({ t: 'aq_new', lang, qs: d.ids.map((id, k) => typeof id === 'object' ? [-1, d.ans[k], id.q, id.o] : [id, d.ans[k]]) });
      document.getElementById('aqsave').disabled = true;
    };
    return;
  }
  const id = d.ids[d.i], [qq, opts] = aqQ(lang, id);
  $app.innerHTML = `${gameBar()}
    <div class="progress"><div style="width:${d.i * 10}%"></div></div>
    <div class="meta"><span class="tag">🪞 ${L2('Про меня', 'About me')}</span><span>${d.i + 1} / 10</span></div>
    <p class="small center">${L2('Выбери честный ответ о себе — друзья будут его угадывать', 'Pick your honest answer — friends will try to guess it')}</p>
    <h2 class="question">${esc(qq)}</h2>
    <div class="options">${opts.map((o, k) => `<button class="opt ${d.ans[d.i] === k ? 'mine' : ''}" data-a="${k}">${esc(o)}</button>`).join('')}</div>
    <div class="aqbtns"><button class="aqswap" id="aqswap">🔄 ${L2('Другой вопрос', 'Another question')}</button>
      <button class="aqswap aqown" id="aqown">✏️ ${L2('Свой вопрос', 'My own question')}</button></div>`;
  document.getElementById('aqown').onclick = () => { tap(); aqOwnForm(d); };
  $app.querySelectorAll('[data-a]').forEach(b => b.onclick = () => { d.ans[d.i] = +b.dataset.a; tap(); d.i = d.back ? 10 : d.i + 1; d.back = false; renderAboutNew(); });
  document.getElementById('aqswap').onclick = () => {
    const free = bank.map((_, i) => i).filter(i => !d.ids.includes(i));
    if (!free.length) return;
    d.ids[d.i] = free[Math.floor(Math.random() * free.length)]; d.ans[d.i] = undefined; tap(); renderAboutNew();
  };
}
function aqOwnForm(d) { // свой вопрос: текст и 2–4 варианта (сервер не пропустит мат и ссылки)
  const cur = typeof d.ids[d.i] === 'object' ? d.ids[d.i] : { q: '', o: [] };
  openSheet('✏️ ' + L2('Свой вопрос', 'My own question'), `<div class="aqform">
    <input id="aqq" maxlength="120" placeholder="${L2('Вопрос, например: Мой любимый мультик?', 'Question, e.g. My favorite cartoon?')}" value="${esc(cur.q)}">
    ${[0, 1, 2, 3].map(k => `<input class="aqo" maxlength="40" placeholder="${L2('Вариант', 'Option')} ${k + 1}${k > 1 ? ' ' + L2('(можно пусто)', '(optional)') : ''}" value="${esc(cur.o[k] || '')}">`).join('')}
    <button class="primary" id="aqok">${L2('Готово', 'Done')}</button></div>`, el => {
    el.querySelector('#aqok').onclick = () => {
      const q = el.querySelector('#aqq').value.trim().replace(/\s+/g, ' ');
      const o = [...el.querySelectorAll('.aqo')].map(x => x.value.trim().replace(/\s+/g, ' ')).filter(Boolean);
      if (q.length < 3) return toast(L2('Напиши вопрос', 'Type a question'));
      if (o.length < 2) return toast(L2('Нужно хотя бы 2 варианта', 'At least 2 options'));
      if (new Set(o.map(x => x.toLowerCase())).size !== o.length) return toast(L2('Варианты повторяются', 'Options repeat'));
      d.ids[d.i] = { q, o }; d.ans[d.i] = undefined; closeSheet(); renderAboutNew();
    };
  });
}
function renderAboutPlay() {
  if (!inTelegram) { $app.innerHTML = `${gameBar()}<p class="center">${t('need_tg')}</p>`; return; }
  const c = AQ.cur && AQ.cur.code === AQ.code ? AQ.cur : null;
  if (!c) { send({ t: 'aq_get', code: AQ.code }); $app.innerHTML = `${gameBar()}<p class="center small" style="margin-top:40px">${t('loading')}</p>`; return; }
  if (c.missing) { $app.innerHTML = `${gameBar()}<p class="center" style="margin-top:40px">${L2('Викторина не найдена 🤷', 'Quiz not found 🤷')}</p><button class="primary" data-go="about">${L2('Создать свою', 'Create your own')}</button>`; return; }
  const who = esc(c.owner.name);
  if (c.answers) { // уже ответил (или это моя) — итог и таблица
    const p = c.played, n = c.ids.length;
    $app.innerHTML = `${gameBar()}
      <section class="aqhero"><div class="aq-big">${p ? (p.score >= 7 ? '💛' : p.score >= 4 ? '🙂' : '🙈') : '🪞'}</div>
        <h2>${p ? `${p.score} / ${n}` : who}</h2><p>${p ? aqTitle(p.score, n) + ' · ' + who : L2('Это твоя викторина', 'This is your quiz')}</p></section>
      ${p ? `<div class="aqlist">${c.ids.map((id, k) => { const [qq, o] = aqQ(c.lang, id), ok = p.picks[k] === c.answers[k];
        return `<div class="aqli ${ok ? 'ok' : 'bad'}"><small>${esc(qq)}</small><b>${ok ? '✓' : '✗'} ${esc(o[c.answers[k]])}</b>${ok ? '' : `<em>${L2('ты', 'you')}: ${esc(o[p.picks[k]])}</em>`}</div>`; }).join('')}</div>` : ''}
      <h3 class="h">${L2('Кто знает', 'Who knows')} ${who} ${L2('лучше', 'best')}</h3>
      <div class="aqtop">${(c.top || []).map((r, i) => `<div class="aqrow ${r.id === myId ? 'me' : ''}"><span class="aqn">${i + 1}</span><b>${esc(r.name)}</b><span class="aqs">${r.score}/${n}</span></div>`).join('')}</div>
      <button class="primary big" data-go="${AQ.mine && AQ.mine.quiz ? 'about' : 'aboutnew'}">✨ ${L2('Создать свою викторину', 'Create your own quiz')}</button>`;
    if (p && !AQ.done) { AQ.done = 1; haptic(p.score >= 7 ? 'success' : 'warning'); }
    return;
  }
  if (AQ.picksFor !== c.code) { AQ.picks = []; AQ.picksFor = c.code; } // ответы — только к этой викторине
  try { const saved = JSON.parse(localStorage.getItem('briz-aq-' + c.code) || 'null'); if (Array.isArray(saved) && saved.length > AQ.picks.length) AQ.picks = saved; } catch (e) {}
  const i = AQ.picks.length;
  if (i >= c.ids.length) { // все ответы — отправляем; пока сервер не ответил, повторяем (связь на телефоне рвётся)
    $app.innerHTML = `${gameBar()}<p class="center small" style="margin-top:40px">${L2('Считаем…', 'Counting…')}</p>
      <button class="secondary" id="aqretry" hidden>🔄 ${L2('Отправить ещё раз', 'Send again')}</button>`;
    const go1 = () => send({ t: 'aq_answer', code: c.code, picks: AQ.picks.slice(0, c.ids.length) });
    go1();
    clearInterval(AQ.retry);
    let n = 0;
    AQ.retry = setInterval(() => {
      if (screen !== 'aboutplay' || (AQ.cur && AQ.cur.answers)) return clearInterval(AQ.retry);
      n++; go1();
      const b = document.getElementById('aqretry'); if (b && n >= 2) { b.hidden = false; b.onclick = () => { tap(); net(); go1(); }; }
    }, 4000);
    return;
  }
  const [qq, opts] = aqQ(c.lang, c.ids[i]);
  $app.innerHTML = `${gameBar()}
    <div class="progress"><div style="width:${i * 10}%"></div></div>
    <div class="meta"><span class="tag">🪞 ${who}</span><span>${i + 1} / ${c.ids.length}</span></div>
    <p class="small center">${L2('Как ответил(а)', 'How did')} <b>${who}</b>${L2('?', ' answer?')}</p>
    <h2 class="question">${esc(qq)}</h2>
    <div class="options">${opts.map((o, k) => `<button class="opt" data-p="${k}">${esc(o)}</button>`).join('')}</div>`;
  $app.querySelectorAll('[data-p]').forEach(b => b.onclick = () => { AQ.picks.push(+b.dataset.p); try { localStorage.setItem('briz-aq-' + c.code, JSON.stringify(AQ.picks)); } catch (e) {} tap(); renderAboutPlay(); });
}

// ---------- Мини-детектив (одному): короткое дело, найди, кто лжёт ----------
// Дела — detectivedb.js (подгружается при первом входе): DeepSeek пишет, Qwen и GLM вслепую решают, GPT проверяет.
function loadDetective(done) {
  let sc = document.getElementById('detdb');
  if (!sc) { sc = document.createElement('script'); sc.id = 'detdb'; sc.src = 'detectivedb.js?v=1'; document.head.appendChild(sc); }
  sc.addEventListener('load', done, { once: true });
  sc.addEventListener('error', () => { toast(L2('Нет связи — попробуй ещё раз', 'No connection — try again')); go('home'); }, { once: true });
}
function renderDetective() {
  if (typeof DETECTIVE === 'undefined') { $app.innerHTML = `${gameBar()}<p class="center small" style="margin-top:40px">${L2('Открываем папку с делами…', 'Opening the case files…')}</p>`; return loadDetective(() => { if (screen === 'detective') renderDetective(); }); }
  const lg = LANG === 'ru' ? 'ru' : 'en';
  const all = DETECTIVE[lg] && DETECTIVE[lg].length ? DETECTIVE[lg] : DETECTIVE.en;
  const N = 3;
  // от простого к сложному: одно лёгкое, одно среднее, одно сложное (если есть)
  const byD = d => all.filter(x => x.d === d);
  const cases = [1, 2, 3].map(d => pickFresh(byD(d).length ? byD(d) : all, 1, 'det', x => hashStr(x.story))[0]).filter(Boolean).slice(0, N);
  let i = 0, correct = 0;
  const marks = [];
  function draw() {
    const c = cases[i];
    const opts = shuffled(c.a, Math.random);
    $app.innerHTML = `${gameBar()}
      <div class="progress"><div style="width:${i / cases.length * 100}%"></div></div>
      <div class="meta"><span class="tag">🔎 ${L2('Дело', 'Case')} ${i + 1} / ${cases.length}</span><span>${'⭐'.repeat(c.d)}</span></div>
      <article class="dcase">${c.pic ? `<img class="dpic" src="img/det/${esc(c.id)}${lg === 'ru' ? '' : '_en'}.webp?v=3" alt="" loading="eager">` : ''}<h2 class="dtitle">${esc(c.title)}</h2><p class="dstory">${esc(c.story)}</p></article>
      <h2 class="question">${esc(c.q)}</h2>
      <div class="options">${opts.map((o, k) => `<button class="opt" data-k="${k}">${esc(o)}</button>`).join('')}</div>
      <div id="why"></div>`;
    answerButtons(opts, c.a[0], ok => {
      seenAdd('det', hashStr(c.story), 3000);
      if (ok) correct++;
      marks.push(ok ? 1 : 0);
      document.getElementById('why').innerHTML = `<div class="whybox"><b>${ok ? L2('Раскрыто!', 'Solved!') : L2('Не угадал. ', 'Not quite. ')}</b> ${esc(c.why)}</div>
        <button class="primary" id="nx">${i + 1 < cases.length ? L2('Следующее дело', 'Next case') : L2('Итог', 'Result')}</button>`;
      document.getElementById('nx').onclick = () => { i++; if (i < cases.length) draw(); else finish(); };
    });
  }
  function finish() {
    const n = cases.length;
    if (correct > (S.arcade.detective || 0)) { S.arcade.detective = correct; save(); }
    const earned = correct ? soloAward(correct) : 0;
    if (correct && !earned) setTimeout(() => toast(t('solo_cap')), 1600);
    const title = correct === n ? L2('Великий сыщик', 'Master detective') : correct ? L2('Хороший нюх', 'Good instincts') : L2('Преступники ушли…', 'They got away…');
    const bar = marks.map(m => (m ? '🟩' : '🟥')).join('');
    resultScreen({
      emoji: correct === n ? '🕵️' : '🔎', score: t('res_of', { n: correct, m: n }), title, bar, earned: earned || null, good: correct >= 2,
      card: { game: L2('Мини-детектив', 'Mini detective'), icon: 'detective', score: t('res_of', { n: correct, m: n }), rank: title, rows: marksRows(marks), accent: '#8FB3FF' },
      shareText: `Briz · ${L2('Мини-детектив', 'Mini detective')}: ${correct}/${n} ${L2('дел раскрыто', 'cases solved')}\n${bar}`,
      actions: `<button class="secondary" data-go="detective">${L2('Ещё дела', 'More cases')}</button><button class="secondary" data-go="home">${t('to_games')}</button>`,
    });
  }
  if (!cases.length) { $app.innerHTML = `${gameBar()}<p class="center">${L2('Дела скоро появятся', 'Cases coming soon')}</p>`; return; }
  draw();
}

// ---------- Четыре группы (одному): разложи 16 слов на 4 группы ----------
let lastGroups = -1;
function renderGroups() {
  const lg = LANG === 'en' ? 'en' : 'ru', all = [...GROUPS[lg], ...(typeof GROUPS2 !== 'undefined' && GROUPS2[lg] ? GROUPS2[lg] : [])];
  let idx;
  do idx = Math.floor(Math.random() * all.length); while (all.length > 1 && idx === lastGroups);
  lastGroups = idx;
  const puzzle = all[idx];
  const COLORS = ['#ffd166', '#5fe0b0', '#7cc4ff', '#c3a6ff'];
  const solved = [], sel = new Set();
  let words = shuffled(puzzle.flatMap(g => g[1]), Math.random), mistakes = 0;
  function draw(shake) {
    const rest = words.filter(w => !solved.some(g => g[1].includes(w)));
    $app.innerHTML = `${gameBar()}
      <h2 class="title">🧩 ${t('groups')}</h2>
      <p class="small center">${t('groups_pick')} · ${t('mistakes', { n: mistakes })}</p>
      <div class="gsolved">${solved.map(g => `<div class="gs" style="--gc:${COLORS[puzzle.indexOf(g)]}"><b>${esc(g[0])}</b><small>${g[1].map(esc).join(', ')}</small></div>`).join('')}</div>
      <div class="ggrid ${shake ? 'shake' : ''}">${rest.map((w, k) => `<button class="gw ${sel.has(w) ? 'on' : ''}" data-gi="${k}">${esc(w)}</button>`).join('')}</div>
      <div class="grow"><button class="secondary" id="gsh">${t('shuffle')}</button><button class="primary" id="gck" ${sel.size === 4 ? '' : 'disabled'}>${t('check')}</button></div>`;
    $app.querySelectorAll('[data-gi]').forEach(b => b.onclick = () => {
      const w = rest[+b.dataset.gi];
      if (sel.has(w)) sel.delete(w); else if (sel.size < 4) sel.add(w);
      tap(); draw();
    });
    document.getElementById('gsh').onclick = () => { words = shuffled(words, Math.random); tap(); draw(); };
    document.getElementById('gck').onclick = check;
  }
  function check() {
    const g = puzzle.find(gr => [...sel].every(w => gr[1].includes(w)));
    if (g) {
      solved.push(g); sel.clear(); haptic('success');
      if (solved.length === 4) return finish(true);
      return draw();
    }
    mistakes++; haptic('error');
    toast(puzzle.some(gr => [...sel].filter(w => gr[1].includes(w)).length === 3) ? t('one_away') : t('wrong'));
    sel.clear();
    if (mistakes >= 4) return finish(false);
    draw(true);
  }
  function finish(won) {
    const earned = won ? soloAward(1) : 0;
    if (won && !earned) setTimeout(() => toast(t('solo_cap')), 1600);
    resultScreen({
      emoji: won ? '🧩' : '😅', score: won ? t('groups_win') : t('groups_lose'), title: t('mistakes', { n: mistakes }),
      bar: `<div class="gsolved">${puzzle.map((g, k) => `<div class="gs" style="--gc:${COLORS[k]}"><b>${esc(g[0])}</b><small>${g[1].map(esc).join(', ')}</small></div>`).join('')}</div>`,
      earned: earned || null, good: won,
      card: { game: t('groups'), icon: 'puzzle', score: won ? '4 / 4' : '😅', rank: (won ? t('groups_win') : t('groups_lose')).replace(/[^\p{L}\p{N} !?.,-]/gu, '').trim(), rows: [], accent: '#FF8FD0' },
      shareText: `Briz · ${t('groups')}: ${won ? '🧩 ' + t('mistakes', { n: mistakes }) : '😅'}`,
      actions: `<button class="secondary" data-go="groups">${t('again')}</button><button class="secondary" data-go="home">${t('to_games')}</button>`,
    });
  }
  draw();
}

// ---------- Вкладка «Профиль» ----------
// Рамки аватара открываются достижениями (не покупаются)
const FRAMES = [
  { id: 'breeze', ring: 'conic-gradient(#398BFF, #22D3B6, #398BFF)', test: () => true },
  { id: 'fire', ring: 'conic-gradient(#ff6b6b, #ffb443, #ff6b6b)', test: s => s.best >= 3 },
  { id: 'brain', ring: 'conic-gradient(#9166ff, #ff7ad9, #9166ff)', test: () => S.perfectQuiz },
  { id: 'bolt', ring: 'conic-gradient(#ffe066, #ff914d, #ffe066)', test: s => s.blitz >= 15 },
  { id: 'gold', ring: 'conic-gradient(#f7d774, #b8860b, #fff3b0, #b8860b, #f7d774)', test: () => S.balance >= 100 },
  { id: 'neon', ring: 'conic-gradient(#00f5d4, #9b5de5, #f15bb5, #00f5d4)', test: s => s.best >= 7 },
];

// Рамки из магазина (покупаются за Briz)
const SHOP_FRAMES = [
  { id: 'ice', price: 220, ring: 'conic-gradient(#e0f7ff, #7fd8ff, #ffffff, #4fb3ff, #e0f7ff)' },
  { id: 'sakura', price: 280, ring: 'conic-gradient(#ffd1e8, #ff8fc7, #fff0f6, #ff6fae, #ffd1e8)' },
  { id: 'toxic', price: 340, ring: 'conic-gradient(#aaff00, #33cc33, #eaff66, #00aa55, #aaff00)' },
  { id: 'space', price: 500, ring: 'conic-gradient(#1a1a6e, #7b2ff7, #00d4ff, #ff4fd8, #1a1a6e)' },
  { id: 'rainbow', price: 680, ring: 'conic-gradient(#ff3b3b, #ff9f1c, #ffe066, #3ddc84, #3aa0ff, #9166ff, #ff3b3b)' },
  { id: 'pixel', price: 400, ring: 'conic-gradient(#3ddc84, #3aa0ff, #ffd400, #ff3b6b, #3ddc84)' },
  { id: 'glitch', price: 500, ring: 'linear-gradient(90deg, #00f0ff, #fff, #ff2bd6)' },
  { id: 'chess', price: 550, ring: 'repeating-conic-gradient(#15151a 0 30deg, #f3efe6 30deg 60deg)' },
  { id: 'comic', price: 650, ring: 'conic-gradient(#ffd400, #ff3b3b, #ffd400, #3aa0ff, #ffd400)' },
  { id: 'hero', price: 800, ring: 'conic-gradient(#e62429, #8b0000, #ffcc00, #e62429)' },
  { id: 'butterfly', price: 450, ring: 'conic-gradient(#7fe0ff, #ff8fd0, #ffd36b, #7fe0ff)' },
  { id: 'cards', price: 600, ring: 'conic-gradient(#d14dff, #ff4fa3, #6b2bff, #d14dff)' },
  { id: 'moon', price: 700, ring: 'conic-gradient(#2a0005, #b3001b, #ff3b3b, #3d0008, #2a0005)' },
  // ограниченная: купить можно только до 15 января (потом видна лишь тем, у кого есть)
  { id: 'wreath', price: 300, until: '2027-01-16', ring: 'conic-gradient(#1f6b3a, #3a9d5d, #174f2c, #d7263d, #1f6b3a)' },
  // за Telegram Stars (оплата через бота, сервер помнит покупку; цены — как на сервере в stars.py)
  { id: 'cat', stars: 100, ring: 'conic-gradient(#f0a66d, #ffd7b0, #c97a45, #f0a66d)' },
  { id: 'stars', stars: 50, ring: 'conic-gradient(#ffb800, #fff2a8, #ff9500, #ffb800)' },
  { id: 'plane', stars: 75, ring: 'conic-gradient(#2AABEE, #7fd4ff, #229ED9, #2AABEE)' },
  { id: 'angel', stars: 100, ring: 'conic-gradient(#fffbe8, #ffe27a, #ffffff, #ffd84d, #fffbe8)' },
];
SHOP_FRAMES.forEach(f => FRAMES.push(Object.assign({ test: () => owns('frame:' + f.id) }, f)));
// «Туман» — особая рамка организатора (не продаётся, остальным не видна в списках)
FRAMES.push({ id: 'fog', admin: true, ring: 'conic-gradient(#07070c, #3c3c4a, #0d0d14, #6a6a7a, #07070c)', test: () => isAdmin });
let isAdmin = (() => { try { return localStorage.getItem('briz-admin') === '1'; } catch (e) { return false; } })();
FRAMES.forEach(f => Object.defineProperties(f, {
  name: { get() { return t('fr_' + f.id); } },
  need: { get() { return f.stars ? `🛒 ${f.stars} ⭐` : f.price ? `🛒 ${f.price} 🪙` : t('nd_' + f.id); } },
}));
function owns(key) { return isAdmin || S.owned.includes(key); } // организатору открыто всё
// Заработанную рамку можно и подарить: ключ frame:<id> в S.owned открывает её без условия
FRAMES.forEach(f => { if (!f.price && !f.stars) { const t0 = f.test; f.test = s => owns('frame:' + f.id) || !!t0(s); } });

function profileStats() {
  const days = Object.values(S.days);
  return {
    best: Math.max(S.bestStreak || 0, streakNow()),
    daysPlayed: days.filter(d => d && Object.values(d).some(g => g && g.done)).length,
    wordsWon: days.filter(d => d && d.word && d.word.won).length + days.filter(d => d && d.worden && d.worden.won).length + (S.arcade.wordWins || 0),
    blitz: S.arcade.blitz || 0,
  };
}

let tryFrame = null; // рамка, которую сейчас примеряют (ещё не открыта)
function renderProfile() {
  const u = inTelegram && tg.initDataUnsafe && tg.initDataUnsafe.user || null;
  const name = myNick || (u ? [u.first_name, u.last_name].filter(Boolean).join(' ') : t('guest'));
  const s = profileStats();
  const frames = FRAMES.filter(f => !f.admin || isAdmin).map(f => ({ id: f.id, ring: f.ring, name: f.name, need: f.need, open: isAdmin || !!f.test(s) }));
  const cur = frames.find(f => f.id === S.frame && f.open) || frames[0];
  const trying = frames.find(f => f.id === tryFrame && !f.open) || null;
  const shown = trying || cur;
  const lvl = Math.floor(Math.sqrt(S.balance / 5)) + 1, from = 5 * (lvl - 1) ** 2, to = 5 * lvl ** 2;
  const stat = (ic, v, t) => `<div class="pstat"><b>${ic} ${v}</b><span class="small">${t}</span></div>`;

  $app.innerHTML = `${topBar()}
    <section class="pcard">
      <div class="avatar fr-${shown.id} ${trying ? 'trying' : ''}" style="--ring:${shown.ring}">${deco(shown.id)}<div>${esc((name[0] || '?').toUpperCase())}${u && u.photo_url ? '' : avaImg(myTgId, myAv)}
        ${u && u.photo_url ? `<img src="${esc(u.photo_url)}" alt="" referrerpolicy="no-referrer" onerror="this.remove()">` : ''}</div></div>
      ${trying ? `<div class="tryon">${t('tryon')} <b>${trying.name}</b> · ${t('opens')} ${trying.need}
        <button class="tryoff" id="tryoff">${t('take_off')}</button></div>` : ''}
      <div class="pname">${esc(name)} ${inTelegram ? `<button class="nickbtn" id="nickedit" aria-label="${t('nick_edit')}">✏️</button>` : ''}</div>
      ${u && u.username ? `<div class="small">@${esc(u.username)}</div>` : ''}
      <div class="lvl">
        <div class="lvl-head"><b>${t('level', { n: lvl })}</b><span class="small">${S.balance} / ${to} 🪙</span></div>
        <div class="progress"><div style="width:${Math.round((S.balance - from) / (to - from) * 100)}%"></div></div>
      </div>
      ${WAVE}
    </section>
    <button class="secondary plink" data-go="contests">${t('contests')} →</button>
    ${isAdmin ? `<button class="secondary plink" data-go="mod">🛡 ${t('mod_title')} →</button><button class="secondary plink" id="admlink">📊 ${L2('Админка', 'Admin panel')} →</button>` : ''}

    <div class="pstats">
      ${stat('🪙', coins(), 'Briz')}
      ${stat('🔥', s.best, t('st_best'))}
      ${stat('📅', s.daysPlayed, t_n('st_days', s.daysPlayed))}
      ${stat('🔤', s.wordsWon, t('st_words'))}
      ${stat('⚡', s.blitz, t('st_blitz'))}
      ${stat('🖼️', frames.filter(f => f.open).length + '/' + frames.length, t('st_frames'))}
    </div>

    <label class="uilang"><span>🌐 ${t('ui_lang')}</span>${langSelect(LANG, 'uilangsel')}</label>
    ${snowSeason() ? `<button class="uilang cctoggle" id="snowtog"><span>❄️ ${L2('Снег', 'Snow')}</span><i class="sw ${snowOn() ? 'on' : ''}"></i></button>` : ''}
    ${inTelegram ? `<button class="uilang cctoggle" id="ntog"><span>🔔 ${t('n_toggle')}</span><i class="sw ${NOTIFY.canWrite && NOTIFY.on ? 'on' : ''}"></i></button>` : ''}
    ${inTelegram ? `<button class="uilang" id="ccpick"><span>${myCc ? flagOf(myCc) : '🏳️'} ${t('cc_country')}: <b>${myCc ? esc(ccName(myCc)) : '—'}</b>${myCcManual ? '' : ` <small>(${t('cc_auto')})</small>`}</span><span>›</span></button>` : ''}
    ${inTelegram && myCc ? `<button class="uilang cctoggle" id="cctog"><span>${flagOf(myCc)} ${t('cc_show')}</span><i class="sw ${myCcHide ? '' : 'on'}"></i></button>` : ''}
    <button class="uilang" id="suplink"><span>💬 ${L2('Поддержка', 'Support')}</span><span>›</span></button>

    <h3 class="h">${t('frames')}</h3>
    <div class="frames">${frames.filter(f => f.id === 'breeze' || hasDeco(f.id) || f.id === cur.id || (trying && f.id === trying.id) || (f.open && !isAdmin)).map(f => `
      <button class="frame ${f.open ? '' : 'locked'} ${f.id === cur.id ? 'sel' : ''} ${trying && f.id === trying.id ? 'try' : ''}" data-frame="${f.id}">
        ${hasDeco(f.id) ? `<span class="avatar mini fr-${f.id}" style="--ring:${f.ring}">${deco(f.id)}<div></div></span>` : `<i class="fr-${f.id}" style="--ring:${f.ring}"></i>`}<b>${f.name}</b>
        <small>${f.open ? (f.id === cur.id ? t('worn') : t('wear')) : trying && f.id === trying.id ? t('trying') : '🔒 ' + f.need}</small></button>`).join('')}
    </div>
    <p class="note">${inTelegram ? t('saved_server') : t('saved_local')}</p>`;

  $app.querySelectorAll('[data-frame]').forEach(b => b.onclick = () => {
    const f = frames.find(x => x.id === b.dataset.frame);
    if (!f.open) { tryFrame = tryFrame === f.id ? null : f.id; tap(); renderProfile(); window.scrollTo({ top: 0, behavior: calm ? 'auto' : 'smooth' }); return; }
    tryFrame = null;
    if (S.frame === f.id) return renderProfile();
    S.frame = f.id; save(); haptic('success'); frameChanged(); renderProfile();
  });
  document.getElementById('suplink').onclick = () => { tap(); const u = 'https://t.me/brizsupport_bot'; inTelegram ? tg.openTelegramLink(u) : window.open(u); };
  const nt = document.getElementById('ntog');
  if (nt) nt.onclick = () => {
    if (!(wsOpen && ws && ws.readyState === 1)) return toast(t('connecting'));
    tap();
    if (NOTIFY.canWrite && NOTIFY.on) return sendNotify({ on: false });
    askWrite(ok => ok && sendNotify({ granted: true, on: true }));
  };
  const cp = document.getElementById('ccpick');
  if (cp) cp.onclick = () => { tap(); openCountryPick(); };
  const al = document.getElementById('admlink');
  if (al) al.onclick = () => { tap(); send({ t: 'admin_link' }); toast('…'); };
  const st = document.getElementById('snowtog');
  if (st) st.onclick = () => { tap(); S.snow = !snowOn(); save(); snowApply(); st.querySelector('.sw').classList.toggle('on', snowOn()); };
  const ct = document.getElementById('cctog');
  if (ct) ct.onclick = () => { // переключаем только при связи — сервер подтвердит ответом «cc»
    if (!(wsOpen && ws && ws.readyState === 1)) return toast(t('connecting'));
    tap(); send({ t: 'cc_hide', on: !myCcHide });
  };
  bindLang('uilangsel', v => { S.lang = v; setLang(v); save(); haptic('success'); go('profile'); });
  const ne = document.getElementById('nickedit');
  if (ne) ne.onclick = () => {
    tap();
    openSheet(t('nick_title'), `<form class="codeform nickform" id="nickform"><input id="nickin" maxlength="16" value="${esc(name)}" placeholder="${t('nick_ph')}" autocomplete="off">
      <button class="primary">${t('nick_save')}</button></form><p class="small center">${t('nick_hint')}</p>`, el => {
      const inp = el.querySelector('#nickin');
      el.querySelector('#nickform').onsubmit = e => { e.preventDefault(); send({ t: 'nick', name: inp.value }); };
    });
  };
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
let wantCode = null;
let pendingWord = null;    // слово, отправленное без связи — уйдёт после переподключения (если ход ещё тот же)       // если входим по коду — ждём именно эту комнату
let autoInvite = false;    // после создания сразу открыть «позвать друзей»
let roomAt = 0;            // когда пришло состояние (для обратного отсчёта)

// Telegram отдаёт подпись при запуске; если приложение держали открытым очень долго, сервер её не примет.
// Помогает только перезапуск мини-приложения (новая подпись) — просим об этом, а не показываем пустые списки
var authBad = false;
function authExpired() {
  if (authBad) return;
  authBad = true;
  if (screen === 'friends') drawFriends();
  setTimeout(() => openSheet(t('auth_t'), `<p class="center">${t('auth_sub')}</p><button class="primary" id="authre">${t('auth_btn')}</button>`, el => {
    el.querySelector('#authre').onclick = () => { tap(); try { tg.close(); } catch (e) { location.reload(); } };
  }), 400); // после первой отрисовки экрана (переход между экранами закрывает шторки)
}
function net() {
  if (!inTelegram || authBad) return false;
  if (ws && ws.readyState <= 1) return true;
  ws = new WebSocket(WS_URL);
  ws.onopen = () => ws.send(JSON.stringify({ initData: tg.initData, frame: S.frame || 'breeze', cos: myCos(), pf: tg.platform || '', v: APP_VER, src: openSrc() }));
  ws.onmessage = e => { let m; try { m = JSON.parse(e.data); } catch (x) { return; } onNet(m); };
  ws.onclose = e => {
    wsOpen = false; ws = null;
    if (e && e.code === 4000) { if (screen === 'room') { toast('📱 ' + t('room_closed')); R = null; go('home'); } return; }
    if (authBad) return; // подпись устарела — переподключаться бесполезно, ждём перезапуска
    // держим связь всегда — чтобы друзья могли позвать в игру
    setTimeout(() => { if (!document.hidden) net(); }, Math.min(15000, 700 * ++wsRetry));
  };
  return true;
}
// Нажатия на главной: какую кнопку жмут (для админки)
document.addEventListener('click', e => {
  if (screen !== 'home') return;
  const b = e.target.closest('button');
  if (!b || !$app.contains(b)) return;
  const id = b.dataset.fmode ? 'f_' + b.dataset.fmode : b.dataset.go || (b.dataset.mode ? 'm_' + b.dataset.mode : '') || b.id || (b.dataset.join ? 'join' : '');
  if (id) track('tap', 'home', String(id).slice(0, 30));
}, true);
// Что делает игрок (экраны, итоги игр) — для админки организатора. Без связи копим немного и шлём при подключении.
let evQ = [];
// События копим и отправляем пачкой раз в 4 секунды — одним сообщением, чтобы не мешать игровым командам
function track(e, g, v) {
  if (!inTelegram) return;
  try { evQ = [...evQ, { e, g, v }].slice(-120); } catch (err) {} // ошибка при самой загрузке скрипта — очереди ещё нет
}
function flushTrack() {
  if (!evQ.length || !(wsOpen && ws && ws.readyState === 1)) return;
  ws.send(JSON.stringify({ t: 'evs', list: evQ.slice(0, 40) })); evQ = evQ.slice(40);
}
setInterval(flushTrack, 4000);
function send(m) {
  if (!inTelegram) return;
  if (wsOpen && ws && ws.readyState === 1) ws.send(JSON.stringify(m));
  else { if (['create', 'join', 'quick', 'replay', 'botchess', 'aq_answer', 'aq_new', 'aq_get', 'aq_mine'].includes(m.t)) wsQueue = [m]; net(); } // игровые команды без связи не копим (кроме последней)
}
function needTelegram() {
  if (inTelegram) return false;
  toast(t('need_tg'));
  return true;
}
// ---------- Рейтинговая игра: поиск случайного соперника ----------
const H2H = {};             // личный счёт против игроков: id -> { all: [мои, его, ничьи], games }
const h2hAsked = new Set();
let myRatings = { bomb: 500, chess: 500 };
let rankedWait = null; // игра, для которой ищем соперника
function rankedSearch(game) {
  if (needTelegram()) return;
  if (R && screen === 'room') { send({ t: 'leave' }); R = null; }
  rankedWait = game;
  send({ t: 'rq_join', game, lang: wordLang() });
  const t0 = Date.now();
  openSheet(`🏆 ${t('ranked')} · ${MODES[game].icon} ${MODES[game].title}`, `<div class="rksearch"><div class="rkspin">🔎</div>
      <p><b>${t('rk_search')}</b></p><p class="small">${t('rating')}: <b>${myRatings[game]}</b> · <span id="rkt">0</span> ${t('b_sec')}</p></div>
    <button class="secondary" id="rkcancel">${t('fr_cancel')}</button>`, el => {
    el.querySelector('#rkcancel').onclick = () => { send({ t: 'rq_leave' }); rankedWait = null; closeSheet(); };
    const iv = setInterval(() => { const x = document.getElementById('rkt'); if (!x || !rankedWait) return clearInterval(iv); x.textContent = Math.floor((Date.now() - t0) / 1000); }, 1000);
  });
}
// Темы викторины: 'all' или несколько через запятую ('sci,hist')
const normTopic = v => { const ts = [...new Set(String(v || '').split(','))].filter(x => QCATS.includes(x)).sort(); return ts.length && ts.length < QCATS.length ? ts.join(',') : 'all'; };
const myTopic = () => normTopic(S.qtopic);
// нажали на тему: «Все» сбрасывает выбор, остальные включаются/выключаются
const toggleTopic = (cur, v) => { if (v === 'all') return 'all'; const s = new Set(cur === 'all' ? [] : cur.split(',')); s.has(v) ? s.delete(v) : s.add(v); return normTopic([...s].join(',')); };
const inTopic = (topic, c) => topic === 'all' || topic.split(',').includes(c);
// Число раундов (5–20) для режимов на очки; null — как по умолчанию
const ROUNDS_DEF = { type: 3, anagram: 7, quiz: 8, math: 10 };
const myRounds = () => Number.isInteger(S.rounds) && S.rounds >= 5 && S.rounds <= 20 ? S.rounds : null;
const roundsRow = (cur, mode, attr, disabled) => `<div class="setrow rndrow"><span class="small">${t('rounds_label')}</span>
  <button class="stp" ${attr}="-1" ${disabled ? 'disabled' : ''} aria-label="−">−</button><b class="rndn">${cur || ROUNDS_DEF[mode] || 10}</b>
  <button class="stp" ${attr}="1" ${disabled ? 'disabled' : ''} aria-label="+">+</button></div>`;
const stepRounds = (cur, mode, d) => Math.max(5, Math.min(20, (cur || ROUNDS_DEF[mode] || 10) + d));
const roomOpts = mode => ({ mode, rounds: myRounds(), lang: mode === 'math' ? (LANG === 'ru' ? 'ru' : 'en') : wordLang(), level: myLevel(), tc: myTc(), topic: myTopic() });
const topicChips = (cur, attr, disabled) => { cur = normTopic(cur); const on = v => v === 'all' ? cur === 'all' : inTopic(cur, v) && cur !== 'all';
  return `<div class="setrow"><span class="small">${t('qc_label')} <em class="qmulti">${t('qc_multi')}</em></span><div class="modes setchips" role="group">${['all', ...QCATS].map(v =>
    `<button class="mchip lvlchip ${on(v) ? 'on' : ''}" ${attr}="${v}" aria-pressed="${on(v)}" ${disabled ? 'disabled' : ''}>${t('qc_' + v)}</button>`).join('')}</div></div>`; };
function playWithFriend(mode) {
  if (needTelegram()) return;
  wantRoom = true; autoInvite = true; R = null; wantCode = null;
  send(Object.assign({ t: 'create', public: false }, roomOpts(mode || mpMode)));
  go('room');
}
// Своя открытая комната: видна всем в списке, ведущий сам решает, когда начать
function createOpenRoom(mode) {
  if (needTelegram()) return;
  wantRoom = true; autoInvite = false; R = null; wantCode = null;
  send(Object.assign({ t: 'create', public: true }, roomOpts(mode || mpMode)));
  go('room');
}
function botGame() { // шахматы против бота
  if (needTelegram()) return;
  wantRoom = true; autoInvite = false; R = null; wantCode = null;
  send({ t: 'botchess', level: myBotLv(), tc: myTc(), lang: LANG });
  go('room');
}
function quickPlay(mode) {
  if (needTelegram()) return;
  wantRoom = true; autoInvite = false; R = null; wantCode = null;
  send(Object.assign({ t: 'quick' }, roomOpts(mode || mpMode)));
  go('room');
}
function joinRoom(code) {
  if (needTelegram()) return;
  wantRoom = true; autoInvite = false; R = null; wantCode = code;
  send({ t: 'join', code });
  go('room');
}

function onNet(m) {
  if (m.t === 'star_invoice' && m.url) {
    try {
      tg.openInvoice(m.url, st => { if (st === 'paid') starGot('frame:' + m.item); else { starBusy = null; if (screen === 'shop') drawShop(); } });
    } catch (e) { starBusy = null; toast(L2('Обнови Telegram, чтобы платить звёздами', 'Update Telegram to pay with Stars')); }
    return;
  }
  if (m.t === 'star_paid' || m.t === 'star_owned') { starGot(m.key); return; }
  if (m.t === 'star_err') { starBusy = null; toast(L2('Не получилось открыть оплату, попробуй ещё раз', 'Could not open payment, try again')); if (screen === 'shop') drawShop(); return; }
  if (m.t === 'admin_link' && m.url) { try { tg.openLink(m.url); } catch (e) { location.href = m.url; } return; }
  if (m.t === 'hello') {
    wsOpen = true; wsRetry = 0; myId = m.me;
    if (typeof m.earned === 'number') applyEarned(m.earned);
    sendNotify({}); // часовой пояс (и разрешение, если Telegram его уже дал)
    flushEarn(); flushTrack();
    if ((screen === 'about' && !AQ.mine) || (screen === 'aboutplay' && !(AQ.cur && AQ.cur.answers))) setTimeout(() => go(screen), 50); // запрос ушёл до подключения — повторим
    if (m.minv && APP_VER < m.minv && !sessionStorage.getItem('briz-reloaded')) { // сервер требует новую версию — обновляемся сами
      sessionStorage.setItem('briz-reloaded', '1'); hardReload(); return;
    }
    if (typeof m.admin === 'boolean' && m.admin !== isAdmin) {
      isAdmin = m.admin; try { localStorage.setItem('briz-admin', isAdmin ? '1' : '0'); } catch (e) {}
      if (['profile', 'shop'].includes(screen)) go(screen);
    }
    if (m.ratings) { myRatings = Object.assign(myRatings, m.ratings); if (screen === 'home') drawRanks(); }
    if (rankedWait) ws.send(JSON.stringify({ t: 'rq_join', game: rankedWait, lang: wordLang() })); // после переподключения — снова в очередь
    if (m.nick && m.nick !== myNick) { myNick = m.nick; try { localStorage.setItem('briz-nick', myNick); } catch (e) {} if (screen === 'profile') go('profile'); }
    if (typeof m.cc === 'string') { const ch = myCc !== m.cc || myCcHide !== !!m.ccHide; myCc = m.cc; myCcHide = !!m.ccHide; myCcManual = !!m.ccManual; if (ch && screen === 'profile') setTimeout(() => go('profile'), 0); }
    if (typeof m.inline === 'boolean') { botInline = m.inline; try { localStorage.setItem('briz-inline', m.inline ? '1' : '0'); } catch (e) {} }
    if (typeof m.main === 'boolean') { mainApp = m.main; try { localStorage.setItem('briz-main', m.main ? '1' : '0'); } catch (e) {} }
    if (m.av && m.av !== myAv) { myAv = m.av; try { localStorage.setItem('briz-av', myAv); } catch (e) {} if (['profile', 'shop'].includes(screen)) go(screen); }
    if (document.hidden) ws.send(JSON.stringify({ t: 'friend_vis', hidden: true }));
    if (screen === 'room' && !wantRoom && !m.room) { // пока нас не было, комната закрылась
      toast(t('room_closed')); R = null; go('home');
    }
    const q = wsQueue; wsQueue = [];
    q.forEach(x => ws.send(JSON.stringify(x)));
    if (pendingWord && Date.now() - pendingWord.at < 6000) ws.send(JSON.stringify(pendingWord.msg)); // сервер сам проверит, что ход тот же
    pendingWord = null;
    if (screen === 'home') ws.send(JSON.stringify({ t: 'rooms' }));
    ws.send(JSON.stringify({ t: 'friends' }));
    ws.send(JSON.stringify({ t: 'contests' }));
    if (pendingFriendAdd) { ws.send(JSON.stringify({ t: 'friend_peek', id: pendingFriendAdd })); pendingFriendAdd = null; }
    setTimeout(gwNudge, 1200);
  } else if (m.t === 'room') {
    if (rankedWait && m.room.ranked) { // нашёлся соперник — сразу в партию
      rankedWait = null; closeSheet(); haptic('success');
      R = m.room; roomAt = Date.now();
      if (screen !== 'room') { go('room'); return; }
    }
    if (wantRoom && wantCode && m.room.code !== wantCode) return; // это старая комната, ждём нужную
    const prev = R;
    R = m.room; roomAt = Date.now();
    if (screen === 'room') { updateRoom(prev); chatSync(); drawRoomSettings(); }
    if (wantRoom) {
      wantRoom = false; wantCode = null;
      if (callFriend && R.host === myId) { send({ t: 'invite', id: callFriend }); callFriend = null; autoInvite = false; }
      else if (autoInvite && R.host === myId) { autoInvite = false; inviteFriends(); }
    }
  } else if (m.t === 'rooms') {
    openRooms = Array.isArray(m.list) ? m.list : [];
    if (screen === 'home') drawOpenRooms();
  } else if (m.t === 'typing') {
    if (R) R.typing = m.text;
    const el = document.getElementById('rtyping');
    if (el) el.textContent = m.text;
  } else if (m.t === 'friends') {
    FR = { friends: m.friends || [], incoming: m.incoming || [], outgoing: m.outgoing || [], loaded: true };
    if (screen === 'friends') drawFriends();
    if (TABS.some(x => x[0] === screen)) renderTabs(screen);
  } else if (m.t === 'friend_req') { toast(t('fr_wants', { n: esc(m.from.name) })); haptic('success'); }
  else if (m.t === 'friend_ok') { toast(t('fr_now')); haptic('success'); }
  else if (m.t === 'invited') showInvite(m);
  else if (m.t === 'contests') { CT = m; CT.at = Date.now(); if (screen === 'contests') drawContests(); if (screen === 'home') drawContestBanner(); }
  else if (m.t === 'c_won') { confetti(); haptic('success'); openSheet(t('contests'), `<p class="center big-msg">${esc(t('c_won_t', { t: m.title, p: m.prize }))}</p><button class="primary" id="cwok">OK</button>`, el => { el.querySelector('#cwok').onclick = closeSheet; }); }
  else if (m.t === 'nick_ok') {
    myNick = m.name; try { localStorage.setItem('briz-nick', myNick); } catch (e) {}
    closeSheet(); toast(t('nick_ok')); haptic('success'); if (screen === 'profile') go('profile');
  } else if (m.t === 'notify') { NOTIFY = { canWrite: !!m.canWrite, on: !!m.on, known: true, gift: typeof m.gift === 'string' ? m.gift : !!m.gift }; if (screen === 'profile') go('profile'); setTimeout(maybeGiftAsk, 1200);
  } else if (m.t === 'bal') {
    const done = new Set(m.done || []);
    S.earnQ = (S.earnQ || []).filter(x => !done.has(x.e));
    applyEarned(m.earned); flushEarn();
    if (m.bonus) { const a = m.bonusAmt || 15; today().bonus = a; save(); setTimeout(() => toast(L2(`🔥 ${m.bonus} ${t_n('days', m.bonus)} подряд! +${a} Briz`, `🔥 ${m.bonus} days in a row! +${a} Briz`), 'gold'), 600); }
  } else if (m.t === 'mpbriz') { // Briz за игру с друзьями (сервер сам считает, идут в недельный топ)
    applyEarned(m.earned);
    setTimeout(() => toast(L2(`+${m.n} Briz за игру с друзьями 🎉`, `+${m.n} Briz for playing with friends 🎉`), 'gold'), 900);
  } else if (m.t === 'report_ok') { closeSheet(); toast(t('rep_ok')); haptic('success');
  } else if (m.t === 'mod') { MOD = m.list || []; if (screen === 'mod') drawMod();
  } else if (m.t === 'mod_games') { showModGames(m);
  } else if (m.t === 'cc') { myCcHide = m.hide; if (typeof m.cc === 'string') { myCc = m.cc; myCcManual = !!m.manual; closeSheet(); } if (screen === 'profile') go('profile');
  } else if (m.t === 'profile' && m.p) {
    if (m.p.h2h) { const was = JSON.stringify(H2H[m.p.id]); H2H[m.p.id] = m.p.h2h; if (was !== JSON.stringify(m.p.h2h) && screen === 'room' && R && R.game && R.state === 'play') updateRoom(R); }
    fillProfileSheet(m.p);
  }
  else if (m.t === 'peek' && m.p) {  // открыли ссылку «добавь меня» — спросить подтверждение
    const isFr = FR.friends.some(x => x.id === m.p.id);
    if (!isFr) openSheet(t('fr_confirm', { n: esc(m.p.name) }), `<div class="psheet">${ava(m.p, 'big')}</div>
      <button class="primary big" id="pkadd">${t('fr_add')}</button><button class="secondary" id="pkno">${t('later')}</button>`,
    el => {
      el.querySelector('#pkadd').onclick = () => { send({ t: 'friend_add', id: m.p.id }); toast(t('fr_added')); closeSheet(); };
      el.querySelector('#pkno').onclick = closeSheet;
    });
  }
  else if (m.t === 'invite_sent') toast(t(m.how === 'app' ? 'inv_app' : m.how === 'bot' ? 'inv_bot' : 'inv_none'));
  else if (m.t === 'chat') onChat(m);
  else if (m.t === 'chathist') {
    if (R && m.code === R.code) {
      const first = CHAT.code !== m.code || !CHAT.list.length;
      if (CHAT.code !== m.code) CHAT = { code: m.code, list: [], seen: 0, ws };
      chatMerge(m.list || []);
      if (first && CHAT.list.length) CHAT.seen = CHAT.list[CHAT.list.length - 1].s; // старое при входе — не «новое»
      drawChat();
    }
  }
  else if (m.t === 'word') onWord(m);
  else if (m.t === 'aq_mine' || m.t === 'aq_quiz') onAbout(m);
  else if (m.t === 'stroke' || m.t === 'dclear' || m.t === 'draw_sync' || m.t === 'draw_word' || m.t === 'draw_choices' || m.t === 'guess') onDrawMsg(m);
  else if (m.t === 'boom') onBoom(m);
  else if (m.t === 'error' && m.text === 'auth') authExpired();
  else if (m.t === 'error' && /^aq_/.test(m.code || '')) {
    toast(m.code === 'aq_text' ? L2('В своём вопросе есть запрещённые слова или ссылки — исправь', 'Your question has banned words or links — please edit') : m.code === 'aq_limit' ? L2('Слишком много викторин за сутки', 'Too many quizzes today') : L2('Не получилось сохранить', 'Could not save'));
    if (AQ.draft) { AQ.draft.sent = false; const b = document.getElementById('aqsave'); if (b) b.disabled = false; }
  } else if (m.t === 'error' && wantCode && wantRoom && ['notfound', 'full'].includes(m.code)) {
    const old = wantCode;
    wantRoom = false; wantCode = null; R = null; callFriend = null;
    if (screen === 'room') go('home');
    deadInvite(m.code, m.dead, old);
  } else if (m.t === 'replay_ok') { // «сыграть снова»: комната создана, участникам ушли приглашения
    const got = (m.sent || []).filter(x => x.how !== 'none'), miss = (m.sent || []).filter(x => x.how === 'none');
    if (got.length) toast(L2('👋 Позвали: ', '👋 Invited: ') + got.map(x => esc(x.name)).join(', '));
    if (miss.length) setTimeout(() => { if (screen === 'room') inviteFriends(); }, 500); // бот не может им написать — отправь ссылку сам
  } else if (m.t === 'error') {
    toast(t('e_' + m.code));
    if (m.code === 'rkban' && rankedWait) { rankedWait = null; closeSheet(); }
    if (!wantRoom && ['nouser', 'toomany', 'notfriend', 'busy', 'slow', 'notfound'].includes(m.code)) return;
    callFriend = null;
    if (screen === 'room' && (!R || wantCode)) { wantRoom = false; wantCode = null; R = null; go('home'); }
  }
}

// Пришёл по ссылке, а комнаты уже нет (друг вышел) или она полная — не бросаем человека на главной, а предлагаем, что делать
function deadInvite(code, dead, old) {
  track('view', 'deadinvite', code, dead ? { mode: dead.mode, member: dead.member, n: (dead.with || []).length } : undefined);
  const full = code === 'full', dm = dead && MODES[dead.mode] ? dead.mode : null, who = dead && dead.with && dead.with.length ? dead.with : [];
  const names = who.map(x => esc(x.name)).join(', ');
  const h = full ? L2('Комната уже заполнена', 'The room is already full') : L2('Эта игра уже закончилась', 'This game is already over');
  const sub = full ? L2('Можно начать свою — это одно нажатие.', 'You can start your own in one tap.')
    : who.length ? L2(`Комната закрылась, но её можно вернуть одной кнопкой — приглашение получат: ${names}.`, `The room has closed, but you can bring it back in one tap — we'll invite: ${names}.`)
    : L2('Друг успел выйти. Начни свою игру и позови его снова — это одно нажатие.', 'Your friend has left. Start your own game and invite them again — it takes one tap.');
  const main = who.length && dm && old ? `<button class="primary big" data-dead="replay">${MODES[dm].icon} ${L2('Сыграть снова', 'Play again')} · ${MODES[dm].title}</button>`
    : dm ? `<button class="primary big" data-dead="${dm}">${MODES[dm].icon} ${L2('Позвать друга', 'Invite a friend')} · ${MODES[dm].title}</button>`
    : `<button class="primary big" data-dead="draw">🎨 ${L2('Позвать друга в Крокодил', 'Invite a friend to Draw & guess')}</button>`;
  const alt = dm && dm !== 'draw' ? 'draw' : 'quiz';
  openSheet('😕 ' + h, `<p class="small" style="margin:0 0 12px">${sub}</p>${main}
    <div class="mp-row" style="margin-top:8px"><button class="secondary" data-dead="${alt}">${MODES[alt].icon} ${MODES[alt].title}</button><button class="secondary" data-dead="find">🔎 ${t('find_game')}</button></div>
    <button class="secondary" data-dead="daily" style="margin-top:8px">📅 ${L2('Сыграть одному в игру дня', 'Play a daily game solo')}</button>`, d => {
    d.querySelectorAll('[data-dead]').forEach(b => b.onclick = () => {
      const a = b.dataset.dead; tap(); closeSheet(); track('tap', 'deadinvite', a);
      if (a === 'find') openFind();
      else if (a === 'daily') { const g = GAMES.find(x => !isDone(x.id)); go(g ? g.id : 'home'); }
      else if (a === 'replay') { if (needTelegram()) return; wantRoom = true; autoInvite = false; R = null; wantCode = null; send({ t: 'replay', code: old }); go('room'); }
      else { mpMode = a; S.mpMode = a; save(); playWithFriend(a); }
    });
  });
}

// «Позвать друзей» в комнате: список друзей (уведомление в приложении) + ссылка в чат
// Приглашённые друзья: ждём их в лобби полупрозрачной аватаркой с часами (10 минут или пока не зайдут)
const INVITED = {}; // код комнаты -> {id: {id, name, av, frame, ts}}
const pendingInv = () => {
  if (!R) return [];
  const m = INVITED[R.code] || {}, now = Date.now();
  return Object.values(m).filter(f => now - f.ts < 600000 && !R.players.some(p => p.id === f.id));
};
const agoText = ts => {
  if (!ts) return t('fr_offline');
  const m = Math.max(1, Math.round((Date.now() / 1000 - ts) / 60));
  if (m < 60) return L2(`в сети ${m} мин назад`, `online ${m} min ago`);
  const h = Math.round(m / 60);
  if (h < 24) return L2(`в сети ${h} ч назад`, `online ${h} h ago`);
  const d = Math.round(h / 24);
  return d === 1 ? L2('в сети вчера', 'online yesterday') : L2(`в сети ${d} дн назад`, `online ${d} days ago`);
};
function inviteFriends() {
  if (!R) return;
  const fr = FR.friends.filter(f => !R.players.some(p => p.id === f.id));
  if (!fr.length) return inviteByLink(); // друзей ещё нет — сразу выбор чата в Telegram
  const code = R.code, inv = INVITED[code] || (INVITED[code] = {});
  const status = f => f.online ? `<span class="iv-on"><i></i>${t(f.inRoom ? 'fr_inroom' : 'fr_online')}</span>` : `<span>${agoText(f.seen)}</span>`;
  const row = f => `<div class="iv-row" data-name="${esc((f.name || '').toLowerCase())}">${ava(f)}<span class="iv-t"><b>${esc(f.name)}</b>${status(f)}</span>
      ${inv[f.id] ? `<span class="iv-done">${LI(LIC.check)}${L2('Приглашён', 'Invited')}</span>` : `<button class="iv-go" data-call="${f.id}">${L2('Позвать', 'Invite')}</button>`}</div>`;
  openSheet(`<span>${L2('Позвать друзей', 'Invite friends')}</span><button class="sheet-x" id="ivx" aria-label="${t('close')}">✕</button>`,
    `${fr.length > 4 ? `<label class="iv-search"><svg class="li" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg><input id="ivq" placeholder="${L2('Поиск по имени', 'Search by name')}" autocomplete="off"></label>` : ''}
    <div class="iv-list">${fr.map(row).join('')}</div>
    <button class="primary iv-tg" id="bylink"><svg class="li" viewBox="0 0 24 24" aria-hidden="true"><path d="M21 4L3 11l6 2.5M21 4l-3 16-9-6.5M21 4L9 13.5V19l3-3.5"/></svg>${L2('Пригласить через Telegram', 'Invite via Telegram')}</button>
    <button class="linkbtn iv-copy" id="ivcopy"><svg class="li" viewBox="0 0 24 24" aria-hidden="true"><path d="M10 14a4.5 4.5 0 0 0 6.4 0l3.2-3.2a4.5 4.5 0 0 0-6.4-6.4L12 5.6M14 10a4.5 4.5 0 0 0-6.4 0l-3.2 3.2a4.5 4.5 0 0 0 6.4 6.4l1.2-1.2"/></svg>${L2('Скопировать ссылку', 'Copy link')}</button>`,
  el => {
    el.querySelector('.sheet').classList.add('ivsheet');
    el.querySelector('#ivx').onclick = () => { tap(); closeSheet(); };
    el.querySelectorAll('[data-call]').forEach(b => b.onclick = () => {
      const id = +b.dataset.call, f = fr.find(x => x.id === id);
      send({ t: 'invite', id }); tap(); haptic('success');
      inv[id] = { id, name: f.name, av: f.av, frame: f.frame, ts: Date.now() };
      b.outerHTML = `<span class="iv-done">${LI(LIC.check)}${L2('Приглашён', 'Invited')}</span>`;
      if (R && R.code === code && screen === 'room') updateRoom(R);
    });
    const q = el.querySelector('#ivq');
    if (q) q.oninput = () => { const v = q.value.trim().toLowerCase(); el.querySelectorAll('.iv-row').forEach(r => { r.hidden = !!v && !r.dataset.name.includes(v); }); };
    el.querySelector('#bylink').onclick = () => { closeSheet(); inviteByLink(); };
    el.querySelector('#ivcopy').onclick = () => { tap(); const link = BOT_START('r_' + code);
      if (navigator.clipboard) navigator.clipboard.writeText(link).then(() => toast(L2('Ссылка скопирована — вставь в чат', 'Link copied — paste it into a chat')), () => toast(link)); else toast(link); };
  });
  document.getElementById('sheet').classList.add('rsheet');
}
let inviting = false;
function inviteByLink() {
  if (!R || inviting) return;
  const link = BOT_START('r_' + R.code);
  const plain = () => tg.openTelegramLink('https://t.me/share/url?url=' + encodeURIComponent(link) +
    '&text=' + encodeURIComponent(MODES[R.mode].icon + ' ' + t('inv_text', { g: MODES[R.mode].title })));
  // На компьютере окно «Share Message» не закрывается само — там шлём через обычный выбор чата.
  // готовое сообщение с кнопкой — и на телефоне, и на компьютере (если Telegram это умеет)
  if (tg.shareMessage && tg.isVersionAtLeast && tg.isVersionAtLeast('8.0')) {
    inviting = true;
    const code = R.code;
    api('/api/invite', { code })
      .then(({ data }) => { if (R && R.code === code && screen === 'room') sendPrepared(data.id, () => inlineShare('r_' + code) || plain()); })
      .catch(() => { if (R && R.code === code) plain(); })
      .finally(() => { inviting = false; });
  } else if (!inlineShare('r_' + R.code)) plain();
}

// ---------- Экран комнаты ----------
const deco = id => (typeof frameDecoHTML === 'function' && /^[a-z]{1,16}$/.test(id || '') ? frameDecoHTML(id) : ''); // украшение рамки (framedeco.js)
const hasDeco = id => typeof FRAME_DECO === 'object' && !!FRAME_DECO[id] && id !== 'defs';
const frameRing = id => (FRAMES.find(f => f.id === id) || FRAMES[0]).ring;
const ava = (p, cls) => `<span class="mava fr-${esc(p.frame || 'breeze')} ${cls || ''}${cls === 'stk' ? '' : ' dk'}" style="--ring:${frameRing(p.frame)}">${cls === 'stk' ? '' : deco(p.frame)}<span>${esc(([...(p.name || '?')][0] || '?').toUpperCase())}${p.id === -1 || p.bot ? '<img class="avimg botimg" src="img/brizik_face.png" alt="" draggable="false">' : p.id === myTgId && myPhoto ? myPhotoImg(p.av) : avaImg(p.id, p.av)}</span>${(p.id === myTgId ? (myCcHide ? '' : myCc) : p.cc) ? `<i class="ccf">${flagOf(p.id === myTgId ? myCc : p.cc)}</i>` : ''}</span>`;
const pcos = p => (p && p.cos) || {};
const hearts = p => Array.from({ length: Math.max(0, p.lives) }, (_, i) => lifeIcon(pcos(p).heart, i)).join('') + lifeLost(pcos(p).heart).repeat(Math.max(0, 3 - p.lives));
const OLD_SKINS = new Set(['wood', 'green', 'ice', 'candy']); // старые скины шахмат — только у купивших
const OLD_HEARTS = new Set(['orange', 'yellow', 'green', 'blue', 'purple', 'star', 'bolt', 'pizza', 'flower']);
const promptText = r => r.mode === 'chain' ? t('on_letter', { p: r.prompt.toUpperCase() }) : r.prompt.toUpperCase();

// ---------- Лобби: кратко что выбрано + настройки ведущего в шторке ----------
const langName = l => (LANGS.find(x => x[0] === l) || ['', '', l])[2];
// тонкие значки для лобби и настроек (как в макете владельца 26.12)
const LI = (d, cls) => `<svg class="li ${cls || ''}" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
const LIC = {
  copy: '<rect x="8" y="8" width="12" height="12" rx="2.5"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
  back: '<path d="M19 12H5M11 6l-6 6 6 6"/>',
  gear: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
  help: '<circle cx="12" cy="12" r="9.5"/><path d="M9.3 9.2a2.8 2.8 0 0 1 5.4 1c0 1.9-2.7 2.5-2.7 4"/><circle cx="12" cy="17.3" r=".6" fill="currentColor"/>',
  lock: '<rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  globe: '<circle cx="12" cy="12" r="9.5"/><path d="M2.5 12h19M12 2.5c2.6 2.8 3.9 6 3.9 9.5s-1.3 6.7-3.9 9.5c-2.6-2.8-3.9-6-3.9-9.5s1.3-6.7 3.9-9.5z"/>',
  pad: '<path d="M7 7h10a5 5 0 0 1 5 5.5l-.4 3A3 3 0 0 1 16.4 17L15 15.5H9L7.6 17a3 3 0 0 1-5.2-1.5l-.4-3A5 5 0 0 1 7 7z"/><path d="M7.5 10v4M5.5 12h4"/><circle cx="15.5" cy="11" r=".7" fill="currentColor"/><circle cx="17.5" cy="13" r=".7" fill="currentColor"/>',
  layers: '<path d="M12 3l9 5-9 5-9-5 9-5z"/><path d="M3 12.5l9 5 9-5M3 16.5l9 5 9-5"/>',
  bars: '<path d="M5 20v-5M10 20v-9M15 20V7M20 20V4"/>',
  topic: '<path d="M4 5h7v7H4zM13 5h7v7h-7zM4 14h7v6H4zM13 14h7v6h-7z"/>',
  clock: '<circle cx="12" cy="12" r="9.5"/><path d="M12 7v5l3 2"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M3.5 6.5l8.5 6.5 8.5-6.5"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
};
const noEmo = s => String(s).replace(/^\S+\s/, ''); // «🟡 Средний» → «Средний»
function lobbyTags() {
  const p = [];
  if (R.mode === 'chess') p.push(tcLabel(R.tc));
  else {
    if (SCORED.includes(R.mode)) p.push(t('rounds_n', { n: R.rounds }));
    p.push(noEmo(t('lvl_' + R.level)));
    if (R.mode !== 'math') p.push(langName(R.lang));
  }
  return p;
}
const LVL_SHORT = { easy: ['Легко', 'Easy'], normal: ['Средне', 'Medium'], hard: ['Сложно', 'Hard'] };
const topicLabel = tp => { tp = normTopic(tp); return tp === 'all' ? noEmo(t('qc_all')) : tp.split(',').map(x => noEmo(t('qc_' + x))).join(', '); };
const ROOM_LANGS = () => LANGS.map(l => l[0]).filter(l => R.mode !== 'quiz' || LANGS_ON.includes(l));
const swHtml = (id, on, label) => `<button class="sw ${on ? 'on' : ''}" id="${id}" role="switch" aria-checked="${on}" aria-label="${esc(label)}"><i></i></button>`;
function openRoomSettings() {
  if (!R || R.host !== myId) return;
  openSheet(`<span>${L2('Настройки комнаты', 'Room settings')}</span><button class="sheet-x" id="rsetx" aria-label="${t('close')}">✕</button>`, '<div id="rset"></div>');
  document.getElementById('sheet').classList.add('rsheet');
  document.getElementById('rsetx').onclick = () => { tap(); closeSheet(); };
  drawRoomSettings();
}
// вложенный выбор (игра, язык, темы): своя шторка, после выбора — назад в настройки
function roomSubPick(title, opts, cur, onPick) {
  openSheet(title, opts.map(([v, ic, name]) => `<button class="sheet-opt ${v === cur ? 'on' : ''}" data-v="${v}"><span>${ic}</span>${name}${v === cur ? '<i>✓</i>' : ''}</button>`).join(''),
    el => el.querySelectorAll('[data-v]').forEach(o => o.onclick = () => { tap(); if (o.dataset.v !== cur) onPick(o.dataset.v); openRoomSettings(); }));
  document.getElementById('sheet').classList.add('rsheet');
}
function drawRoomSettings() { // перерисовка при каждом обновлении комнаты, если шторка открыта
  const el = document.getElementById('rset');
  if (!el) return;
  if (!R || R.host !== myId || R.state !== 'lobby') return closeSheet();
  const row = (id, ic, label, val) => `<button class="rs-row" id="${id}">${LI(LIC[ic])}<span class="rs-l">${label}</span><span class="rs-v">${val}</span><i class="rs-go">›</i></button>`;
  el.innerHTML = `<div class="rs">${R.mode === 'chess'
    ? `<div class="rs-blk"><span class="rs-h">${LI(LIC.clock)}<span class="rs-l">${noEmo(t('tc_label')).replace(/:$/, '')}</span></span>${tcChips(R.tc, 'data-rtc')}</div>`
    : `${row('rs-game', 'pad', L2('Игра', 'Game'), MODES[R.mode].title)}
      ${R.mode === 'quiz' ? row('rs-topic', 'topic', L2('Темы', 'Topics'), esc(topicLabel(R.topic || 'all'))) : ''}
      ${SCORED.includes(R.mode) ? `<div class="rs-row nohov">${LI(LIC.layers)}<span class="rs-l">${L2('Раунды', 'Rounds')}</span><span class="rs-step">
        <button class="stp" data-rrnd="-1" aria-label="−">−</button><b>${R.roundsSet || ROUNDS_DEF[R.mode] || 10}</b><button class="stp" data-rrnd="1" aria-label="+">+</button></span></div>` : ''}
      <div class="rs-blk"><span class="rs-h">${LI(LIC.bars)}<span class="rs-l">${L2('Сложность', 'Difficulty')}</span></span>
        <div class="seg" role="radiogroup">${LEVELS.map(v => `<button class="${v === R.level ? 'on' : ''}" data-rlvl="${v}" role="radio" aria-checked="${v === R.level}">${L2(...LVL_SHORT[v])}</button>`).join('')}</div></div>
      ${R.mode === 'math' ? '' : row('rs-lang', 'globe', L2('Язык слов', 'Word language'), `${langFlag(R.lang)} ${langName(R.lang)}`)}`}
    ${R.auto ? '' : `<div class="rs-row nohov">${LI(LIC.lock)}<span class="rs-l">${L2('Закрытая комната', 'Private room')}<small>${L2('Только по приглашению', 'Invite only')}</small></span>${swHtml('rpub', !R.public, L2('Закрытая комната', 'Private room'))}</div>`}
    </div><button class="primary rs-save" id="rsetok">${LI(LIC.check)}${L2('Сохранить', 'Save')}</button>`;
  // выбор ведущего запоминаем — следующая комната и быстрый поиск будут с теми же настройками
  const keep = (k, v) => { S[k] = v; save(); };
  const on = (sel, f) => { const b = el.querySelector(sel); if (b) b.onclick = () => { tap(); f(b); }; };
  on('#rs-game', () => roomSubPick(L2('Выбери игру', 'Choose a game'), WORD_MODES.map(id => [id, giMode(id), MODES[id].title]), R.mode,
    v => { keep('mpMode', mpMode = v); send({ t: 'mode', mode: v }); }));
  on('#rs-lang', () => roomSubPick(t('lang_pick'), ROOM_LANGS().map(l => [l, langFlag(l), langName(l)]), R.lang,
    v => { keep('wlang', v); send({ t: 'lang', lang: v }); }));
  on('#rs-topic', () => {
    openSheet(noEmo(t('qc_label')).replace(/:$/, ''), `<div id="rtop"></div><button class="primary" id="rtopok">${t('tc_ok')}</button>`, d => {
      const draw = () => { d.querySelector('#rtop').innerHTML = topicChips(R.topic || 'all', 'data-rtopic');
        d.querySelectorAll('[data-rtopic]').forEach(b => b.onclick = () => { tap(); const v = toggleTopic(normTopic(R.topic), b.dataset.rtopic); keep('qtopic', v); R.topic = v; send({ t: 'set', topic: v }); draw(); }); };
      draw(); d.querySelector('#rtopok').onclick = () => { tap(); openRoomSettings(); };
    });
    document.getElementById('sheet').classList.add('rsheet');
  });
  el.querySelectorAll('[data-rlvl]').forEach(b => b.onclick = () => { tap(); keep('level', b.dataset.rlvl); send({ t: 'set', level: b.dataset.rlvl }); });
  el.querySelectorAll('[data-rrnd]').forEach(b => b.onclick = () => { tap(); const v = stepRounds(R.roundsSet, R.mode, +b.dataset.rrnd); keep('rounds', v); send({ t: 'set', rounds: v }); });
  el.querySelectorAll('[data-rtc]').forEach(b => b.onclick = () => { tap(); keep('chessTc', b.dataset.rtc); send({ t: 'set', tc: b.dataset.rtc }); });
  el.querySelectorAll('[data-tccustom]').forEach(b => b.onclick = () => { tap(); pickCustomTc(R.tc, v => { keep('chessTc', v); send({ t: 'set', tc: v }); openRoomSettings(); }); });
  on('#rpub', () => send({ t: 'public', on: !R.public }));
  on('#rsetok', () => closeSheet());
}

// ---------- Жалоба на игрока (после игры) ----------
function openReport() {
  const pn = id => { const p = (R.players || []).find(x => x.id === id); return p ? p.name : (R.pnames || {})[id] || '?'; };
  const others = Object.keys(R.pnames || {}).map(Number).filter(id => id !== myId);
  let who = others.length === 1 ? others[0] : null, why = null;
  const draw = el => {
    el.querySelector('.sheet-body').innerHTML = `
      ${others.length > 1 ? `<div class="setrow"><span class="small">${t('rep_who')}</span>${chips(others.map(String), String(who), 'data-rw', id => esc(pn(+id)))}</div>` : `<p class="center"><b>${esc(pn(who))}</b></p>`}
      <div class="setrow"><span class="small">${t('rep_why')}</span>${chips(['engine', 'chat', 'other'], why, 'data-ry', v => t('rep_' + v))}</div>
      <p class="small">${t('rep_note')}</p>
      <button class="primary" id="repgo" ${who && why ? '' : 'disabled'}>${t('rep_send')}</button>`;
    el.querySelectorAll('[data-rw]').forEach(b => b.onclick = () => { tap(); who = +b.dataset.rw; draw(el); });
    el.querySelectorAll('[data-ry]').forEach(b => b.onclick = () => { tap(); why = b.dataset.ry; draw(el); });
    el.querySelector('#repgo').onclick = () => { if (!who || !why) return; tap(); send({ t: 'report', id: who, reason: why }); };
  };
  openSheet('🚩 ' + t('rep_btn'), '', draw);
}

// ---------- Модерация (только для организатора) ----------
let MOD = null;
function renderMod() {
  if (!isAdmin) return go('profile');
  $app.innerHTML = `${gameBar()}<h2 class="h">🛡 ${t('mod_title')}</h2><p class="small sub">${t('mod_sub')}</p><div id="modlist"><p class="small center">${t('loading')}</p></div>`;
  send({ t: 'mod' });
  drawMod();
}
function drawMod() {
  const el = document.getElementById('modlist');
  if (!el || !MOD) return;
  el.innerHTML = MOD.length ? MOD.map(u => `<div class="modrow">
      <div class="modinfo"><b>${esc(u.name)}</b>${u.ban ? ' <span class="tag">⛔</span>' : ''}
        <small>🚩 ${u.rep} (🤖 ${u.eng}) · 👀 ${u.away} · 💣 ${u.bomb} · ♟️ ${u.chess}</small></div>
      <button class="secondary" data-mg="${u.id}">${t('mod_open')}</button></div>`).join('')
    : `<p class="small center">${t('mod_empty')}</p>`;
  el.querySelectorAll('[data-mg]').forEach(b => b.onclick = () => { tap(); send({ t: 'mod_games', id: +b.dataset.mg }); });
}
function showModGames(m) {
  const u = (MOD || []).find(x => x.id === m.id) || {};
  const day = ts => new Date(ts * 1000).toLocaleString(LANG === 'ru' ? 'ru' : 'en', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  openSheet('🛡 ' + esc(m.name), `
    <div class="mp-row">
      <button class="secondary" data-mr="chess">${t('mod_reset')}: ${t('mode_chess')}</button>
      <button class="secondary" data-mr="bomb">${t('mod_reset')}: ${t('mode_bomb')}</button></div>
    <button class="${u.ban ? 'secondary' : 'primary'}" id="mban">${u.ban ? t('mod_unban') : t('mod_ban')}</button>
    <h3 class="h">${t('mod_reports')}</h3>
    ${m.reports.length ? m.reports.map(r => `<div class="small">${day(r.ts)} · ${esc(r.from)} · ${t('rep_' + r.reason)} · ${esc(r.game)}</div>`).join('') : `<p class="small">—</p>`}
    <h3 class="h">${t('mod_games')}</h3>
    ${m.games.length ? m.games.map(g => `<details class="modgame"><summary>${day(g.ts)} · ${g.game === 'chess' ? '♟️' : '💣'} ${g.won ? '✅' : '❌'} vs ${esc(g.opp)} · 👀 ${g.away[0]}× / ${g.away[1]} ${t('b_sec')}</summary>
      ${g.moves.length ? `<div class="small mono">${g.moves.map((mv, i) => `${i % 2 ? '' : (i / 2 + 1) + '.'} ${mv[0]} <i>${mv[1]}s</i>`).join(' ')}</div>` : ''}</details>`).join('') : `<p class="small">—</p>`}`, el => {
    el.querySelectorAll('[data-mr]').forEach(b => b.onclick = () => { if (!confirm(t('mod_sure'))) return; tap(); send({ t: 'mod_reset', id: m.id, game: b.dataset.mr }); closeSheet(); });
    el.querySelector('#mban').onclick = () => { if (!confirm(t('mod_sure'))) return; tap(); send({ t: 'mod_ban', id: m.id, on: !u.ban }); closeSheet(); };
  });
}

// ---------- Страна вручную (флаг по IP врёт, если включён VPN) ----------
const CC_LIST = 'AD AE AF AG AL AM AO AR AT AU AZ BA BB BD BE BF BG BH BI BJ BN BO BR BS BT BW BY BZ CA CD CF CG CH CI CL CM CN CO CR CU CV CY CZ DE DJ DK DM DO DZ EC EE EG ER ES ET FI FJ FR GA GB GD GE GH GM GN GQ GR GT GW GY HK HN HR HT HU ID IE IL IN IQ IR IS IT JM JO JP KE KG KH KM KN KP KR KW KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MG MK ML MM MN MR MT MU MV MW MX MY MZ NA NE NG NI NL NO NP NZ OM PA PE PG PH PK PL PS PT PY QA RO RS RU RW SA SB SC SD SE SG SI SK SL SM SN SO SR SS ST SV SY SZ TD TG TH TJ TL TM TN TO TR TT TW TZ UA UG US UY UZ VA VC VE VN VU WS YE ZA ZM ZW'.split(' ');
const ccName = cc => { try { return new Intl.DisplayNames([LANG], { type: 'region' }).of(cc) || cc; } catch (e) { return cc; } };
function openCountryPick() {
  if (!(wsOpen && ws && ws.readyState === 1)) return toast(t('connecting'));
  const top = ['RU', 'UA', 'BY', 'KZ', 'UZ', 'KG', 'AM', 'GE', 'AZ', 'MD', 'US', 'DE'];
  const all = CC_LIST.map(c => [c, ccName(c)]).sort((a, b) => a[1].localeCompare(b[1], LANG));
  const row = ([c, n]) => `<button class="ccrow ${c === myCc && myCcManual ? 'on' : ''}" data-cc="${c}"><span>${flagOf(c)}</span>${esc(n)}</button>`;
  openSheet('🏳️ ' + t('cc_country'), `<p class="small">${t('cc_why')}</p>
    <button class="secondary ${myCcManual ? '' : 'on'}" data-cc="">🌐 ${t('cc_auto_btn')}</button>
    <input class="ccsearch" id="ccq" placeholder="${t('cc_search')}" autocomplete="off">
    <div class="cclist" id="cclist">${top.map(c => [c, ccName(c)]).map(row).join('')}<hr>${all.map(row).join('')}</div>`, el => {
    const bind = () => el.querySelectorAll('[data-cc]').forEach(b => b.onclick = () => { tap(); send({ t: 'cc_set', cc: b.dataset.cc }); });
    bind();
    el.querySelector('#ccq').oninput = e => {
      const q = e.target.value.trim().toLowerCase();
      el.querySelector('#cclist').innerHTML = (q ? all.filter(([c, n]) => n.toLowerCase().includes(q) || c.toLowerCase() === q) : all).map(row).join('');
      bind();
    };
  });
}

// ---------- Напоминания о серии (бот пишет в Telegram) ----------
let NOTIFY = { canWrite: false, on: true, known: false };
function sendNotify(extra) {
  if (!(wsOpen && ws && ws.readyState === 1)) return;
  const u = tg.initDataUnsafe && tg.initDataUnsafe.user;
  let g = false; try { g = localStorage.getItem('briz-wgrant') === '1'; } catch (e) {} // разрешил, но сокет мог быть закрыт — шлём при каждом входе
  ws.send(JSON.stringify(Object.assign({ t: 'notify', tz: -new Date().getTimezoneOffset() }, (u && u.allows_write_to_pm) || g ? { granted: true } : {}, extra)));
}
// Telegram спрашивает: «Разрешить боту писать вам?» (Bot API 6.9+). Если уже разрешено — сразу ok
function askWrite(cb, okMsg) {
  if (NOTIFY.canWrite) return cb(true);
  if (!(tg.requestWriteAccess && tg.isVersionAtLeast && tg.isVersionAtLeast('6.9'))) { toast(t('n_old')); return cb(false); }
  try { tg.requestWriteAccess(ok => { if (ok) { try { localStorage.setItem('briz-wgrant', '1'); } catch (e) {} toast(okMsg || t('n_on')); haptic('success'); } cb(!!ok); }); } catch (e) { cb(false); }
}
// Окно «Подарки от Briz»: без разрешения писать бот не может прислать подарок (Telegram: «user not found»).
// Показываем на главной при каждом запуске, пока не разрешат («Позже» — до следующего запуска)
var giftAskDone = false, giftAskHold = false; // var: closeSheet() может вызваться раньше этой строки
// Done — ответил («Хочу»/«Позже») до следующего запуска; Hold — окно уже было на этом заходе на главную (закрыл свайпом — покажем при следующем)
function maybeGiftAsk() {
  if (!inTelegram || NOTIFY.canWrite || !NOTIFY.known || (giftAskDone && !NOTIFY.gift) || giftAskHold || screen !== 'home' || document.getElementById('sheet')) return;
  const ae = document.activeElement; if (ae && /INPUT|TEXTAREA/.test(ae.tagName)) return; // человек что-то вводит (код комнаты) — не мешаем
  if (!(tg.requestWriteAccess && tg.isVersionAtLeast && tg.isVersionAtLeast('6.9'))) return;
  if (!NOTIFY.gift && !S.lastPlayed) return; // сначала пусть сыграет хоть одну игру — просить разрешение до первой игры рано
  giftAskHold = true;
  track('prompt', 'gift', { a: 'show', pending: !!NOTIFY.gift });
  const g = NOTIFY.gift, ge = typeof g === 'string' ? esc(g) : '🧸'; // организатор уже подарил подарок — он ждёт, пока игрок разрешит боту писать
  openSheet(g ? L2('🎁 Тебе подарок!', '🎁 You have a gift!') : t('g_ask_t'), `<div class="gask"><div class="gask-ico">${g ? ge : '🎁🧸'}</div><p>${g
      ? L2(`Подарок ${ge} за активную игру в Briz уже ждёт тебя! Нажми кнопку и разреши боту отправить его — подарок придёт прямо в Telegram.`, `A gift ${ge} for playing Briz is waiting for you! Tap the button and let the bot send it — the gift will arrive right in Telegram.`)
      : t('g_ask_sub')}</p>
    <button class="primary" id="gyes">${g ? L2(`${ge} Забрать подарок`, `${ge} Get my gift`) : t('g_ask_yes')}</button><button class="linkbtn" id="gno">${t('g_ask_no')}</button></div>`, el => {
    el.querySelector('#gyes').onclick = () => { tap(); giftAskDone = true; track('prompt', 'gift', { a: 'yes' }); askWrite(ok => { track('prompt', 'gift', { a: ok ? 'granted' : 'denied' }); if (document.getElementById('sheet') === el) closeSheet(); if (ok) { NOTIFY.gift = false; sendNotify({ granted: true }); } },
      g ? L2(`Готово! Подарок ${ge} уже летит к тебе`, `Done! Your gift ${ge} is on its way`) : t('g_ask_ok')); };
    el.querySelector('#gno').onclick = () => { tap(); giftAskDone = true; track('prompt', 'gift', { a: 'later' }); closeSheet(); };
  });
}
// После партии с друзьями: «разреши боту писать — друг сможет звать тебя одной кнопкой» (раз за запуск, не чаще раза в 2 дня)
let writeAskDone = false;
function askWriteAfterGame() {
  if (writeAskDone || !inTelegram || NOTIFY.canWrite || !NOTIFY.known || Date.now() - (S.wAskAt || 0) < 2 * 86400000) return;
  if (!(tg.requestWriteAccess && tg.isVersionAtLeast && tg.isVersionAtLeast('6.9'))) return;
  const code = R && R.code;
  setTimeout(() => {
    if (writeAskDone || screen !== 'room' || !R || R.code !== code || R.state !== 'over' || document.getElementById('sheet') || NOTIFY.canWrite) return;
    writeAskDone = true; S.wAskAt = Date.now(); save();
    track('prompt', 'write', { a: 'show' });
    openSheet(L2('👋 Чтобы друзья могли тебя звать', '👋 So friends can call you'), `<div class="gask"><div class="gask-ico">📨</div><p>${L2('Разреши боту Briz писать тебе — тогда друг сможет позвать тебя в игру одной кнопкой, а бот напомнит про серию и новые игры. Спама не будет.', 'Allow the Briz bot to message you — then a friend can call you into a game in one tap, and the bot will remind you about your streak and new games. No spam.')}</p>
      <button class="primary" id="wyes">✅ ${L2('Разрешить', 'Allow')}</button><button class="linkbtn" id="wno">${t('g_ask_no')}</button></div>`, el => {
      el.querySelector('#wyes').onclick = () => { tap(); track('prompt', 'write', { a: 'yes' }); askWrite(ok => { track('prompt', 'write', { a: ok ? 'granted' : 'denied' }); if (document.getElementById('sheet') === el) closeSheet(); if (ok) sendNotify({ granted: true }); },
        L2('Готово! Теперь друзья смогут тебя звать 👋', 'Done! Now friends can call you 👋')); };
      el.querySelector('#wno').onclick = () => { tap(); track('prompt', 'write', { a: 'later' }); closeSheet(); };
    });
  }, 2500);
}
// Предложение после игры: не чаще раза в 3 дня, только если бот ещё не может писать
function notifyAskHtml() {
  return ''; // 2.01.2027: отдельного вопроса «напоминать?» больше нет — напоминания идут всем, кто разрешил боту писать (отписка — кнопкой под сообщением или в профиле)
  if (!inTelegram || NOTIFY.canWrite || !wsOpen || Date.now() - (S.notifyAsked || 0) < 3 * 86400000) return '';
  return `<div class="nask"><b>🔔 ${t('n_ask')}</b><small>${t('n_ask_sub')}</small>
    <div class="mp-row"><button class="primary" id="nyes">${t('n_yes')}</button><button class="secondary" id="nno">${t('n_no')}</button></div></div>`;
}
function bindNotifyAsk() {
  const y = document.getElementById('nyes'), n = document.getElementById('nno');
  const hide = () => { S.notifyAsked = Date.now(); save(); const b = document.querySelector('.nask'); if (b) b.remove(); };
  if (y) y.onclick = () => { tap(); askWrite(ok => { hide(); if (ok) sendNotify({ granted: true, on: true }); }); };
  if (n) n.onclick = () => { tap(); hide(); };
}

// ---------- Чат комнаты ----------
let CHAT = { code: null, list: [], seen: 0, ws: null }; // seen — номер последнего прочитанного сообщения
// добавить сообщения без дублей (история и живые сообщения могут прийти в любом порядке)
const chatMerge = ms => { const by = new Map(CHAT.list.map(m => [m.s, m])); for (const m of ms) if (m && m.s) by.set(m.s, m); CHAT.list = [...by.values()].sort((a, b) => a.s - b.s).slice(-40); };
const QUICK = ['👍', '😂', '🔥', 'GG', '😮', '👏', '😭', '🤝'];
// кнопка 💬 и счётчик непрочитанных; при входе в комнату просим историю
function chatSync() {
  const btn = document.getElementById('chatbtn');
  if (!btn) return;
  const ok = !!(R && !R.bot);
  btn.hidden = !ok;
  if (!ok) return;
  if (CHAT.code !== R.code) CHAT = { code: R.code, list: [], seen: 0, ws: null };
  if (CHAT.ws !== ws && ws && ws.readyState === 1) { CHAT.ws = ws; send({ t: 'chathist' }); } // и после переподключения
  const n = CHAT.list.filter(m => m.s > CHAT.seen).length, b = document.getElementById('chatn');
  if (b) { b.hidden = n <= 0 || S.chatOff; b.textContent = n > 9 ? '9+' : n; }
}
const chatLine = m => `<div class="cmsg ${m.id === myId ? 'me' : ''}"><b>${esc(m.n)}</b><span>${esc(m.x)}</span></div>`;
function drawChat() {
  const box = document.getElementById('chatlist');
  if (box) {
    box.innerHTML = CHAT.list.length ? CHAT.list.map(chatLine).join('') : `<p class="small center">${t('chat_empty')}</p>`;
    box.scrollTop = box.scrollHeight;
    CHAT.seen = CHAT.list.length ? CHAT.list[CHAT.list.length - 1].s : 0;
  }
  chatSync();
}
function openChat() {
  if (screen !== 'room' || !R || CHAT.code !== R.code) return;
  openSheet(`💬 ${t('chat')}`, `<div class="chatlist" id="chatlist"></div>
    <div class="chatquick">${QUICK.map(q => `<button class="cq" data-q="${q}">${q}</button>`).join('')}</div>
    <form class="chatform" id="chatform"><input id="chatin" maxlength="150" autocomplete="off" placeholder="${t('chat_ph')}" aria-label="${t('chat_ph')}"><button class="primary" aria-label="${t('chat_send')}">➤</button></form>
    <label class="chatoff"><input type="checkbox" id="chatoff" ${S.chatOff ? 'checked' : ''}> ${t('chat_off')}</label>`, el => {
    const sendMsg = x => { x = x.trim(); if (!x) return; if (!(ws && ws.readyState === 1)) return toast(t('send_offline')); send({ t: 'chat', text: x }); tap(); };
    el.querySelectorAll('[data-q]').forEach(b => b.onclick = () => sendMsg(b.dataset.q));
    el.querySelector('#chatform').onsubmit = e => { e.preventDefault(); const i = el.querySelector('#chatin'); sendMsg(i.value); i.value = ''; };
    el.querySelector('#chatoff').onchange = e => { S.chatOff = e.target.checked; save(); chatSync(); };
  });
  drawChat();
}
function onChat(m) {
  if (!R || m.code !== R.code || !m.m) return;
  if (CHAT.code !== R.code) CHAT = { code: R.code, list: [], seen: 0, ws: null };
  chatMerge([m.m]);
  if (document.getElementById('chatlist')) return drawChat();
  chatSync();
  if (m.m.id !== myId && !S.chatOff && screen === 'room') chatBubble(m.m);
}
// новое сообщение коротко показываем поверх игры
function chatBubble(m) {
  let b = document.getElementById('chatbubble');
  if (!b) { b = document.createElement('div'); b.id = 'chatbubble'; b.className = 'chatbubble'; document.body.appendChild(b); b.onclick = () => { b.classList.remove('on'); openChat(); }; }
  b.innerHTML = chatLine(m);
  b.classList.add('on');
  clearTimeout(b._t); b._t = setTimeout(() => b.classList.remove('on'), 3500);
}

const roomCodeHtml = () => `<span>${esc(t('room', { c: R.code }))}</span>${LI(LIC.copy)}`;
function renderRoom() {
  if (!R) net();
  document.body.classList.add('inroom');
  $app.innerHTML = `<div class="gamebar rbar">
      ${nativeBack ? '<span></span>' : `<button class="back rback" data-go="home" aria-label="${t('exit')}">${LI(LIC.back)}</button>`}
      <button class="rcode" id="rcode" aria-label="${L2('Скопировать код комнаты', 'Copy room code')}">${R ? roomCodeHtml() : '…'}</button>
      <span class="gbright"><button class="chatbtn" id="chatbtn" aria-label="${t('chat')}" hidden>💬<i id="chatn" hidden></i></button></span></div>
    <div id="rbody">${R ? '' : `<div class="rwait">${t('connecting')}</div>`}</div>`;
  if (R) updateRoom(null);
  document.getElementById('rcode').onclick = () => {
    if (!R) return; tap(); const c = R.code, ok = () => { toast(L2('Код скопирован: ', 'Code copied: ') + c); haptic('success'); };
    if (navigator.clipboard) navigator.clipboard.writeText(c).then(ok, () => toast(c)); else toast(c);
  };
  document.getElementById('chatbtn').onclick = () => { tap(); openChat(); };
  chatSync();
  const iv = setInterval(() => {
    const el = document.getElementById('rauto');
    if (el && R && R.autostartIn != null) el.textContent = Math.max(0, R.autostartIn - Math.floor((Date.now() - roomAt) / 1000));
    drawFuse();
    drawBoardClock();
    const ba = document.getElementById('botask');
    if (ba && ba.hidden && R && R.botIn != null && (Date.now() - roomAt) / 1000 >= R.botIn) { ba.hidden = false; haptic('success'); track('prompt', 'trainer', { a: 'show', mode: R.mode }); }

  }, 100);
  // нажатие в любое место игрового поля ставит курсор в поле ввода (легче попасть пальцем)
  const tapFocus = e => {
    const inp = document.getElementById('winput'), form = document.getElementById('wform');
    if (!inp || !form || form.hidden || e.target.closest('button, input, a, [data-uid], #wform, .sheet-wrap')) return;
    inp.focus();
  };
  $app.addEventListener('click', tapFocus);
  cleanup = next => {
    clearInterval(iv);
    $app.removeEventListener('click', tapFocus);
    if (next === 'room') return; // перерисовка той же комнаты — не выходим
    const cb = document.getElementById('chatbubble'); if (cb) cb.remove();
    document.body.classList.remove('inroom', 'inlobby');
    wsQueue = []; send({ t: 'leave' }); R = null; wantRoom = false; autoInvite = false; callFriend = null;
  };
}

// Версия приложения: сервер сообщает минимальную нужную; старая копия из кэша Telegram просит обновиться
const APP_VER = 11;
// Пример «Математики»: сервер присылает готовую строку с «?» (может быть в несколько строк: уравнения, функции)
const mathPrompt = p => {
  p = String(p || ''); if (!p.includes('?')) p += ' = ?'; // старый сервер присылал без «= ?»
  const lines = p.split('\n');
  const long = p.length > 14 || lines.length > 1;
  return `<div class="mathq ${long ? 'long' : ''}">${lines.map(l => `<div class="${l.includes('?') ? 'mq' : 'msub'}">${esc(l).replace('?', '<span>?</span>')}</div>`).join('')}</div>`;
};
function hardReload() { // перезагрузка в обход кэша
  try { const u = new URL(location.href); u.searchParams.set('r', Date.now()); location.replace(u.toString()); } catch (e) { location.reload(); }
}
const updateBox = () => `<div class="rwait"><p>🔄 ${t('need_update')}</p><button class="primary" id="hardreload">${t('update_now')}</button></div>`;
function updateRoom(prev) {
  const body = document.getElementById('rbody');
  if (!body || !R) return;
  if (!MODES[R.mode]) { // режим из новой версии, а у нас старая копия
    body.innerHTML = updateBox(); document.getElementById('hardreload').onclick = hardReload; return;
  }
  document.getElementById('rcode').innerHTML = roomCodeHtml();
  document.body.classList.toggle('inlobby', R.state === 'lobby' && !R.ranked); // место под кнопки внизу
  const meP = R.players.find(p => p.id === myId);
  const isHost = R.host === myId;
  const myTurn = R.state === 'play' && R.turn === myId;
  const sameTurn = prev && prev.state === R.state && prev.turnNo === R.turnNo && prev.code === R.code;

  if (R.state === 'play' && SCORED.includes(R.mode)) return updateScored(prev, body, meP);
  if (R.state === 'play' && BOARD_MODES.includes(R.mode) && R.game) return updateBoard(prev, body);
  if (R.state === 'play') {
    const turnP = R.players.find(p => p.id === R.turn) || {};
    const queue = `<div class="pqueue">${R.players.filter(p => !p.spectator).map(p => `
      <div class="pq ${p.id === R.turn ? 'turn' : ''} ${p.alive ? '' : 'dead'} ${p.online ? '' : 'off'}" data-uid="${p.id}">
        ${ava(p)}<b>${esc(p.name)}${p.id === myId ? ' ' + t('you') : ''}</b><small class="noico">${p.alive ? hearts(p) : '💀'}</small></div>`).join('')}</div>`;
    const zone = `<div class="bombzone ${myTurn ? 'mine' : ''}">
        <div class="bombwrap"><div class="bomb" id="rbomb" aria-hidden="true">💣</div>
          <div class="fuse" id="rfuse" role="timer" aria-live="off"><b id="rfusen">${Math.ceil(R.left || 0)}</b><small>${t('time_left')}</small></div></div>
        <div class="fusebar"><i id="rfusebar"></i></div>
        <div class="prompt"><span class="ptile tile-${esc(pcos(turnP).tile || 'base')}"><b>${promptText(R)}</b></span></div>
        <div class="typing" id="rtyping">${esc(R.typing || '')}</div>
        <div class="turnlabel">${myTurn ? t('your_turn') : t('thinks', { n: esc(turnP.name || '') })}</div>
      </div>`;
    ensurePlayForm(body);
    document.getElementById('rq').innerHTML = queue;
    document.getElementById('rz').innerHTML = zone;
    const inp = document.getElementById('winput'), form = document.getElementById('wform');
    const canPlay = meP && meP.alive && !meP.spectator;
    form.hidden = !canPlay;
    // поле не блокируем: на iPhone блокировка прячет клавиатуру, и потом её не открыть. Сервер всё равно примет слово только в твой ход
    inp.readOnly = false;
    inp.placeholder = myTurn ? t(R.mode === 'chain' ? 'ph_start' : 'ph_syl', { p: R.prompt.toUpperCase() }) : t('wait_turn');
    form.classList.toggle('wait', !myTurn);
    document.getElementById('rnote').innerHTML = meP && meP.spectator ? `<p class="small center">${t('spectating')}</p>`
      : meP && !meP.alive ? `<p class="small center">${t('out')}</p>` : '';
    if (!sameTurn) {
      if (myTurn) {
        haptic('warning');
        if (document.activeElement !== inp && !IOS) inp.focus(); // на iPhone программный фокус не открывает клавиатуру — ждём нажатия
        if (inp.value) send({ t: 'type', text: inp.value });
      }
    }
    return;
  }

  if (R.state === 'over') {
    // «Реванш»: ведущий запускает сразу; остальные голосуют «хочу ещё» — ведущий видит, кто готов
    var againBlock = (isHost, pn) => {
      const votes = (R.againVotes || []).map(Number), people = Object.keys(R.pnames || {}).length, duel = people === 2;
      const label = duel ? L2('⚔️ Реванш', '⚔️ Rematch') : L2('🔁 Ещё партия', '🔁 Play again');
      if (isHost) return `${votes.length ? `<p class="again-votes">🔥 ${votes.map(id => esc(pn(id) || '?')).join(', ')} ${L2(votes.length > 1 ? 'хотят ещё!' : 'хочет ещё!', votes.length > 1 ? 'want more!' : 'wants more!')}</p>` : ''}
        <button class="primary big" id="again">${label}</button>`;
      return votes.includes(myId) ? `<p class="small again-wait">✓ ${L2('Ты готов. Ждём ведущего…', "You're ready. Waiting for the host…")}</p>`
        : `<button class="primary big" id="again">${duel ? L2('⚔️ Хочу реванш', '⚔️ I want a rematch') : L2('🔁 Хочу ещё', '🔁 Play again')}</button>`;
    };
    // итог не меняется, даже если кто-то уже вышел: имена берём из списка участников партии
    const pn = id => { const p = R.players.find(x => x.id === id); return p ? p.name : (R.pnames || {})[id]; };
    const w = R.winner != null && pn(R.winner) ? { name: pn(R.winner) } : null;
    const iWon = R.winner === myId;
    if (prev && prev.state === 'play') { iWon ? (haptic('success'), confetti()) : haptic('error'); if (!R.trainer && Object.keys(R.pnames || {}).some(id => +id === myId)) { markPlayed(); askWriteAfterGame(); } } // тренировка с Бризиком — не в зачёт серии
    body.innerHTML = `<div class="result">
      <div class="result-emoji">${iWon ? '🏆' : '💥'}</div>
      <h2>${iWon ? t('win') : w ? t('winner', { n: esc(w.name) }) : t('draw')}</h2>
      <div class="rank">${BOARD_MODES.includes(R.mode) && R.game ? t('why_' + R.game.reason) : SCORED.includes(R.mode)
        ? Object.keys(R.scores || {}).filter(id => pn(+id)).sort((a, b) => R.scores[b] - R.scores[a]).map(id => `${esc(pn(+id))}: ${R.scores[id]}`).join(' · ')
        : t('words_used', { n: R.used })}</div>
      ${R.trainer ? `<p class="small trainer-note">🤖 ${L2('Тренировка с Бризиком — Briz и очки недели за неё не начисляются. Позови друга — с ним в зачёт!', 'Practice with Brizik — no Briz or weekly points. Invite a friend to play for real!')}</p>` : ''}
      ${R.ranked ? rankDeltaHtml() + `<button class="primary" id="rkagain">${t('rk_again')}</button>`
        : `${againBlock(isHost, pn)}
      ${R.players.length < roomCap() ? `<button class="secondary" id="invite">${t('invite_more')}</button>` : ''}`}
      <button class="secondary" data-go="home">${t('exit')}</button>
      ${!R.bot && !R.trainer && Object.keys(R.pnames || {}).some(id => +id !== myId) ? `<button class="linkbtn" id="rreport">🚩 ${t('rep_btn')}</button>` : ''}</div>`;
    const rr = document.getElementById('rreport');
    if (rr) rr.onclick = () => { tap(); openReport(); };
    const ag = document.getElementById('again');
    if (ag) ag.onclick = () => { tap(); send({ t: 'again' }); };
    const inv = document.getElementById('invite');
    if (inv) inv.onclick = () => { tap(); inviteFriends(); };
    const rk = document.getElementById('rkagain');
    if (rk) rk.onclick = () => { tap(); const g = R.mode; go('home'); rankedSearch(g); };
    if (R.ranked && R.ratingDelta && R.ratingDelta[myId]) myRatings[R.mode] = R.ratingDelta[myId].new;
    return;
  }

  // лобби
  if (R.ranked) { // рейтинговая: без настроек, отсчёт до старта
    body.innerHTML = `<section class="lobby rklobby">
      <div class="mp-head"><span class="mp-icon">${R.mode === 'bomb' || R.mode === 'chess' ? giBig('ranked-' + R.mode) : '🏆'}</span><div><b>${t('ranked')} · ${MODES[R.mode].title}</b></div></div>
      <div class="plist vs">${R.players.map(p => `<div class="pl" data-uid="${p.id}">${ava(p, 'big')}<b>${esc(p.name)}</b></div>`).join('<div class="vsx">VS</div>')}</div>
      <p class="center">${t('autostart')} <b id="rauto">${R.autostartIn != null ? R.autostartIn : 0}</b> ${t('sec')}</p></section>`;
    return;
  }
  const online = R.players.filter(p => p.online).length, canInvite = R.players.length < roomCap();
  const need = Math.max(0, 2 - online);
  const status = R.trainer && isHost ? `<p class="lstat">${L2('Бризик сыграет с тобой, пока друг не пришёл. Придёт друг — Бризик уступит ему место.', "Brizik will play with you until your friend arrives — then he'll step aside.")}</p>`
    : R.public && R.auto ? (R.autostartIn != null ? `<p class="lstat">${t('autostart')} <b id="rauto">${R.autostartIn}</b> ${t('sec')}</p>` : `<p class="lstat">${t('searching')}</p>`)
    : need ? `<p class="lstat">${R.public ? L2('Комната видна всем в «Открытых комнатах» — ждём игроков', 'Listed under “Open rooms” — waiting for players') : L2('Для старта нужен ещё один игрок', 'One more player needed to start')}</p>`
    : !isHost ? `<p class="lstat">${t('wait_host')}</p>` : '';
  const priv = R.auto ? '' : isHost && canInvite
    ? `<button class="lpriv" id="lpub">${LI(LIC[R.public ? 'globe' : 'lock'])}${R.public ? L2('Открытая', 'Open') : L2('Закрытая', 'Private')}</button>`
    : `<span class="lpriv">${LI(LIC[R.public ? 'globe' : 'lock'])}${R.public ? L2('Открытая', 'Open') : L2('Закрытая', 'Private')}</span>`;
  body.innerHTML = `<section class="lobby lb2">
      <div class="lgame">
        <span class="lg-ic" aria-hidden="true">${GI[R.mode] ? giBig(GI[R.mode]) : MODES[R.mode].icon}</span>
        <h2>${MODES[R.mode].title}</h2>
        <p class="lg-sub">${lobbyTags().map(esc).join('<i>·</i>')}</p>
        <div class="lg-btns">
          ${isHost ? `<button class="lpill" id="rsetbtn">${LI(LIC.gear)}${t('r_settings')}</button>` : ''}
          <button class="lpill" id="lhow">${LI(LIC.help)}${L2('Как играть?', 'How to play?')}</button>
        </div>
      </div>
      <div class="lplayers">
        <div class="lp-head"><b>${L2('Игроки', 'Players')} · ${R.players.length}</b>${priv}</div>
        <div class="plist">${R.players.map(p => `<div class="pl ${p.online ? '' : 'off'} ${p.bot ? 'isbot' : ''}" data-uid="${p.id}"><span class="lava">${ava(p, 'big')}${p.id === R.host ? '<i class="lhost" aria-label="host">👑</i>' : ''}${p.bot ? '<i class="lbot">BOT</i>' : ''}${p.bot && isHost ? `<button class="lbot-x" id="botx" aria-label="${L2('Убрать Бризика', 'Remove Brizik')}">✕</button>` : ''}</span>
          <b>${esc(p.name)}</b><small>${p.bot ? L2('бот · пока нет друга', 'bot · until a friend joins') : p.id === myId ? L2('Это ты', "It's you") : p.online ? t('in_room') : t('reconnecting')}</small></div>`).join('')}
          ${pendingInv().slice(0, Math.max(0, roomCap() - R.players.length)).map(f => `<div class="pl wait" title="${L2('Ждём', 'Waiting')}"><span class="lava">${ava(f, 'big')}<i class="lclock">${LI(LIC.clock)}</i></span><b>${esc(f.name)}</b><small>${L2('приглашён', 'invited')}</small></div>`).join('')}
          ${canInvite ? `<button class="pl add" id="invite2"><span class="mava big"><span>＋</span></span><b>${L2('Позвать', 'Invite')}</b></button>` : ''}
          ${R.botIn != null && isHost && !R.trainer ? `<div class="pl botask" id="botask" ${(Date.now() - roomAt) / 1000 >= R.botIn ? '' : 'hidden'}><span class="lava"><span class="mava big botghost"><span><img class="avimg botimg" src="img/brizik_face.png" alt="" draggable="false"></span></span></span>
            <b>${L2('Сыграть с Бризиком?', 'Play with Brizik?')}</b><span class="ba-btns"><button class="ba-yes" id="bayes">${L2('Да', 'Yes')}</button><button class="ba-no" id="bano">${L2('Нет', 'No')}</button></span></div>` : ''}</div>
      </div>
      ${status}
      <div class="lbar">
        ${isHost && online >= 2 ? `<button class="primary big startbtn" id="start">${t('start')}</button>` : ''}
        ${canInvite ? `<button class="${isHost && online >= 2 ? 'secondary' : 'primary big'} linv" id="invite">${LI(LIC.mail)}${noEmo(t('invite'))}</button>` : ''}
      </div>
    </section>`;
  const rs = document.getElementById('rsetbtn');
  if (rs) rs.onclick = () => { tap(); openRoomSettings(); };
  drawRoomSettings();
  document.getElementById('lhow').onclick = () => { tap(); openSheet(`<span>${L2('Как играть', 'How to play')} · ${MODES[R.mode].title}</span>`, `<p class="lrule">${MODES[R.mode].rule}</p><button class="primary" id="lhowok">${L2('Понятно', 'Got it')}</button>`,
    d => { d.querySelector('#lhowok').onclick = () => { tap(); closeSheet(); }; }); document.getElementById('sheet').classList.add('rsheet'); };
  const lp = document.getElementById('lpub');
  if (lp && lp.tagName === 'BUTTON') lp.onclick = () => { tap(); send({ t: 'public', on: !R.public }); toast(R.public ? L2('🔒 Комната закрыта — только по приглашению', '🔒 Room is private — invite only') : L2('🌍 Комната открыта — её видят все в «Открытых комнатах»', '🌍 Room is open — listed under “Open rooms”')); };
  const invb = document.getElementById('invite');
  if (invb) invb.onclick = () => { tap(); inviteFriends(); };
  const inv2 = document.getElementById('invite2');
  if (inv2) inv2.onclick = () => { tap(); inviteFriends(); };
  const st = document.getElementById('start');
  if (st) st.onclick = () => { tap(); send({ t: 'start' }); };
  document.querySelectorAll('.pl.isbot').forEach(el => el.onclick = () => { tap(); brizikSheet(isHost); });
  const bx = document.getElementById('botx');
  if (bx) bx.onclick = e => { e.stopPropagation(); tap(); send({ t: 'trainer_off' }); };
  const by = document.getElementById('bayes'), bn = document.getElementById('bano');
  if (by) by.onclick = () => { tap(); by.disabled = bn.disabled = true; track('prompt', 'trainer', { a: 'yes', mode: R.mode }); send({ t: 'trainer' }); };
  if (bn) bn.onclick = () => { tap(); track('prompt', 'trainer', { a: 'no', mode: R.mode }); send({ t: 'trainer_no' }); const el = document.getElementById('botask'); if (el) el.remove(); };
  if (prev && prev.players.length < R.players.length) haptic('success'); // кто-то зашёл
}

// Бризик — тренировочный бот: кто он и как его убрать
function brizikSheet(isHost) {
  openSheet(L2('Бризик', 'Brizik'), `<div class="gask"><img class="brizik-big" src="img/brizik.png" alt="" draggable="false"><p>${L2('Бризик — тренировочный бот Briz. Он заходит, когда в комнате долго никого нет, и играет, пока не придёт друг. За игры с ним Briz и очки недели не начисляются.', "Brizik is Briz's practice bot. He joins when nobody else is around and plays until a friend arrives. No Briz or weekly points for games with him.")}</p>
    ${isHost && R && R.state !== 'play' ? `<button class="secondary" id="bzoff">${L2('Убрать Бризика', 'Remove Brizik')}</button>` : ''}<button class="primary" id="bzok">${L2('Понятно', 'Got it')}</button></div>`, el => {
    el.querySelector('#bzok').onclick = () => { tap(); closeSheet(); };
    const off = el.querySelector('#bzoff'); if (off) off.onclick = () => { tap(); send({ t: 'trainer_off' }); closeSheet(); };
  });
}
// Таймер бомбы: сервер присылает, сколько осталось, дальше считаем сами
function drawFuse() {
  if (!R || R.state !== 'play' || R.left == null) return;
  const left = Math.max(0, R.left - (Date.now() - roomAt) / 1000);
  const n = document.getElementById('rfusen'), bar = document.getElementById('rfusebar'), z = document.querySelector('.bombzone');
  if (!n) return;
  n.textContent = Math.ceil(left);
  if (bar) bar.style.transform = `scaleX(${Math.min(1, left / (R.total || ROUND_SEC[R.mode] || 25))})`;
  if (z) { z.classList.toggle('hot', left <= 5); z.classList.toggle('crit', left <= 2.5); }
}

// поле ввода для партии (одно на всю игру — чтобы на телефоне не пряталась клавиатура)
    // поле ввода создаём один раз на всю партию: так на телефоне не пропадает клавиатура
function ensurePlayForm(body) {
    if (!document.getElementById('winput')) {
      body.innerHTML = `<div id="rq"></div><div id="rz"></div><div id="rnote"></div>
        <form class="wform" id="wform">
          <input id="winput" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" enterkeyhint="send"
            maxlength="30" aria-label="${t('word_aria')}">
          <button class="primary" aria-label="${t('send')}">➤</button></form>`;
      const inp = document.getElementById('winput');
      let last = 0;
      inp.oninput = () => {
        if (!R || R.turn !== myId || SCORED.includes(R.mode)) return;
        const t = Date.now();
        if (t - last > 120) { last = t; send({ t: 'type', text: inp.value }); }
      };
      document.getElementById('wform').onsubmit = e => {
        e.preventDefault();
        const w = inp.value.trim();
        if (!w || !R) return;
        if (!SCORED.includes(R.mode) && R.turn !== myId) { // печатать заранее можно, отправлять — только в свой ход
          toast(t('e_notyours')); haptic('warning'); return;
        }
        const msg = { t: 'word', word: w, turn: R.turnNo };
        if (!wsOpen || !ws || ws.readyState !== 1) { // связь пропала (или как раз рвётся) — отправим сразу после переподключения
          pendingWord = { msg, at: Date.now() };
          toast(t('send_offline')); net(); return;
        }
        send(msg);
        if (R.mode === 'type') inp.value = ''; // в «Гонке» сразу печатаем следующее слово
        if (document.activeElement !== inp) inp.focus({ preventScroll: true }); // клавиатура не закрывается после отправки
      };
      // кнопка ➤ не забирает фокус у поля: иначе на iPhone клавиатура закрывается и экран прыгает после каждой отправки
      const sendBtn = document.querySelector('#wform button');
      sendBtn.addEventListener('mousedown', e => e.preventDefault());
      sendBtn.addEventListener('touchstart', e => {
        if (document.activeElement !== inp) return; // клавиатура и так закрыта — обычное нажатие
        e.preventDefault(); tap();
        const f = document.getElementById('wform');
        if (f.requestSubmit) f.requestSubmit(); else f.dispatchEvent(new Event('submit', { cancelable: true }));
      }, { passive: false });
    }
}

// ---------- Настольные игры: шахматы, шашки, 4 в ряд, точки и квадраты ----------
// Правила знает сервер: он присылает список разрешённых ходов, приложение только подсвечивает их.
const BOARD_MODES = ['chess'];
// \uFE0E — «показывать как текст»: иначе iPhone рисует пешку эмодзи и всегда чёрной
const GLYPH = { K: '♚\uFE0E', Q: '♛\uFE0E', R: '♜\uFE0E', B: '♝\uFE0E', N: '♞\uFE0E', P: '♟\uFE0E' };
const DOT_COLORS = ['#3aa0ff', '#ff7a59', '#42d392', '#c3a6ff'];
let bsel = null; // выбранное поле (шахматы, шашки)
const sqName = i => 'abcdefgh'[i % 8] + (Math.floor(i / 8) + 1);
const gPlayers = g => g.players || [g.white, g.black];
const fmtClock = sec => `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, '0')}`;

const roomCap = () => (R && BOARD_MODES.includes(R.mode) ? 2 : 8); // в шахматах — двое
function rankDeltaHtml() {
  const d = R.ratingDelta && R.ratingDelta[myId];
  if (!d) return '';
  const diff = d.new - d.old;
  return `<div class="rkdelta ${diff >= 0 ? 'up' : 'down'}">🏆 ${d.old} → <b>${d.new}</b> <span>${diff >= 0 ? '+' : ''}${diff}</span></div>`;
}
function drawBoardClock() {
  if (!R || R.state !== 'play' || !R.game) return;
  const g = R.game, el = (Date.now() - roomAt) / 1000;
  document.querySelectorAll('[data-clock]').forEach(x => {
    const id = x.dataset.clock;
    let txt = '', low = false;
    if (g.clocks) {
      const sec = Math.max(0, g.clocks[id] - (String(g.turn) === id ? el : 0));
      txt = fmtClock(sec); low = String(g.turn) === id && sec < 30;
    } else if (String(g.turn) === id) {
      const sec = Math.max(0, g.left - el);
      txt = Math.ceil(sec) + ' ' + t('b_sec'); low = sec < 10;
    }
    if (!x.firstChild) x.innerHTML = `<span class="inl">${ICO_MAP['⏱'] ? ICO_MAP['⏱']() : '⏱️'}</span><b></b>`; // иконка — один раз
    const b = x.querySelector('b');
    if (b.textContent !== txt) b.textContent = txt; // обновляем только цифры и только когда меняются
    x.classList.toggle('low', low); x.classList.toggle('empty', !txt);
  });
}

function updateBoard(prev, body) {
  const g = R.game;
  const players = gPlayers(g);
  const amPlayer = players.includes(myId);
  const myTurn = g.turn === myId && !g.over;
  if (!prev || !prev.game || prev.game.turn !== g.turn) bsel = null;
  const nameOf = id => (R.players.find(p => p.id === id) || { name: '?' }).name;
  const chipOf = (id, extra) => {
    const p = R.players.find(x => x.id === id) || { id, name: '?' };
    return `<div class="pq ${g.turn === id ? 'turn' : ''}" data-uid="${id}">${ava(p)}<b>${esc(p.name)}${id === myId ? ' ' + t('you') : ''}</b>
      <small>${extra || ''}</small><small class="bclock" data-clock="${id}"></small></div>`;
  };
  let chips, boardHtml;
  if (g.kind === 'chess' || g.kind === 'checkers') {
    const flip = myId === g.black;
    const pieceOf = x => g.kind === 'chess'
      ? (x ? chessPiece(x) : '')
      : (x ? `<span class="ck ${x.toLowerCase() === 'w' ? 'cw' : 'cb'}">${x === x.toUpperCase() ? '👑' : ''}</span>` : '');
    const legal = g.legal || [];
    const fromOf = m => g.kind === 'chess' ? m.slice(0, 2) : m.split('-')[0];
    const toOf = m => g.kind === 'chess' ? m.slice(2, 4) : m.split('-').slice(-1)[0];
    const targets = bsel ? legal.filter(m => fromOf(m) === bsel).map(toOf) : [];
    const movable = myTurn ? new Set(legal.map(fromOf)) : new Set();
    const lastSq = g.last ? (g.kind === 'chess' ? [g.last.slice(0, 2), g.last.slice(2, 4)] : g.last.split('-')) : [];
    const kingSq = g.kind === 'chess' && g.check ? sqName(g.board.indexOf((g.turn === g.white ? 'w' : 'b') + 'K')) : null;
    let cells = '';
    for (let vr = 0; vr < 8; vr++) for (let vc = 0; vc < 8; vc++) {
      const r = flip ? vr : 7 - vr, c = flip ? 7 - vc : vc, i = r * 8 + c, name = sqName(i);
      const dark = (r + c) % 2 === 0;
      cells += `<button class="sq ${dark ? 'dk' : 'lt'} ${lastSq.includes(name) ? 'last' : ''} ${bsel === name ? 'sel' : ''} ${targets.includes(name) ? 'tg' : ''}
        ${kingSq === name ? 'chk' : ''} ${movable.has(name) ? 'mv' : ''}" data-sq="${name}">${pieceOf(g.board[i])}</button>`;
    }
    boardHtml = `<div class="board8 ${g.kind} ${g.kind === 'chess' ? 'skin-' + skinId() : ''}" ${g.kind === 'chess' ? `style="${skinVars(chessSkin())}"` : ''}>${cells}</div>`;
    const top = flip ? g.white : g.black, bottom = flip ? g.black : g.white;
    chips = chipOf(top, top === g.white ? '⚪' : '⚫') + chipOf(bottom, bottom === g.white ? '⚪' : '⚫');
    if (g.kind === 'chess') { // экран шахмат: плашки игроков сверху и снизу, доска в светящейся рамке, кнопки внизу
      const opp = amPlayer ? (myId === g.white ? g.black : g.white) : null;
      if (opp > 0 && (!prev || prev.state !== 'play' || prev.code !== R.code)) h2hAsked.delete(opp); // новая партия — свежий счёт
      if (opp > 0 && !h2hAsked.has(opp)) { h2hAsked.add(opp); send({ t: 'profile', id: opp }); }
      const bar = (id, side) => {
        const p = R.players.find(x => x.id === id) || { id, name: '?' };
        const h = id === opp && H2H[opp] && H2H[opp].all.some(Boolean) ? H2H[opp].all : null;
        return `<div class="cbar ${side} ${g.turn === id && !g.over ? 'turn' : ''} ${id === g.white ? 'cw' : 'cb'}" data-uid="${id}">${ava(p)}
          <div class="cname"><b>${esc(p.name)}${id === myId ? ' ' + t('you') : ''}</b>
          <small>${id === g.white ? t('c_white') : t('c_black')}${h ? ` · <span class="h2h" title="${t('h2h')}">⚔️ ${h[1]}:${h[0]}</span>` : ''}${R.drawOffer === id ? ` · 🤝 ${t('draw_offered')}` : ''}</small></div>
          <span class="cclock bclock" data-clock="${id}"></span></div>`;
      };
      const offeredByOpp = R.drawOffer && R.drawOffer !== myId, offeredByMe = R.drawOffer === myId;
      const status = !amPlayer ? t('b_watch') : myTurn ? t('b_your') + (g.check ? ' · ' + t('b_check') : '') : t('b_wait', { n: esc(nameOf(g.turn)) });
      body.innerHTML = `<div class="chessview">${bar(top, 'top')}
        <div class="bwrap cglow">${boardHtml}</div>${bar(bottom, 'bottom')}
        <div class="bstatus ${myTurn ? 'mine' : ''}">${status}</div>
        ${amPlayer ? `<div class="cactions">
          <button class="cact" id="bresign"><span>🏳️</span>${t('a_resign')}</button>
          <button class="cact ${offeredByOpp ? 'hot' : ''}" id="bdraw" ${offeredByMe ? 'disabled' : ''}><span>🤝</span>${offeredByOpp ? t('draw_accept') : offeredByMe ? t('draw_sent') : t('draw_offer')}</button>
          <button class="cact" data-go="home"><span>↩️</span>${t('a_exit')}</button></div>` : ''}</div>`;
      chips = null;
    }
  } else if (g.kind === 'c4') {
    let cols = '';
    for (let c = 0; c < 7; c++) {
      let col = '';
      for (let r = 5; r >= 0; r--) {
        const v = g.grid[r][c];
        const win = (g.line || []).some(([lr, lc]) => lr === r && lc === c);
        const last = g.last && g.last[0] === r && g.last[1] === c;
        col += `<span class="c4c">${v === null ? '' : `<i class="disc d${v} ${win ? 'win' : ''} ${last ? 'drop' : ''}"></i>`}</span>`;
      }
      cols += `<button class="c4col" data-col="${c}" ${myTurn && g.grid[5][c] === null ? '' : 'disabled'}>${col}</button>`;
    }
    boardHtml = `<div class="c4">${cols}</div>`;
    chips = players.map((id, k) => chipOf(id, `<i class="disc d${k} mini"></i>`)).join('');
  } else {
    const n = g.n, me = players.indexOf(myId);
    let cells = '';
    for (let r = 0; r <= 2 * n; r++) for (let c = 0; c <= 2 * n; c++) {
      if (r % 2 === 0 && c % 2 === 0) cells += '<span class="dd"></span>';
      else if (r % 2 === 0) {
        const v = g.h[r / 2][(c - 1) / 2], id = `h${r / 2}${(c - 1) / 2}`;
        cells += `<button class="de dh ${g.last === id ? 'last' : ''}" data-edge="${id}" ${v === null && myTurn ? '' : 'disabled'} style="${v !== null ? `--ec:${v < 0 ? '#888' : DOT_COLORS[v]}` : ''}"><i class="${v !== null ? 'on' : ''}"></i></button>`;
      } else if (c % 2 === 0) {
        const v = g.v[(r - 1) / 2][c / 2], id = `v${(r - 1) / 2}${c / 2}`;
        cells += `<button class="de dv ${g.last === id ? 'last' : ''}" data-edge="${id}" ${v === null && myTurn ? '' : 'disabled'} style="${v !== null ? `--ec:${v < 0 ? '#888' : DOT_COLORS[v]}` : ''}"><i class="${v !== null ? 'on' : ''}"></i></button>`;
      } else {
        const b = g.boxes[(r - 1) / 2][(c - 1) / 2];
        cells += `<span class="db" style="${b !== null ? `--bc:${b < 0 ? '#888' : DOT_COLORS[b]}` : ''}">${b !== null && b >= 0 ? esc((nameOf(players[b]) || '?')[0].toUpperCase()) : ''}</span>`;
      }
    }
    boardHtml = `<div class="dots" style="--n:${n}">${cells}</div>`;
    chips = players.map((id, k) => chipOf(id, `<span style="color:${DOT_COLORS[k]}">■</span> ${(g.score && g.score[id]) || 0} ${t('b_cells')}`)).join('');
    void me;
  }
  const status = !amPlayer ? t('b_watch') : myTurn ? t('b_your') + (g.check ? ' · ' + t('b_check') : '') : t('b_wait', { n: esc(nameOf(g.turn)) });
  if (chips !== null) body.innerHTML = `<div class="pqueue bchips">${chips}</div>
    <div class="bstatus ${myTurn ? 'mine' : ''}">${status}</div>
    <div class="bwrap">${boardHtml}</div>
    ${amPlayer ? `<button class="secondary bresign" id="bresign">${t('b_resign')}</button>` : ''}`;
  drawBoardClock();
  if (myTurn && (!prev || !prev.game || prev.game.turn !== myId)) haptic('warning');
  // ходы
  body.querySelectorAll('[data-sq]').forEach(b => b.onclick = () => {
    if (!myTurn) return;
    const name = b.dataset.sq, legal = g.legal || [];
    const fromOf = m => g.kind === 'chess' ? m.slice(0, 2) : m.split('-')[0];
    const toOf = m => g.kind === 'chess' ? m.slice(2, 4) : m.split('-').slice(-1)[0];
    if (bsel) {
      const moves = legal.filter(m => fromOf(m) === bsel && toOf(m) === name);
      if (moves.length > 1 && g.kind === 'chess') { // превращение пешки — выбор фигуры
        const col = g.turn === g.white ? 'pw' : 'pb';
        openSheet(t('b_promo'), `<div class="promo">${['q', 'r', 'b', 'n'].map(p => `<button class="sheet-opt" data-p="${p}">${chessPiece((col === 'pw' ? 'w' : 'b') + p.toUpperCase())}</button>`).join('')}</div>`,
          el => el.querySelectorAll('[data-p]').forEach(o => o.onclick = () => { closeSheet(); send({ t: 'move', m: bsel + name + o.dataset.p }); bsel = null; }));
        return;
      }
      if (moves.length) { send({ t: 'move', m: moves[0] }); tap(); bsel = null; return; }
    }
    if (legal.some(m => fromOf(m) === name)) { bsel = bsel === name ? null : name; tap(); updateBoard(R, body); }
    else if (bsel) { bsel = null; updateBoard(R, body); }
  });
  body.querySelectorAll('[data-col]').forEach(b => b.onclick = () => { if (myTurn) { send({ t: 'move', m: +b.dataset.col }); tap(); } });
  body.querySelectorAll('[data-edge]').forEach(b => b.onclick = () => { if (myTurn) { send({ t: 'move', m: b.dataset.edge }); tap(); } });
  const bd = document.getElementById('bdraw');
  if (bd) bd.onclick = () => { tap(); const acc = !!R.drawOffer && R.drawOffer !== myId; send({ t: 'draw', accept: acc }); if (!acc) toast(t('draw_sent')); };
  const rs = document.getElementById('bresign');
  if (rs) rs.onclick = () => openSheet(t('b_resign') + '?', `<button class="primary" id="rsy">${t('b_resign')}</button><button class="secondary" id="rsn">${t('close')}</button>`,
    el => { el.querySelector('#rsy').onclick = () => { closeSheet(); send({ t: 'resign' }); }; el.querySelector('#rsn').onclick = closeSheet; });
}

// ---------- «Гонка» и «Анаграммы»: раунды и очки ----------
const SCORED = ['type', 'anagram', 'quiz', 'math', 'draw'];
const ROUND_SEC = { type: 45, anagram: 30, quiz: 15 };
let quizPick = null; // мой ответ в текущем вопросе викторины-битвы: { n: номер хода, k: вариант }
function updateScored(prev, body, meP) {
  const sameRound = prev && prev.state === 'play' && prev.round === R.round && prev.between === R.between && prev.code === R.code;
  const players = R.players.filter(p => !p.spectator);
  const words = R.mode === 'type' ? R.prompt.split(' ') : [];
  const mine = (R.progress && R.progress[myId]) || 0;
  const board = `<div class="pqueue">${players.map(p => `
    <div class="pq ${R.between && R.roundWinner === p.id ? 'turn' : ''} ${p.online ? '' : 'off'}" data-uid="${p.id}">
      ${ava(p)}<b>${esc(p.name)}${p.id === myId ? ' ' + t('you') : ''}</b>
      <small>${(R.scores && R.scores[p.id]) || 0} ${t('pts')}${R.mode === 'type' ? ' · ' + ((R.progress && R.progress[p.id]) || 0) + '/5' : ''}${R.between && R.gains && R.gains[p.id] ? ` <em class="gain">+${R.gains[p.id]}</em>` : ''}${!R.between && R.mode === 'quiz' && (R.answered || []).includes(String(p.id)) ? ' ✓' : ''}</small></div>`).join('')}</div>`;
  const head = `<div class="rround">${MODES[R.mode].icon} ${t('round', { n: R.round, m: R.rounds })}</div>`;
  let center;
  if (R.mode === 'draw') return updateDraw(prev, body, meP, board, head);
  if (R.mode === 'quiz') {
    const fuse = `<div class="fusebar"><i id="rfusebar"></i></div><div class="sfuse"><b id="rfusen">${Math.ceil(R.left || 0)}</b> ${t('time_left')}</div>`;
    const mine = quizPick && quizPick.n === R.turnNo && quizPick.c === R.code ? quizPick.k : (R.picks && R.picks[myId] !== undefined ? R.picks[myId] : null);
    const confirmed = (R.answered || []).includes(String(myId));
    const answered = confirmed || mine !== null || !(meP && meP.alive && !meP.spectator);
    const who = k => R.between ? players.filter(p => R.picks && R.picks[p.id] === k).map(p => ava(p)).join('') : '';
    center = `${head}${R.between ? '' : fuse}<div class="qq">${esc(R.prompt)}</div>
      <div class="qopts">${R.options.map((o, k) => `<button class="opt qopt ${R.between && k === R.correct ? 'right' : ''} ${R.between && mine === k && k !== R.correct ? 'wrong' : ''} ${!R.between && mine === k ? 'mine' : ''}"
        data-qk="${k}" ${answered || R.between ? 'disabled' : ''}>${esc(o)}<span class="qwho">${who(k)}</span></button>`).join('')}</div>
      ${!R.between && confirmed ? `<p class="small center">${t('wait_others')}</p>` : ''}`;
  } else if (R.between) {
    const w = R.players.find(p => p.id === R.roundWinner);
    center = `${head}<div class="rbetween">${w ? (w.id === myId ? '🎉 ' : '') + t('round_win', { n: esc(w.name) }) : '⏰ ' + t('nobody')}</div>
      <div class="ranswer">${t('answer', { w: '<b>' + esc(R.answer.toUpperCase()) + '</b>' })}</div>`;
  } else {
    const fuse = `<div class="fusebar"><i id="rfusebar"></i></div><div class="sfuse"><b id="rfusen">${Math.ceil(R.left || 0)}</b> ${t('time_left')}</div>`;
    const tile = esc(pcos(meP).tile || 'base');
    center = R.mode === 'math'
      ? `${head}${fuse}${mathPrompt(R.prompt)}`
      : R.mode === 'anagram'
      ? `${head}${fuse}<div class="letters">${[...R.prompt].map(ch => `<span class="ptile tile-${tile}"><b>${esc(ch.toUpperCase())}</b></span>`).join('')}</div>`
      : `${head}${fuse}<div class="twords">${words.map((w, k) => `<span class="tw ${k < mine ? 'done' : k === mine ? 'cur' : ''}">${esc(w)}</span>`).join('')}</div>`;
  }
  ensurePlayForm(body);
  document.getElementById('rq').innerHTML = board;
  document.getElementById('rz').innerHTML = `<div class="scored">${center}</div>`;
  document.getElementById('rnote').innerHTML = meP && meP.spectator ? `<p class="small center">${t('spectating')}</p>` : '';
  const inp = document.getElementById('winput'), form = document.getElementById('wform');
  form.hidden = !(meP && meP.alive && !meP.spectator) || R.mode === 'quiz';
  inp.readOnly = false;
  if (R.mode === 'quiz') {
    document.querySelectorAll('[data-qk]').forEach(b => b.onclick = () => {
      const k = +b.dataset.qk;
      if (!wsOpen) return toast(t('connecting'));
      quizPick = { n: R.turnNo, k, c: R.code };
      send({ t: 'answer', k, turn: R.turnNo }); tap();
      document.querySelectorAll('[data-qk]').forEach(x => { x.disabled = true; x.classList.toggle('mine', x === b); });
    });
    if (!sameRound && R.between) haptic(R.picks && R.picks[myId] === R.correct ? 'success' : 'warning');
    return;
  }
  inp.inputMode = R.mode === 'math' ? 'numeric' : 'text'; // в «Математике» — сразу цифровая клавиатура
  inp.placeholder = R.between ? '…' : R.mode === 'type' ? t('ph_next', { w: words[mine] || '' }) : R.mode === 'math' ? t('ph_math') : t('ph_any');
  form.classList.toggle('wait', !!R.between);
  if (!sameRound) {
    inp.value = '';
    if (!R.between && !form.hidden && document.activeElement !== inp && !IOS) inp.focus();
    if (R.between) haptic(R.roundWinner === myId ? 'success' : 'warning');
  }
}

// ---------- «Крокодил»: рисует один, остальные угадывают ----------
// Холст один на всю партию (переносим его между перерисовками, чтобы не терять линию под пальцем).
// Линии — отрезки в координатах 0…1000; сервер раздаёт их остальным и хранит рисунок раунда для переподключившихся.
const DCOLORS = ['#1b1f2a', '#e53935', '#fb8c00', '#fdd835', '#43a047', '#1e88e5', '#8e24aa', '#6d4c41', '#ffffff'];
const DWIDTHS = [5, 10, 20, 44];
const DR = { round: 0, code: '', segs: [], word: '', wordRound: 0, c: 0, w: 1, feed: [], cv: null, ctx: null, synced: '' };
function drawSeg(seg) {
  const ctx = DR.ctx, cv = DR.cv; if (!ctx) return;
  const k = cv.width / 1000, p = seg.p;
  ctx.strokeStyle = DCOLORS[seg.c] || DCOLORS[0]; ctx.fillStyle = ctx.strokeStyle;
  ctx.lineWidth = (DWIDTHS[seg.w] || 10) * k; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  if (p.length === 2) { ctx.beginPath(); ctx.arc(p[0] * k, p[1] * k, ctx.lineWidth / 2, 0, 6.283); ctx.fill(); return; }
  ctx.beginPath(); ctx.moveTo(p[0] * k, p[1] * k);
  for (let i = 2; i < p.length; i += 2) ctx.lineTo(p[i] * k, p[i + 1] * k);
  ctx.stroke();
}
function redrawAll() {
  if (!DR.ctx) return;
  DR.ctx.fillStyle = '#fff'; DR.ctx.fillRect(0, 0, DR.cv.width, DR.cv.height);
  for (const s of DR.segs) drawSeg(s);
}
function ensureCanvas() {
  if (DR.cv) return DR.cv;
  const cv = document.createElement('canvas'); cv.id = 'dcanvas'; cv.width = cv.height = 1000;
  DR.cv = cv; DR.ctx = cv.getContext('2d');
  let pts = null, lastSent = null, timer = 0;
  const canDraw = () => R && R.mode === 'draw' && R.state === 'play' && R.turn === myId && !R.between;
  const pos = e => { const r = cv.getBoundingClientRect(); return [Math.max(0, Math.min(1000, Math.round((e.clientX - r.left) / r.width * 1000))), Math.max(0, Math.min(1000, Math.round((e.clientY - r.top) / r.height * 1000)))]; };
  const flush = () => {
    timer = 0;
    if (!pts || !pts.length) return;
    while (pts.length) {
      const chunk = pts.splice(0, 58);
      const seg = { p: (lastSent ? [...lastSent, ...chunk] : chunk), c: DR.c, w: DR.w };
      if (seg.p.length < 2) continue;
      lastSent = seg.p.slice(-2);
      DR.segs.push(seg);
      send({ t: 'stroke', p: seg.p, c: seg.c, w: seg.w });
    }
  };
  cv.addEventListener('pointerdown', e => {
    if (!canDraw()) return;
    e.preventDefault(); cv.setPointerCapture(e.pointerId);
    const q = pos(e); pts = [...q]; lastSent = null;
    drawSeg({ p: q, c: DR.c, w: DR.w });
    flush(); lastSent = q;
  });
  cv.addEventListener('pointermove', e => {
    if (!pts || !canDraw()) return;
    const q = pos(e), prev = lastSent && !pts.length ? lastSent : pts.slice(-2);
    if (prev.length && Math.abs(prev[0] - q[0]) + Math.abs(prev[1] - q[1]) < 4) return;
    if (prev.length) drawSeg({ p: [...prev, ...q], c: DR.c, w: DR.w });
    pts.push(...q);
    if (!timer) timer = setTimeout(flush, 90);
  });
  const end = () => { if (!pts) return; clearTimeout(timer); flush(); pts = null; lastSent = null; };
  cv.addEventListener('pointerup', end); cv.addEventListener('pointercancel', end);
  cv.addEventListener('touchmove', e => { if (canDraw()) e.preventDefault(); }, { passive: false }); // не прокручивать страницу, пока рисуешь
  return cv;
}
function onDrawMsg(m) {
  if (m.t === 'draw_word') { DR.word = m.word; DR.wordRound = m.round; if (R && R.mode === 'draw') updateRoom(R); return; }
  if (m.t === 'draw_choices') { DR.choices = m.words; DR.choiceRound = m.round; if (R && R.mode === 'draw') updateRoom(R); return; }
  if (m.t === 'draw_sync') { DR.segs = m.strokes || []; DR.round = m.round; redrawAll(); return; }
  if (m.t === 'dclear') { DR.segs = []; redrawAll(); return; }
  if (m.t === 'stroke') { DR.segs.push(m); drawSeg(m); return; }
  if (m.t === 'guess' && m.limit) { if (m.id === myId) toast(L2('Попытки в этом раунде закончились', 'Out of guesses this round')); return; }
  if (m.t === 'guess') {
    const p = R && R.players.find(x => x.id === m.id), name = p ? p.name : '?';
    DR.feed.push(m.ok ? { ok: true, name } : { name, text: m.text, close: m.close });
    DR.feed = DR.feed.slice(-30);
    if (m.id === myId) { const inp = document.getElementById('winput'); if (inp) inp.value = ''; haptic(m.ok ? 'success' : 'warning'); if (!m.ok && m.close) toast(L2('Почти! 🔥', 'So close! 🔥')); }
    drawFeed();
  }
}
function drawFeed() {
  const el = document.getElementById('dfeed'); if (!el) return;
  el.innerHTML = DR.feed.length ? DR.feed.map(f => f.ok ? `<div class="dg ok">✅ <b>${esc(f.name)}</b> ${L2('угадал(а)!', 'guessed it!')}</div>`
    : `<div class="dg ${f.close ? 'close' : ''}"><b>${esc(f.name)}:</b> ${esc(f.text)}${f.close ? ` <em>🔥 ${L2('близко!', 'close!')}</em>` : ''}</div>`).join('')
    : `<div class="dg empty">${L2('Здесь появятся догадки игроков', 'Guesses will appear here')}</div>`;
  el.scrollTop = el.scrollHeight;
}
function updateDraw(prev, body, meP, board, head) {
  const newGame = prev && prev.state !== 'play' && R.state === 'play'; // новая игра в той же комнате: раунды снова с 1
  if (DR.code !== R.code || DR.round !== R.round || DR.turn !== R.turn || newGame) { // новый раунд / художник / игра — чистый лист
    const fresh = DR.code === R.code && (DR.round + 1 === R.round || newGame) && !R.between;
    DR.code = R.code; DR.round = R.round; DR.turn = R.turn; DR.segs = []; DR.feed = [];
    redrawAll(); // стереть старый рисунок с холста сразу, а не при следующей линии
    if (!fresh) send({ t: 'dsync' }); // зашёл посреди раунда или переподключился — попросим рисунок
  }
  const artist = R.players.find(p => p.id === R.turn);
  const iDraw = R.turn === myId && !R.between;
  const guessedMe = (R.guessed || []).includes(String(myId));
  const fuse = R.between ? '' : `<div class="fusebar"><i id="rfusebar"></i></div><div class="sfuse"><b id="rfusen">${Math.ceil(R.left || 0)}</b> ${t('time_left')}</div>`;
  if (R.choosing && !R.between) { // художник выбирает слово
    const mine = R.turn === myId, ch = DR.choiceRound === R.round ? DR.choices || [] : [];
    ensurePlayForm(body);
    document.getElementById('rq').innerHTML = board;
    document.getElementById('rz').innerHTML = `<div class="scored drawz">${head}<div class="fusebar"><i id="rfusebar"></i></div>
      ${mine ? `<h2 class="dchoose-t">${L2('Выбери, что будешь рисовать', 'Pick what to draw')}</h2>
        <div class="dchoose">${ch.map((w, i) => `<button class="dpick press" data-pick="${i}">${esc(w.toUpperCase())}</button>`).join('') || `<p class="small center">${t('loading')}</p>`}</div>`
      : `<div class="dwait">🎨 <b>${esc(artist ? artist.name : '')}</b> ${L2('выбирает слово…', 'is picking a word…')}</div>`}</div>`;
    document.querySelectorAll('[data-pick]').forEach(b => b.onclick = () => { tap(); send({ t: 'dpick', i: +b.dataset.pick }); document.querySelectorAll('[data-pick]').forEach(x => x.disabled = true); });
    if (mine && !ch.length) send({ t: 'dsync' });
    document.getElementById('wform').hidden = true;
    document.getElementById('rnote').innerHTML = '';
    return;
  }
  const top = R.between
    ? `<div class="rbetween">${t('answer', { w: '<b>' + esc(R.answer.toUpperCase()) + '</b>' })}</div>`
    : iDraw ? `<div class="dword">${L2('Рисуй', 'Draw')}: <b>${esc((DR.wordRound === R.round ? DR.word : '…').toUpperCase())}</b></div>`
    : `<div class="dmask">${esc(R.prompt.toUpperCase())}</div><p class="small center">🎨 ${L2('рисует', 'drawing')}: <b>${esc(artist ? artist.name : '')}</b>${guessedMe ? ' · ✅ ' + L2('ты угадал', 'you got it') : ''}</p>`;
  const tools = iDraw ? `<div class="dtools">${DCOLORS.map((c, i) => `<button class="dcol ${DR.c === i ? 'on' : ''}" data-dc="${i}" style="--c:${c}" aria-label="${i === 8 ? L2('ластик', 'eraser') : 'color'}">${i === 8 ? '🧽' : ''}</button>`).join('')}
      <span class="dsep"></span>${DWIDTHS.map((w, i) => `<button class="dwid ${DR.w === i ? 'on' : ''}" data-dw="${i}"><i style="width:${4 + i * 5}px;height:${4 + i * 5}px"></i></button>`).join('')}
      <button class="dclr" id="dclr">🗑</button></div>` : '';
  ensurePlayForm(body);
  document.getElementById('rq').innerHTML = board;
  document.getElementById('rz').innerHTML = `<div class="scored drawz">${head}${fuse}${top}
    <div class="dmain"><div class="dleft"><div class="dwrap" id="dwrap"></div>${tools}</div>
      <aside class="dside"><div class="dside-h">💬 ${L2('Догадки', 'Guesses')}</div><div class="dfeed" id="dfeed"></div></aside></div></div>`;
  const cv = ensureCanvas();
  document.getElementById('dwrap').appendChild(cv);
  cv.classList.toggle('mine', iDraw);
  if (!prev || prev.round !== R.round || DR.shown !== R.round) { DR.shown = R.round; redrawAll(); } // холст впервые показан в этом раунде — перерисовать
  drawFeed();
  document.querySelectorAll('[data-dc]').forEach(b => b.onclick = () => { DR.c = +b.dataset.dc; tap(); updateRoom(R); });
  document.querySelectorAll('[data-dw]').forEach(b => b.onclick = () => { DR.w = +b.dataset.dw; tap(); updateRoom(R); });
  const clr = document.getElementById('dclr');
  if (clr) clr.onclick = () => { DR.segs = []; redrawAll(); send({ t: 'dclear' }); tap(); };
  document.getElementById('rnote').innerHTML = meP && meP.spectator ? `<p class="small center">${t('spectating')}</p>` : '';
  const inp = document.getElementById('winput'), form = document.getElementById('wform');
  form.hidden = !(meP && meP.alive && !meP.spectator) || iDraw || guessedMe || R.between;
  inp.readOnly = false; inp.inputMode = 'text';
  inp.placeholder = L2('Твоя догадка…', 'Your guess…');
  if (!prev || prev.round !== R.round || prev.between !== R.between) { inp.value = ''; if (R.between) haptic(R.roundWinner === myId ? 'success' : 'warning'); }
}

function onWord(m) {
  if (m.id === myId) {
    const inp = document.getElementById('winput');
    if (m.ok) { if (inp && !(R && R.mode === 'type')) inp.value = ''; haptic('success'); }
    else {
      toast(t('r_' + m.reason, { p: (m.p || '').toUpperCase() })); haptic('error');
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
  if (m.id === myId) { haptic('error'); toast(t('boom_you')); }
  else try { tg.HapticFeedback.impactOccurred('heavy'); } catch (e) {}
}

// ---------- Розыгрыш 2 подарков (по очкам недели 📅 + подписка на канал) ----------
const gwLeft = () => Math.max(0, Math.floor((GW.end - Date.now()) / 1000));
const gwClock = s => { const d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60), x = s % 60;
  return (d ? d + L2(' д ', 'd ') : '') + [h, m, x].map(v => String(v).padStart(2, '0')).join(':'); };
const gwPics = cls => `<span class="gwpics ${cls || ''}" aria-hidden="true">${GW.prizes.map(p => `<img src="${p.img}" alt="" draggable="false">`).join('')}<i>✦</i><i>✦</i></span>`;
const GW_CH = '@brizgames';
function gwBanner() {
  if (!gwLeft()) return ''; // розыгрыш закончился — баннер на главной не нужен
  const over = false;
  return `<button class="gwban press" data-go="giveaway">${gwPics()}
    <span class="gw-t"><b>${L2('Розыгрыш 2 подарков', '2 gifts giveaway')}</b><small>${over ? L2('Итоги подведены', 'Results are in') : L2('Итоги в ночь на 1 января', 'Results on New Year’s night')}</small></span>
    <span class="gw-pill">${over ? L2('Итоги', 'Results') : L2('Условия', 'Rules')} ›</span></button>`;
}
let gwTop = null;
// Розыгрыш: тем, кто в топ-10 без подписки на канал, при открытии приложения — окно «подпишись» (бот может писать не всем)
let gwNudged = false;
function gwNudge() {
  if (gwNudged || !inTelegram || !gwLeft() || screen === 'room') return;
  gwNudged = true;
  api('/api/top', { board: 'gw' }).then(({ data }) => {
    gwTop = data;
    if (data.sub === false && data.me && data.me.place && data.me.place <= 10 && screen !== 'room' && !document.getElementById('sheet')) gwNudgeShow(data);
  }).catch(() => {});
}
function gwNudgeShow(data) {
  const p = data.me.place, top2 = p <= 2;
  openSheet(`🎁 ${L2('Ты на ' + p + '-м месте!', "You're #" + p + '!')}`, `<div class="gwnudge">${gwPics()}
      <p>${top2 ? L2('Сейчас ты забираешь NFT-подарок в розыгрыше. Но подарки получают только подписчики <b>@brizgames</b> — без подписки он уйдёт следующему.',
        'Right now you win an NFT gift. But only <b>@brizgames</b> followers get the gifts — without following it goes to the next player.')
        : L2('Ты в топ-10 розыгрыша 2 NFT-подарков. Подарки получают только подписчики <b>@brizgames</b> — подпишись, чтобы не потерять шанс.',
        "You're in the top 10 of the 2 NFT gifts giveaway. Only <b>@brizgames</b> followers get the gifts — follow so you don't lose your chance.")}</p>
      <p class="small">${L2('Итоги — в ночь на 1 января', 'Results on the night of Jan 1')} · ${L2("осталось", "left")} ${gwClock(gwLeft())}</p></div>
    <button class="primary" id="gwnsub">📣 ${L2('Подписаться', 'Follow')}</button>
    <button class="secondary" id="gwnlater">${L2('Позже', 'Later')}</button>`, d => {
    d.querySelector('#gwnlater').onclick = () => { tap(); closeSheet(); };
    d.querySelector('#gwnsub').onclick = () => {
      tap(); const u = 'https://t.me/' + GW_CH.slice(1);
      inTelegram ? tg.openTelegramLink(u) : window.open(u);
      const back = () => {
        if (document.hidden) return;
        document.removeEventListener('visibilitychange', back);
        setTimeout(() => api('/api/top', { board: 'gw' }).then(({ data }) => {
          gwTop = data;
          if (data.sub) { closeSheet(); toast(L2('✓ Подписка есть — ты в игре!', "✓ You're following — you're in!")); haptic('success'); }
        }).catch(() => {}), 1500);
      };
      document.addEventListener('visibilitychange', back);
    };
  });
}
function renderGiveawayNone() {
  $app.innerHTML = `${topBar()}
    <section class="gwhero gwnone"><img class="gwnone-ico" src="img/tab/gift.png" alt="" draggable="false">
      <h2>${L2('Пока розыгрышей нет', 'No giveaways right now')}</h2>
      <p>${L2('Новые розыгрыши подарков мы объявляем в канале ' + GW_CH + '. Подпишись — и узнаешь о них первым!', 'We announce new gift giveaways in ' + GW_CH + '. Follow to hear about them first!')}</p>
      <div id="gwsub" class="gwnone-sub"></div>
    </section>`;
  afterTop();
  gwSubBtn();
  if (inTelegram) api('/api/top', { board: 'gw' }).then(({ data }) => { gwTop = data; if (screen === 'giveaway') gwSubBtn(); }).catch(() => {});
  const onVis = () => { if (!document.hidden && screen === 'giveaway' && inTelegram) api('/api/top', { board: 'gw' }).then(({ data }) => { gwTop = data; gwSubBtn(); }).catch(() => {}); };
  document.addEventListener('visibilitychange', onVis);
  cleanup = () => document.removeEventListener('visibilitychange', onVis);
}
function renderGiveaway() {
  if (!gwLeft()) return renderGiveawayNone();
  const over = !gwLeft();
  const prize = (p, i) => `<div class="gwprize p${i + 1}"><img src="${p.img}" alt="${esc(p.name)}" draggable="false">
    <span class="gwplace">${['🥇', '🥈'][i]} ${i + 1} ${L2('место', 'place')}</span><b>${esc(p.name)}</b></div>`;
  $app.innerHTML = `${topBar()}
    <section class="gwhero">${gwPics('big')}
      <h2>${L2('Розыгрыш 2 подарков', '2 gifts giveaway')}</h2>
      <div class="gwclock">${over ? L2('Итоги подведены', 'Results are in') : `<small>${L2('До итогов', 'Ends in')}</small><b id="gwcd">${gwClock(gwLeft())}</b>`}</div>
    </section>
    <div class="gwprizes">${GW.prizes.map(prize).join('')}</div>
    <section class="gwcard"><h3>${L2('Условия', 'How to win')}</h3><ol class="gwsteps">
      <li><i>1</i><span><b>${L2('Играй в Briz', 'Play Briz')}</b><small>${L2('Двое лучших по очкам 📅 — забирают подарки', 'Top 2 by 📅 points win the gifts')}</small></span></li>
      <li><i>2</i><span><b>${L2('Подпишись на ', 'Follow ')}${GW_CH}</b></span><span id="gwsub"></span></li>
    </ol></section>
    <section class="gwcard"><h3>${over ? L2('Итоги', 'Final standings') : L2('Таблица', 'Standings')}</h3><div id="gwlist" class="toplist">${gwList()}</div></section>`;
  afterTop();
  gwSubBtn();
  if (inTelegram) api('/api/top', { board: 'gw' }).then(({ data }) => { gwTop = data; if (screen !== 'giveaway') return; const el = document.getElementById('gwlist'); if (el) el.innerHTML = gwList(); gwSubBtn(); }).catch(() => {});
  const tick = () => { const el = document.getElementById('gwcd'); if (!el) return; if (!gwLeft()) return go('giveaway'); el.textContent = gwClock(gwLeft()); };
  const timer = setInterval(tick, 1000);
  // вернулся из канала — перепроверим подписку
  const onVis = () => { if (!document.hidden && screen === 'giveaway' && inTelegram) api('/api/top', { board: 'gw' }).then(({ data }) => { gwTop = data; const el = document.getElementById('gwlist'); if (el) el.innerHTML = gwList(); gwSubBtn(); }).catch(() => {}); };
  document.addEventListener('visibilitychange', onVis);
  cleanup = () => { clearInterval(timer); document.removeEventListener('visibilitychange', onVis); };
}
function gwSubBtn() {
  const el = document.getElementById('gwsub');
  if (!el) return;
  const sub = gwTop && gwTop.sub;
  const none = el.classList.contains('gwnone-sub');
  el.innerHTML = sub ? `<em class="gwok">✓ ${none ? L2('Ты подписан — ждём новых розыгрышей!', "You're following — stay tuned!") : L2('Готово', 'Done')}</em>`
    : `<button class="${none ? 'primary' : 'gwgo'}">${none ? '📣 ' + L2('Подписаться на ', 'Follow ') + GW_CH : L2('Подписаться', 'Follow')}</button>`;
  const b = el.querySelector('button');
  if (b) b.onclick = () => { tap(); const u = 'https://t.me/' + GW_CH.slice(1); inTelegram ? tg.openTelegramLink(u) : window.open(u); };
}
function gwList() {
  if (!inTelegram && !gwTop) return `<p class="small center">${t('top_tg')}</p>`;
  if (!gwTop) return `<p class="small center">${t('loading')}</p>`;
  const subs = gwTop.subs || {};
  const rows = gwTop.top.slice(0, 5).map((r, i) => {
    const nosub = (r.me ? gwTop.sub : subs[r.id]) === false;
    return `<div class="trow ${r.me ? 'me' : ''} ${i < 2 ? 'gwwin' : ''}">
    <span class="tplace">${['🥇', '🥈', '🥉'][i] || i + 1}</span>${ava(r, 'rk')}<b>${esc(r.name)}${r.me ? ' ' + t('you') : ''}${nosub ? `<small class="gwnosub">${L2('не подписан', 'not following')}</small>` : ''}</b>
    ${i < 2 ? `<img class="gwmini" src="${GW.prizes[i].img}" alt="">` : ''}<span class="twins">${r.v} 📅</span></div>`; }).join('');
  const me = gwTop.me;
  const gap = me.place > 2 && gwTop.top[1] ? gwTop.top[1].v - me.v + 1 : 0;
  return `<div class="tme">${me.place ? L2('Ты на ', 'You are ') + '<b>' + me.place + L2('-м месте', ' place') + '</b> · <b>' + me.v + ' 📅</b>' : L2('Сыграй любую игру, чтобы попасть в таблицу', 'Play any game to get on the board')}${gap > 0 && gwLeft() ? `<br><span class="small">${L2('До 2 места: ', 'To 2nd place: ')}${gap} 📅</span>` : ''}</div>
    ${rows || `<p class="small center">${t('top_empty')}</p>`}
    <p class="small center gwfine">${L2('Без подписки подарок уйдёт следующему в таблице', 'No follow — the gift goes to the next player')}</p>`;
}

// ---------- Конкурсы ----------
let CT = { list: [], admin: false, me: { briz: 0, streak: 0 }, channel: '@brizgames', at: 0 };
const fmtLeft = sec => sec >= 3600 ? `${Math.floor(sec / 3600)} ${t('c_h')} ${Math.floor(sec % 3600 / 60)} ${t('c_m')}` : `${Math.max(1, Math.ceil(sec / 60))} ${t('c_m')}`;
function drawContestBanner() {
  const el = document.getElementById('cbanner');
  if (!el) return;
  const open = CT.list.filter(c => c.status === 'open');
  el.innerHTML = open.length ? `<button class="cbanner press" data-go="contests"><span class="cb-ic">🎁</span>
    <span><b>${esc(open[0].prize)}</b><small>${t('c_banner', { n: open.length })}</small></span><span>→</span></button>` : '';
}
function renderContests() {
  $app.innerHTML = `${gameBar()}<h2 class="h">${t('contests')}</h2><p class="small sub">${t('c_sub')}</p><div id="cbody"><p class="small center">${inTelegram ? t('loading') : t('need_tg')}</p></div>`;
  send({ t: 'contests' });
  drawContests();
}
function drawContests() {
  const el = document.getElementById('cbody');
  if (!el || !inTelegram) return;
  const passed = (CT.at ? (Date.now() - CT.at) / 1000 : 0);
  const card = c => {
    const okBriz = CT.me.briz >= c.minBriz, okStreak = CT.me.streak >= c.minStreak;
    const req = [c.needSub ? `📣 ${t('c_need_sub', { ch: esc(CT.channel) })}` : '', c.minBriz ? `${okBriz ? '✅' : '❌'} ${t('c_need_briz', { n: c.minBriz })}` : '',
      c.minStreak ? `${okStreak ? '✅' : '❌'} ${t('c_need_streak', { n: c.minStreak })}` : ''].filter(Boolean);
    const open = c.status === 'open';
    return `<section class="ccard ${open ? 'open' : ''}">
      <div class="c-prize"><span class="cb-ic">🎁</span><div><small>${t('c_prize')}</small><b>${esc(c.prize)}</b></div></div>
      <div class="c-title">${esc(c.title)}</div>
      ${req.length ? `<div class="c-req"><small>${t('c_req')}:</small>${req.map(r => `<span>${r}</span>`).join('')}</div>` : ''}
      <div class="small">${t('c_entries', { n: c.entries })}${open ? ' · ' + t('c_ends', { t: fmtLeft(Math.max(0, c.endsIn - passed)) }) : ''}</div>
      ${open ? (c.joined ? `<button class="secondary" disabled>${t('c_joined')}</button>`
        : `<button class="primary" data-cjoin="${c.id}">${t('c_join')}</button>`) + (c.needSub ? `<button class="secondary" data-chan>${t('c_open_channel')}</button>` : '')
        : `<p class="c-res">${c.status === 'done' ? (c.winner ? t('c_winner', { n: esc(c.winner.name) }) : t('c_nowin')) : t('c_cancelled')}</p>`}
      ${CT.admin && open ? `<div class="mp-row"><button class="secondary" data-cdraw="${c.id}">${t('c_draw')}</button><button class="secondary danger" data-ccancel="${c.id}">${t('c_cancel_btn')}</button></div>` : ''}
      ${c.myCode ? `<p class="small">${t('c_mycode', { c: esc(c.myCode) })}</p>` : ''}
      ${c.status === 'done' && c.seed ? `<details class="c-verify"><summary>${t('c_verify')}</summary><p class="small">${t('c_verify_txt', { h: c.seedHash, s: c.seed })}</p>
        ${c.codes ? `<p class="small">${t('c_codes')}: ${c.codes.map(esc).join(', ')}</p>` : ''}</details>` : ''}
    </section>`;
  };
  const anyOpen = CT.list.some(c => c.status === 'open');
  const soon = `<section class="ccard soon"><div class="soon-ic">🎁</div><b>${t('c_soon')}</b><p class="small">${t('c_soon_sub')}</p>
    <button class="primary" data-chan>${t('c_open_channel')}</button></section>`;
  el.innerHTML = (anyOpen ? '' : soon) + CT.list.map(card).join('') + (anyOpen ? `<p class="note">${t('c_rules')}</p>` : '') +
    (CT.admin ? `<section class="ccard admin"><b>${t('c_admin')}</b>
      <input id="ct-title" maxlength="60" placeholder="${t('c_title')}"><input id="ct-prize" maxlength="80" placeholder="${t('c_prize_ph')}">
      <div class="mp-row"><label class="small">${t('c_hours')}<input id="ct-hours" type="number" min="1" max="720" value="24"></label>
        <label class="small">${t('c_minbriz')}<input id="ct-briz" type="number" min="0" value="0"></label></div>
      <div class="mp-row"><label class="small">${t('c_minstreak')}<input id="ct-streak" type="number" min="0" value="0"></label>
        <label class="small ckbox"><input id="ct-sub" type="checkbox" checked> ${t('c_needsub_lbl')}</label></div>
      <button class="primary" id="ct-create">${t('c_create')}</button></section>` : '');
  el.querySelectorAll('[data-cjoin]').forEach(b => b.onclick = () => { tap(); send({ t: 'c_join', id: +b.dataset.cjoin }); });
  el.querySelectorAll('[data-chan]').forEach(b => b.onclick = () => { tap(); tg.openTelegramLink('https://t.me/' + CT.channel.replace('@', '')); });
  el.querySelectorAll('[data-cdraw]').forEach(b => b.onclick = () => { tap(); send({ t: 'c_draw', id: +b.dataset.cdraw }); });
  el.querySelectorAll('[data-ccancel]').forEach(b => b.onclick = () => { tap(); send({ t: 'c_cancel', id: +b.dataset.ccancel }); });
  const cr = document.getElementById('ct-create');
  if (cr) cr.onclick = () => {
    const v = id => document.getElementById(id);
    send({ t: 'c_create', title: v('ct-title').value, prize: v('ct-prize').value, hours: +v('ct-hours').value, minBriz: +v('ct-briz').value, minStreak: +v('ct-streak').value, needSub: v('ct-sub').checked });
    haptic('success');
  };
}

// ---------- Друзья ----------
let FR = { friends: [], incoming: [], outgoing: [], loaded: false };
let callFriend = null;        // кого позвать, как только создастся комната
let pendingFriendAdd = null;  // заявка по ссылке «добавь меня» — отправим после подключения

function renderFriends() {
  $app.innerHTML = `${topBar()}
    <h2 class="h">${t('friends')}</h2>
    <button class="primary" id="frlink">${t('fr_invite_app')}</button>
    <div id="frbody"><p class="small center">${inTelegram ? t('loading') : t('need_tg')}</p></div>`;
  afterTop();
  document.getElementById('frlink').onclick = () => { if (!needTelegram()) { tap(); shareFriendLink(); } };
  send({ t: 'friends' });
  drawFriends();
}

function drawFriends() {
  const el = document.getElementById('frbody');
  if (!el || !inTelegram) return;
  if (!FR.loaded) { el.innerHTML = `<p class="small center">${t(authBad ? 'auth_sub' : 'loading')}</p>`; return; }
  const row = (p, btns, sub) => `<div class="frow" data-fid="${p.id}">${ava(p, 'big')}
    <span class="sr-name"><b>${esc(p.name)}</b><small>${sub}</small></span><span class="fbtns">${btns}</span></div>`;
  const status = p => p.online ? `<span class="dot-on"></span>${t(p.inRoom ? 'fr_inroom' : 'fr_online')}` : t('fr_offline')
  const score = p => p.h2h && (p.h2h[0] + p.h2h[1] + p.h2h[2]) ? ` · <span class="h2h">⚔️ ${p.h2h[0]}:${p.h2h[1]}</span>` : '';
  el.innerHTML = `
    ${FR.incoming.length ? `<h3 class="h">${t('fr_requests')}</h3>${FR.incoming.map(p => row(p,
      `<button class="ojoin" data-acc="${p.id}">${t('fr_accept')}</button><button class="fx" data-del="${p.id}" aria-label="${t('fr_decline')}">✕</button>`, status(p))).join('')}` : ''}
    <h3 class="h">${t('fr_list')} · ${FR.friends.length}</h3>
    ${FR.friends.length ? FR.friends.map(p => row(p,
      `<button class="ojoin" data-call="${p.id}">${t('fr_call')}</button>`, status(p) + score(p))).join('') : `<p class="small fempty">${t('fr_empty')}</p>`}
    ${FR.outgoing.length ? `<h3 class="h">${t('fr_out')}</h3>${FR.outgoing.map(p => row(p,
      `<button class="fx" data-del="${p.id}" aria-label="${t('fr_cancel')}">✕</button>`, '⏳')).join('')}` : ''}`;
  el.querySelectorAll('[data-acc]').forEach(b => b.onclick = () => { tap(); send({ t: 'friend_add', id: +b.dataset.acc }); });
  el.querySelectorAll('[data-del]').forEach(b => b.onclick = () => { tap(); send({ t: 'friend_remove', id: +b.dataset.del }); });
  el.querySelectorAll('[data-call]').forEach(b => b.onclick = () => { tap(); callFriendToPlay(+b.dataset.call); });
  el.querySelectorAll('.frow .mava').forEach(a => a.onclick = () => playerSheet(+a.closest('.frow').dataset.fid));
}

// «Добавь меня в друзья»: на телефоне — карточка с кнопкой, на компьютере — ссылка (сразу открывает игру)
function shareFriendLink() {
  const plain = () => tg.openTelegramLink('https://t.me/share/url?url=' + encodeURIComponent(BOT_START('f_' + myTgId)) + '&text=' + encodeURIComponent(t('fr_link_text')));
  // готовое сообщение с кнопкой — и на телефоне, и на компьютере (если Telegram это умеет)
  if (tg.shareMessage && tg.isVersionAtLeast && tg.isVersionAtLeast('8.0')) {
    api('/api/friendlink', {}).then(({ data }) => sendPrepared(data.id, () => inlineShare('f') || plain())).catch(plain);
  } else if (!inlineShare('f')) plain();
}

// Позвать друга: создаём свою комнату (если её нет) и сразу шлём ему приглашение
function callFriendToPlay(id) {
  if (needTelegram()) return;
  if (R && screen === 'room') { send({ t: 'invite', id }); return; }
  callFriend = id;
  wantRoom = true; autoInvite = false; R = null; wantCode = null;
  send(Object.assign({ t: 'create', public: false }, roomOpts(mpMode)));
  go('room');
}

// Нажали на игрока (в комнате или в списке друзей) — добавить в друзья / удалить
// Профиль другого игрока — полноэкранное окно поверх игры (из комнаты не выходим)
function playerSheet(id) {
  if (!inTelegram || !id || id < 0 || id === myId || id === myTgId) return;
  const p = (R && R.players.find(x => x.id === id)) || FR.friends.find(x => x.id === id) || FR.incoming.find(x => x.id === id) || { id, name: '?' };
  send({ t: 'profile', id }); // подгружаем публичный профиль: ник, уровень, победы, счёт между вами
  openSheet(esc(p.name), `<div id="pubprof" data-id="${id}" class="pubprof">${playerPage(p, true)}</div>`, el => {
    el.classList.add('page');
    bindPlayerPage(el, id);
  });
}
function playerPage(p, loading) {
  const isFr = FR.friends.some(x => x.id === p.id), sent = FR.outgoing.some(x => x.id === p.id);
  const st = p.stats || {};
  const games = Object.keys(st).filter(g => MODES[g]).map(g => `<div class="pstat"><b>${MODES[g].icon} ${st[g].wins}</b><span class="small">${MODES[g].title} · ${st[g].games} ${t_n('games', st[g].games)}</span></div>`).join('');
  const r = p.ratings || {};
  return `<button class="back pback" id="pback">${t('back')}</button>
    <section class="pcard ppcard">
      <div class="avatar fr-${esc(p.frame || 'breeze')}" style="--ring:${frameRing(p.frame)}">${deco(p.frame)}<div>${esc(([...(p.name || '?')][0] || '?').toUpperCase())}${avaImg(p.id, p.av)}</div></div>
      <div class="pname">${esc(p.name)} ${p.cc ? `<span class="pflag" title="${esc(p.cc)}">${flagOf(p.cc)}</span>` : ''}</div>
      ${p.level ? `<div class="small">${t('level', { n: p.level })}</div>` : ''}
      ${WAVE}
    </section>
    ${loading ? `<p class="small center">${t('loading')}</p>` : `
    <div class="pstats">
      <div class="pstat"><b>🔥 ${p.best}</b><span class="small">${t('st_best')}</span></div>
      <div class="pstat"><b>💣 ${r.bomb || 500}</b><span class="small">${t('rating')} · ${MODES.bomb.title}</span></div>
      <div class="pstat"><b>♟️ ${r.chess || 500}</b><span class="small">${t('rating')} · ${MODES.chess.title}</span></div>
      <div class="pstat"><b>👥 ${p.friends}</b><span class="small">${t('fr_list')}</span></div>
    </div>
    ${h2hBlock(p)}
    ${games ? `<h3 class="h">${t('p_wins')}</h3><div class="pstats">${games}</div>` : ''}`}
    <div class="pactions">
    ${isFr ? `<button class="primary big" id="pfcall">🎮 ${t('fr_call')}</button><button class="secondary danger" id="pfdel">${t('fr_remove')}</button>`
      : `<button class="primary big" id="pfadd" ${sent ? 'disabled' : ''}>${sent ? t('fr_added') : t('fr_add')}</button>`}</div>`;
}
function bindPlayerPage(el, id) {
  const q = s => el.querySelector(s);
  if (q('#pback')) q('#pback').onclick = closeSheet;
  if (q('#pfadd')) q('#pfadd').onclick = () => { send({ t: 'friend_add', id }); toast(t('fr_added')); haptic('success'); closeSheet(); };
  if (q('#pfdel')) q('#pfdel').onclick = () => { send({ t: 'friend_remove', id }); closeSheet(); };
  if (q('#pfcall')) q('#pfcall').onclick = () => { closeSheet(); if (R && screen === 'room') callFriendToPlay(id); else { go('friends'); setTimeout(() => callFriendToPlay(id), 300); } };
}
// «Счёт между вами»: всего и по играм (с твоей стороны)
function h2hBlock(p) {
  const h = p.h2h;
  if (!h) return '';
  const [w, l, d] = h.all, any = w + l + d;
  const per = Object.entries(h.games || {}).filter(([g]) => MODES[g]).map(([g, v]) =>
    `<span class="h2hg">${MODES[g].icon} ${v[0]}:${v[1]}${v[2] ? ` <i>(${v[2]} ${t_n('draws', v[2])})</i>` : ''}</span>`).join('');
  return `<div class="h2hbox"><p class="small">⚔️ ${t('h2h')}</p>
    <div class="h2hscore ${w > l ? 'up' : w < l ? 'down' : ''}"><b>${w}</b><span>:</span><b>${l}</b></div>
    <p class="small">${any ? t('h2h_sub') + (d ? ` · ${d} ${t_n('draws', d)}` : '') : t('h2h_none')}</p>${per ? `<div class="h2hgames">${per}</div>` : ''}</div>`;
}
function fillProfileSheet(p) {
  const el = document.getElementById('pubprof');
  if (!el || +el.dataset.id !== p.id) return;
  el.innerHTML = playerPage(p, false);
  document.querySelector('#sheet .sheet-title').textContent = p.name;
  bindPlayerPage(document.getElementById('sheet'), p.id);
}
// нажатие на аватар игрока в комнате или в рейтинге
$app.addEventListener('click', e => {
  const el = e.target.closest('[data-uid]');
  if (el && ['room', 'top'].includes(screen) && !e.target.closest('button')) playerSheet(+el.dataset.uid);
});

// Пришло приглашение от друга — всплывающее окно «Принять»
function showInvite(m) {
  haptic('success');
  const g = MODES[m.mode] || MODES.bomb;
  openSheet(`${g.icon} ${t('invited', { n: esc(m.from.name), g: g.title })}`, `<div class="psheet">${ava(m.from, 'big')}</div>
    <button class="primary big" id="invacc">${t('accept')}</button><button class="secondary" id="invno">${t('later')}</button>`,
  el => {
    el.querySelector('#invacc').onclick = () => { closeSheet(); joinRoom(m.code); };
    el.querySelector('#invno').onclick = closeSheet;
  });
}

// ---------- Магазин: украшения за Briz ----------
const SHOP = {
  // жизни: новые «живые» (lives.js); старые цветные сердца и пр. — только у купивших (OLD_HEARTS)
  hearts: [['red', '❤️', 0], ['pixel', '❤️', 120], ['balloon', '🎈', 120], ['battery', '🔋', 150], ['mushroom', '🍄', 180], ['potion', '🧪', 180],
    ['bomb', '💣', 200], ['ghost', '👻', 220], ['slime', '🟢', 250], ['cat', '🐱', 270], ['fire', '🔥', 300], ['gem', '💎', 350], ['crown', '👑', 450],
    ['orange', '🧡', 80], ['yellow', '💛', 80], ['green', '💚', 80], ['blue', '💙', 80], ['purple', '💜', 80], ['star', '⭐', 180], ['bolt', '⚡', 180], ['pizza', '🍕', 180], ['flower', '🌸', 180]],
  chess: [['base', '♟', 0], ['retro', '♟', 250], ['jelly', '♟', 300], ['cute', '♟', 350], ['space', '♟', 400], ['neon', '♟', 450], ['lava', '♟', 500], ['gold', '♟', 600],
    ['wood', '♟', 150], ['green', '♟', 150], ['ice', '♟', 250], ['candy', '♟', 250]],
  tiles: [['base', 'AB', 0], ['comic', 'AB', 120], ['candy', 'AB', 150], ['pixel', 'AB', 180], ['ice', 'AB', 200], ['neon', 'AB', 220], ['jelly', 'AB', 250], ['glitch', 'AB', 280], ['rainbow', 'AB', 300], ['gold', 'AB', 360], ['lava', 'AB', 360], ['matrix', 'AB', 450]],
};
const SLOT = { hearts: 'heart', tiles: 'tile', chess: 'chess' };
// Скины шахмат: цвета доски и фигур (видит только сам игрок, на своей доске)
const CHESS_SKINS = {
  base: { lt: '#dce7f7', dk: '#6f8fc8', w: ['#ffffff', '#9fb2cf'], b: ['#14244a', '#7f98c8'] },
  wood: { lt: '#f0d9b5', dk: '#b58863', w: ['#fffaf0', '#c9a27a'], b: ['#3b2414', '#8a6a4a'] },
  green: { lt: '#eeeed2', dk: '#769656', w: ['#ffffff', '#a9b88f'], b: ['#262421', '#6f6a5f'] },
  ice: { lt: '#eef9ff', dk: '#8fc9e8', w: ['#ffffff', '#a6d3ea'], b: ['#0e4c6e', '#6fb3d6'] },
  candy: { lt: '#ffe3f1', dk: '#9fe3d0', w: ['#ffffff', '#f3a6c8'], b: ['#c2185b', '#ff9cc4'] },
  cute: { lt: '#fff4d6', dk: '#ffc2b5', cute: true },
  retro: { lt: '#9bbc0f', dk: '#8bac0f', w: ['#e0f8cf', '#306230'], b: ['#0f380f', '#306230'] },
  jelly: { lt: '#fff0f5', dk: '#ffc9dc', jelly: true, tex: true },
  space: { lt: '#262d66', dk: '#121640', w: ['#eaf6ff', '#7fb2ff'], b: ['#c08cff', '#4a1f9a'], glow: true, tex: true, ws: '#0b1030', bs: '#f0e6ff' },
  lava: { lt: '#3a1a10', dk: '#160a07', w: ['#f6e7c8', '#8a6a4a'], b: ['#141416', '#f6e7c8'], tex: true, ws: '#141416', bs: '#f6e7c8' },
  neon: { lt: '#1c1c3a', dk: '#2c1f55', w: ['#3af2ff', '#0a6f7a'], b: ['#ff4fd8', '#7a1a66'], glow: true },
  gold: { lt: '#e9e6df', dk: '#141414', w: ['#ffd76a', '#9a6e12'], b: ['#1a1a1c', '#d4a93a'], tex: true, ws: '#3a2a00', bs: '#e8c35a' },
};
const chessSkin = () => CHESS_SKINS[S.eq && S.eq.chess] || CHESS_SKINS.base;
function chessPiece(code, sk) { // фигура в выбранном скине
  sk = sk || chessSkin();
  if (sk.cute) return pieceSvg(code);
  if (sk.jelly) return jellyPiece(code);
  const white = code[0] === 'w', [fill, cut] = white ? sk.w : sk.b;
  const st = white ? sk.ws : sk.bs; // обводка — чтобы фигура не терялась на текстурной доске
  return `<svg class="piece flat ${white ? 'pw' : 'pb'} ${sk.glow === true || (sk.glow === 'w' && white) ? 'pglow' : ''}" viewBox="0 0 45 45" aria-hidden="true" style="--pg:${fill}"><g fill="${fill}" ${st ? `stroke="${st}" stroke-width="1.6" stroke-linejoin="round" paint-order="stroke"` : ''}>${FLAT[code[1]](cut)}</g></svg>`;
}
const skinVars = sk => `--lt:${sk.lt};--dk:${sk.dk}`;
const skinId = () => (CHESS_SKINS[S.eq && S.eq.chess] ? S.eq.chess : 'base');
// «Мармелад»: глянцевые фигурки-конфеты (лайм против винограда) на клубничной доске
function jellyPiece(code) {
  const white = code[0] === 'w', id = 'jp' + (++__icoN);
  const [a, b, rim] = white ? ['#d9ff8a', '#3ec95a', '#1f8a3a'] : ['#e2c4ff', '#8a3dff', '#3d0f80'];
  return `<svg class="piece jelly" viewBox="0 0 64 64" aria-hidden="true"><defs><linearGradient id="${id}" x1="0" y1="0" x2=".3" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs>
    <g fill="url(#${id})" fill-opacity=".92" stroke="${rim}" stroke-width="2.4" stroke-linejoin="round" style="filter:drop-shadow(0 2px 1px rgb(0 0 0 / .3))">${PIECE_SHAPES[code[1]]}</g>
    <ellipse cx="25" cy="20" rx="5" ry="2.6" fill="#fff" opacity=".85" transform="rotate(-25 25 20)"/><circle cx="38" cy="44" r="1.6" fill="#fff" opacity=".7"/></svg>`;
}
// мини-доска 2×2 (плитка в магазине) или 4×4 (витрина)
function miniBoard(id, n) {
  const sk = CHESS_SKINS[id] || CHESS_SKINS.base;
  const P = n === 2 ? ['', 'bN', 'wK', ''] : ['bR', '', 'bK', '', '', 'bP', '', 'wN', 'wP', '', '', '', '', 'wQ', '', 'wK'];
  let c = '';
  for (let i = 0; i < n * n; i++) c += `<i class="${(Math.floor(i / n) + i) % 2 ? 'dk' : 'lt'}">${P[i] ? chessPiece(P[i], sk) : ''}</i>`;
  return `<span class="minib m${n} skin-${CHESS_SKINS[id] ? id : 'base'}" style="${skinVars(sk)}">${c}</span>`;
}
const cosIcon = (cat, id) => (SHOP[cat].find(x => x[0] === id) || SHOP[cat][0])[1];
const myCos = () => ({ heart: S.eq.heart || 'red', tile: S.eq.tile || 'base', chess: S.eq.chess || 'base' });
let shopCat = 'frames', shopPick = null, starBusy = null;
// рамка оплачена звёздами (подтвердил сервер): открыть, надеть, праздновать
// рамку сменили: обновить аватарку на вкладке «Профиль» и переподключиться, чтобы в комнатах была новая рамка
function frameChanged() {
  if (TABS.some(x => x[0] === screen)) renderTabs(screen);
  if (ws) { try { ws.close(); } catch (e) {} }
}
function starGot(key) {
  if (!/^frame:[a-z]{1,16}$/.test(key || '')) return;
  if (!S.owned.includes(key)) S.owned.push(key);
  S.frame = key.slice(6); starBusy = null; save(); confetti(); haptic('success'); toast(t('bought'));
  frameChanged();
  if (screen === 'shop') drawShop(); else if (screen === 'profile') renderProfile();
}

function shopItems() {
  if (shopCat === 'frames') return FRAMES.filter(f => (!f.admin || isAdmin) && (!f.until || new Date() < new Date(f.until) || owns('frame:' + f.id))).map(f => ({ id: f.id, price: f.price || 0, stars: f.stars || 0, earn: !f.price && !f.stars && f.id !== 'breeze', ring: f.ring, lim: !!f.until,
    owned: isAdmin || f.id === 'breeze' || (f.price || f.stars ? owns('frame:' + f.id) : !!f.test(profileStats())), on: (S.frame || 'breeze') === f.id, need: f.need }))
    // в магазине — только рамки с украшениями; старые простые кольца видны лишь тем, у кого они есть (и в профиле)
    .filter(i => i.id === 'breeze' || i.on || hasDeco(i.id) || (i.owned && !isAdmin));
  const slot = SLOT[shopCat], cur = myCos()[slot];
  return SHOP[shopCat].map(([id, icon, price]) => ({ id, icon, price, owned: price === 0 || owns(slot + ':' + id), on: cur === id }))
    .filter(i => !(shopCat === 'hearts' ? OLD_HEARTS : shopCat === 'chess' ? OLD_SKINS : new Set()).has(i.id) || i.on || (i.owned && !isAdmin));

}

function renderShop() {
  const cats = [['frames', '🖼️'], ['hearts', '❤️'], ['tiles', '🔤'], ['chess', '♟️']];
  $app.innerHTML = `${topBar()}
    <h2 class="h">${t('shop')}</h2>
    <p class="small sub">${t('shop_sub')}</p>
    <div class="scats">${cats.map(([c, ic]) => `<button class="scat ${c === shopCat ? 'on' : ''}" data-cat="${c}">${ic} ${t('c_' + c)}</button>`).join('')}</div>
    <section class="showcase" id="showcase"></section>
    <div class="sgrid" id="sgrid"></div>
    <div class="sbar"><button class="primary" id="sact"></button></div>`;
  afterTop();
  $app.querySelectorAll('[data-cat]').forEach(b => b.onclick = () => { shopCat = b.dataset.cat; shopPick = null; tap(); renderShop(); });
  drawShop();
}

function drawShop() {
  const items = shopItems();
  const pick = items.find(i => i.id === shopPick) || items.find(i => i.on) || items[0];
  shopPick = pick.id;
  // витрина: аватар с рамкой, сердечки, бомба со слогом — с примеркой выбранного
  const c = myCos(), fr = shopCat === 'frames' ? pick : FRAMES.find(f => f.id === (S.frame || 'breeze')) || FRAMES[0];
  if (shopCat !== 'frames') c[SLOT[shopCat]] = pick.id;
  const u = inTelegram && tg.initDataUnsafe && tg.initDataUnsafe.user;
  const letter = esc(((u && u.first_name) || t('guest'))[0].toUpperCase());
  document.getElementById('showcase').innerHTML = shopCat === 'chess' ? `<div class="rays" aria-hidden="true"></div>${miniBoard(pick.id, 4)}` : `<div class="rays" aria-hidden="true"></div>
    <div class="sc-player"><div class="avatar fr-${fr.id}" style="--ring:${fr.ring}">${deco(fr.id)}<div>${letter}${avaImg(myTgId, myAv)}</div></div>
      <div class="sc-hearts noico">${[0, 1, 2].map(i => lifeIcon(c.heart, i)).join('')}</div></div>
    <div class="sc-bomb"><span class="sc-bombicon">💣</span>
      <span class="ptile tile-${c.tile}"><b>${LANG === 'ru' || LANG === 'uk' ? 'РА' : 'LE'}</b></span></div>`;
  document.getElementById('sgrid').innerHTML = items.map(i => `
    <button class="sitem ${i.id === pick.id ? 'pick' : ''} ${i.on ? 'on' : ''}" data-item="${i.id}">
      ${shopCat === 'frames' ? (hasDeco(i.id) ? `<span class="avatar mini fr-${i.id}" style="--ring:${i.ring}">${deco(i.id)}<div></div></span>` : `<i class="sring fr-${i.id}" style="--ring:${i.ring}"></i>`)
        : shopCat === 'chess' ? miniBoard(i.id, 2)
        : shopCat === 'tiles' ? `<span class="ptile small tile-${i.id}"><b>${L2('АБ', 'AB')}</b></span>` : shopCat === 'hearts' ? `<span class="sicon noico">${lifeIcon(i.id)}${lifeLost(i.id)}</span>` : `<span class="sicon noico">${i.icon}</span>`}
      ${i.lim && !i.owned ? `<em class="slim">${L2('до 15.01', 'until Jan 15')}</em>` : ''}<small>${i.on ? t('equipped') : i.owned ? t('equip') : i.earn ? '🏆' : i.stars ? i.stars + ' ⭐' : i.price + ' 🪙'}</small></button>`).join('');
  document.querySelectorAll('[data-item]').forEach(b => b.onclick = () => { shopPick = b.dataset.item; tap(); drawShop(); });
  const btn = document.getElementById('sact');
  btn.disabled = false;
  if (pick.on) { btn.textContent = t('equipped'); btn.disabled = true; }
  else if (pick.owned) btn.textContent = t('equip');
  else if (pick.earn) { btn.textContent = '🏆 ' + pick.need; btn.disabled = true; }
  else if (pick.stars) { btn.textContent = starBusy ? '⏳' : L2(`Купить за ${pick.stars} ⭐`, `Buy for ${pick.stars} ⭐`); btn.disabled = starBusy || !inTelegram; }
  else if (coins() < pick.price) { btn.textContent = t('not_enough', { n: pick.price - coins() }); btn.disabled = true; }
  else btn.textContent = t('buy', { p: pick.price });
  btn.onclick = () => {
    if (!pick.owned && pick.stars) { // оплата звёздами: ссылку на счёт даёт сервер, рамку выдаёт он же после оплаты
      if (starBusy || !inTelegram) return;
      starBusy = pick.id; tap(); send({ t: 'star_buy', item: pick.id }); drawShop();
      setTimeout(() => { if (starBusy === pick.id) { starBusy = null; if (screen === 'shop') drawShop(); } }, 15000);
      return;
    }
    if (!pick.owned) {
      if (pick.earn || coins() < pick.price) return;
      const key = (shopCat === 'frames' ? 'frame' : SLOT[shopCat]) + ':' + pick.id;
      S.owned.push(key); S.paid[key] = pick.price;
      toast(t('bought')); confetti(); shownBalance = null;
    } else tap();
    if (shopCat === 'frames') S.frame = pick.id; else S.eq[SLOT[shopCat]] = pick.id;
    save(); haptic('success');
    frameChanged(); // новая аватарка внизу + переподключимся с новыми украшениями
    const hb = document.getElementById('homebal'); if (hb) hb.textContent = `🪙 ${coins()}`;
    drawShop();
  };
}

// ---------- Вкладка «Рейтинг»: три таблицы ----------
const bico = n => `<span class="inl"><img class="fx3d" src="img/fx/${n}.png" alt="" draggable="false"></span>`;
const BOARDS = [['briz', bico('brizcoin')], ['week', bico('calsun')], ['streak', bico('fire3')], ['rating_bomb', bico('bomb3')], ['rating_chess', bico('knight')]];
let topBoard = 'briz';
function renderTop() {
  $app.innerHTML = `${topBar()}
    <h2 class="h">${t('top')}</h2>
    <div class="modes">${BOARDS.map(([b, ic]) => `<button class="mchip ${b === topBoard ? 'on' : ''}" data-board="${b}">${ic} ${t('tb_' + b)}</button>`).join('')}</div>
    <p class="small sub">${t('tb_' + topBoard + '_sub')}</p>
    <div id="toplist" class="toplist"><p class="small center">${inTelegram ? t('loading') : t('top_tg')}</p></div>`;
  afterTop();
  $app.querySelectorAll('[data-board]').forEach(b => b.onclick = () => { topBoard = b.dataset.board; tap(); renderTop(); });
  if (!inTelegram) return;
  const board = topBoard, icon = BOARDS.find(x => x[0] === board)[1];
  api('/api/top', { board }).then(({ data }) => {
    const el = document.getElementById('toplist');
    if (!el || screen !== 'top' || board !== topBoard) return;
    const rows = data.top.map((r, i) => `<div class="trow ${r.me ? 'me' : ''}" data-uid="${r.id}">
        <span class="tplace">${['🥇', '🥈', '🥉'][i] || i + 1}</span>${ava(r, 'rk')}
        <b>${esc(r.name)}${r.me ? ' ' + t('you') : ''}</b><span class="twins">${r.v} ${icon}</span></div>`).join('');
    el.innerHTML = `<div class="tme">${t('tb_me', { v: '<b>' + data.me.v + ' ' + icon + '</b>' })}${data.me.place ? ' · ' + t('place', { n: '<b>' + data.me.place + '</b>' }) : ''}
      <span class="small"> · ${t('online', { n: data.online })}</span></div>
      ${rows || `<p class="small center">${t('top_empty')}</p>`}
      <button class="primary" id="topplay">${t('play_btn')}</button>`;
    document.getElementById('topplay').onclick = () => go('home');
  }).catch(st => {
    if (st === 401) authExpired();
    const el = document.getElementById('toplist');
    if (el) el.innerHTML = `<p class="small center">${t(st === 401 ? 'auth_sub' : 'load_fail')}</p>`;
  });
}

// Открыть экран по ссылке (#word, #profile…) или комнату по приглашению (?startapp=r_КОД)
const START = [...GAMES.map(g => g.id), 'giveaway', 'contests', 'friends', 'shop', 'top', 'profile', 'blitz', 'wordfree', 'lies', 'tquiz', 'emojifree', 'detective', 'about'];
// комната приходит либо в start_param (прямая ссылка), либо в ?room= (кнопка от бота)
const startParam = inTelegram && tg.initDataUnsafe && tg.initDataUnsafe.start_param || '';
// Откуда открыли: рекламная ссылка (s_метка) или приглашение — для статистики в админке
function openSrc() {
  const qp = new URLSearchParams(location.search), sp = startParam || qp.get('src') || '';
  if (/^s_[A-Za-z0-9_-]{1,40}$/.test(sp)) return sp;
  if (/^r_/.test(sp) || qp.get('room')) return 'room';
  if (/^f_/.test(sp) || qp.get('friend')) return 'friend';
  if (/^q_/.test(sp) || qp.get('aq')) return 'aq';
  return '';
}
const roomParam = (new URLSearchParams(location.search).get('room') || '').toUpperCase();
const inviteCode = /^r_[A-Z0-9]{5}$/.test(startParam) ? startParam.slice(2) : /^[A-Z0-9]{5}$/.test(roomParam) ? roomParam : '';
const friendParam = /^f_\d{1,15}$/.test(startParam) ? startParam.slice(2) : (new URLSearchParams(location.search).get('friend') || '');
if (/^\d{1,15}$/.test(friendParam) && +friendParam !== myTgId) { pendingFriendAdd = +friendParam; S.onboarded = true; } // «добавь меня в друзья» по ссылке
const aqParam = (/^q_[A-Z0-9]{6}$/.test(startParam) ? startParam.slice(2) : (new URLSearchParams(location.search).get('aq') || '')).toUpperCase();
if (inviteCode) {
  S.onboarded = true; // по приглашению — сразу в комнату, без приветствия
  joinRoom(inviteCode);
} else if (/^[A-Z0-9]{6}$/.test(aqParam)) { S.onboarded = true; AQ.code = aqParam; go('aboutplay'); // по ссылке на «Викторину про меня»
} else if (startParam === 'giveaway') { S.onboarded = true; go('giveaway'); // кнопка из поста в канале: t.me/brizgames_bot/Briz?startapp=giveaway
} else go(START.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'home');
syncFromServer();
if (inTelegram) net(); // сразу на связи: приглашения и заявки от друзей приходят в любой момент
document.addEventListener('visibilitychange', () => {
  if (!inTelegram) return;
  if (wsOpen) ws.send(JSON.stringify({ t: 'friend_vis', hidden: document.hidden }));
  if (!document.hidden) net();
});

// ---------- Новогодний снег (с 15 декабря по 15 января), выключается в профиле ----------
function snowSeason(d) {
  d = d || new Date();
  const m = d.getMonth() + 1, day = d.getDate();
  return (m === 12 && day >= 15) || (m === 1 && day <= 15);
}
const snowReduced = () => window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
function snowOn() { return snowSeason() && (S.snow === undefined ? !snowReduced() : !!S.snow); }
let snowStop = null;
function snowApply() {
  document.body.classList.toggle('xmas', snowOn());
  if (!snowOn()) { if (snowStop) { snowStop(); snowStop = null; } return; }
  if (snowStop) return;
  const cv = document.createElement('canvas');
  cv.id = 'snow'; cv.setAttribute('aria-hidden', 'true');
  document.body.appendChild(cv);
  const ctx = cv.getContext('2d');
  let W = 0, H = 0, dpr = 1, flakes = [], raf = 0, last = 0;
  const resize = () => {
    dpr = Math.min(2, window.devicePixelRatio || 1); W = innerWidth; H = innerHeight;
    cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const n = Math.round(Math.min(70, W * H / 14000)); // мало снежинок — не мешают и не греют телефон
    while (flakes.length < n) flakes.push(mk(true));
    flakes.length = n;
  };
  const mk = any => ({ x: Math.random() * W, y: any ? Math.random() * H : -8, r: 1 + Math.random() * 2.6, s: 18 + Math.random() * 38,
    w: Math.random() * 6.28, ws: .6 + Math.random() * 1.2, a: .35 + Math.random() * .5 });
  const frame = t => {
    raf = requestAnimationFrame(frame);
    const dt = Math.min(.05, (t - last) / 1000 || 0); last = t;
    if (document.hidden) return;
    ctx.clearRect(0, 0, W, H);
    for (const f of flakes) {
      f.y += f.s * dt; f.w += f.ws * dt; f.x += Math.sin(f.w) * 12 * dt;
      if (f.y > H + 8) Object.assign(f, mk(false));
      ctx.globalAlpha = f.a; ctx.beginPath(); ctx.arc(f.x, f.y, f.r, 0, 6.283); ctx.fillStyle = '#fff'; ctx.fill();
    }
  };
  resize(); addEventListener('resize', resize); raf = requestAnimationFrame(frame);
  snowStop = () => { cancelAnimationFrame(raf); removeEventListener('resize', resize); cv.remove(); flakes = []; };
}
snowApply();
