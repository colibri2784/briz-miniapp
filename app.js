'use strict';

// Ссылка на бота — впиши после создания бота в @BotFather, например 'https://t.me/briz_game_bot'
const BOT_LINK = 'https://t.me/brizgames_bot/Briz';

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
if (nativeBack) { try { tg.BackButton.onClick(() => go('home')); } catch (e) {} }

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
if (!S || typeof S !== 'object' || typeof S.balance !== 'number' || typeof S.days !== 'object')
  S = { balance: 0, days: {}, streak: 0, lastPlayed: null };

let saveWarned = false;
function save() {
  try { localStorage.setItem(KEY, JSON.stringify(S)); }
  catch (e) { if (!saveWarned) { saveWarned = true; toast('⚠️ Не получается сохранить прогресс'); } }
}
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
  if (S.streak % 7 === 0) { S.balance += 15; setTimeout(() => toast(`🔥 ${S.streak} дней подряд! +15 Briz`, 'gold'), 600); }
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
function dayChanged() {
  if (dayKey() === currentDay) return false;
  currentDay = dayKey();
  toast('🌅 Наступил новый день — новые игры!');
  go('home');
  return true;
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) dayChanged(); });
function go(name) {
  if (cleanup) { cleanup(); cleanup = null; }
  screen = name;
  window.scrollTo(0, 0);
  setBack(name !== 'home');
  $app.classList.remove('enter'); void $app.offsetWidth; $app.classList.add('enter');
  ({ home: renderHome, quiz: renderQuiz, word: renderWord, emoji: renderEmoji })[name]();
}
$app.addEventListener('click', e => {
  const b = e.target.closest('[data-go]');
  if (b) { tap(); go(b.dataset.go); }
});

// Верхняя полоска на экранах игр: «Назад» (вне Telegram) и баланс
const gameBar = () => `<div class="gamebar">
  ${nativeBack ? '<span></span>' : '<button class="back" data-go="home">← Назад</button>'}
  <span class="pill" id="bal">🪙 ${S.balance}</span></div>`;

// Кнопка «Дальше» на экране результата — к следующей несыгранной игре
function nextButton() {
  const g = GAMES.find(x => !isDone(x.id));
  return g
    ? `<button class="secondary" data-go="${g.id}">Дальше: ${g.icon} ${g.title} →</button>`
    : '<button class="secondary" data-go="home">На сегодня всё 😎 К играм</button>';
}

function share(text) {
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

// ---------- Главный экран ----------
let shownBalance = null; // какой баланс видели в прошлый раз — чтобы анимировать рост

function renderHome() {
  const d = today();
  const status = {
    quiz: d.quiz && d.quiz.done ? `${d.quiz.correct}/10` : d.quiz && d.quiz.i ? `${d.quiz.i}/10` : null,
    word: d.word && d.word.done ? (d.word.won ? `${d.word.guesses.length}/6` : 'мимо') : null,
    emoji: d.emoji && d.emoji.done ? `${d.emoji.correct}/5` : d.emoji && d.emoji.i ? `${d.emoji.i}/5` : null,
  };
  const doneCount = GAMES.filter(g => isDone(g.id)).length;
  const st = streakNow();
  const inWeek = st === 0 ? 0 : (st % 7 || 7);
  const playedToday = S.lastPlayed === dayKey();
  const firstVisit = !S.onboarded;

  $app.innerHTML = `
    <header class="top">
      <div class="logo">${LOGO}<span class="logo-text">Briz</span></div>
      <div class="issue">Выпуск №${issueNo()}</div>
    </header>

    ${firstVisit ? `<section class="onboard">
      <b>👋 Привет! Это Briz</b>
      <div>🎮 Каждый день — 3 новые мини-игры</div>
      <div>🪙 За победы получаешь Briz</div>
      <div>🔥 Играй каждый день — за 7 дней подряд бонус</div>
      <button class="primary" id="gotit">Погнали!</button>
    </section>` : ''}

    <section class="stats">
      <div class="stat"><div class="big" id="homebal">🪙 ${shownBalance ?? S.balance}</div><div class="small">Briz</div></div>
      <div class="stat">
        <div class="big"><span class="${playedToday ? 'fire' : 'fire off'}">🔥</span> ${st}</div>
        <div class="small">${plural(st, 'день', 'дня', 'дней')} подряд</div>
      </div>
    </section>

    <section class="week">
      <div class="dots">${Array.from({ length: 7 }, (_, i) =>
        `<span class="dot ${i < inWeek ? 'on' : ''}">${i === 6 ? '🎁' : ''}</span>`).join('')}</div>
      <div class="small">${inWeek === 7 ? 'Бонус +15 Briz получен! 🎉' : `Ещё ${7 - inWeek} ${plural(7 - inWeek, 'день', 'дня', 'дней')} до +15 Briz`}</div>
    </section>

    <section class="mission">
      <div class="mission-head"><b>Сегодня: ${doneCount}/3</b>
        <span class="small">${doneCount === 3 ? 'Красиво! На сегодня всё 😎' : 'Пройди все игры дня'}</span></div>
      <div class="segs">${GAMES.map(g => `<i class="${isDone(g.id) ? 'on' : ''}"></i>`).join('')}</div>
    </section>

    <div class="games">
      ${GAMES.map(g => `
        <button class="game g-${g.id} ${isDone(g.id) ? 'done' : ''}" data-go="${g.id}">
          <span class="gicon">${g.icon}</span>
          <span class="gtext"><b>${g.title}</b><small>${g.sub}</small></span>
          <span class="gstatus">${isDone(g.id) ? '✓ ' + status[g.id] : status[g.id] ? '▶ ' + status[g.id] : '+' + g.max + ' 🪙'}</span>
        </button>`).join('')}
    </div>

    <section class="timer-card">
      <div class="small">Новые игры через</div>
      <div id="cd">--:--:--</div>
    </section>
    <p class="note">Briz — игровые очки, денежной ценности не имеют.</p>`;

  const gotit = document.getElementById('gotit');
  if (gotit) gotit.onclick = () => { S.onboarded = true; save(); go('home'); };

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

  const cd = document.getElementById('cd');
  const tick = () => {
    const now = new Date(), next = new Date(now); next.setHours(24, 0, 0, 0);
    if (dayChanged()) return;
    const s = Math.floor((next - now) / 1000);
    cd.textContent = [s / 3600, (s % 3600) / 60, s % 60].map(x => String(Math.floor(x)).padStart(2, '0')).join(':');
  };
  tick();
  const timer = setInterval(tick, 1000);
  cleanup = () => clearInterval(timer);
}

// ---------- Общий экран результата ----------
function resultScreen({ emoji, score, title, bar, earned, good, shareText }) {
  $app.innerHTML = `${gameBar()}
    <div class="result">
      <div class="result-emoji">${emoji}</div>
      <h2>${score}</h2>
      <div class="rank">${title}</div>
      ${bar ? `<div class="bar">${bar}</div>` : ''}
      <div class="earned">+${earned} 🪙 Briz</div>
      <button class="primary" id="share">📤 Поделиться в чат</button>
      ${nextButton()}
    </div>`;
  document.getElementById('share').onclick = () => share(shareText);
  if (good) confetti();
}

// Кнопки-ответы для викторины и эмодзи-кино
function answerButtons(opts, correct, onAnswer) {
  const buttons = [...$app.querySelectorAll('.opt')];
  let answered = false;
  buttons.forEach(b => b.addEventListener('click', () => {
    if (answered || dayChanged()) return;
    answered = true;
    const ok = opts[+b.dataset.k] === correct;
    buttons.forEach(x => {
      if (opts[+x.dataset.k] === correct) x.classList.add('right');
      else if (x === b) x.classList.add('wrong');
      else x.classList.add('dim');
      x.disabled = true;
    });
    if (ok) haptic('success'); else haptic('error');
    onAnswer(ok, b);
  }));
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
      shareText: `Briz · Викторина №${issueNo()}: ${st.correct}/10 — ${quizTitle(st.correct)}\n${bar}`,
    });
  }

  const q = dailyQuiz()[st.i];
  const opts = shuffled(q.a, rng(hashStr(dayKey() + '|q|' + st.i)));
  $app.innerHTML = `${gameBar()}
    <div class="progress"><div style="width:${st.i * 10}%"></div></div>
    <div class="meta"><span class="tag">${esc(q.c)}</span><span>Вопрос ${st.i + 1} из 10</span></div>
    <h2 class="question">${esc(q.q)}</h2>
    <div class="options">${opts.map((o, k) => `<button class="opt" data-k="${k}">${esc(o)}</button>`).join('')}</div>
    <div class="score">Правильных: ${st.correct}</div>`;

  answerButtons(opts, q.a[0], (ok, btn) => {
    st.marks.push(ok ? 1 : 0);
    st.i++;
    if (ok) { st.correct++; award(1, btn); }
    if (st.i >= 10) { st.done = true; S.balance += 2; markPlayed(); }
    save();
    setTimeout(() => { if (screen === 'quiz') renderQuiz(); }, 1100);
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

function renderWord() {
  const d = today();
  if (!d.word) { d.word = { guesses: [], done: false, won: false }; save(); }
  const st = d.word;
  const answer = dailyWord();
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
      <h2 class="title">Слово дня №${issueNo()}</h2>
      ${legend}
      <div class="grid">${rows}</div>
      ${st.done ? '' : `<div class="kb">${kb}</div>`}`;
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
    resultScreen({
      emoji: st.won ? '🎉' : '🤔',
      score: st.won ? `${st.guesses.length} из 6` : answer.toUpperCase(),
      title: st.won ? wordTitle(st) : 'Слово было: ' + answer.toUpperCase() + '. ' + wordTitle(st),
      bar: pic.replace(/\n/g, '<br>'), earned: st.won ? 9 - st.guesses.length : 0, good: st.won,
      shareText: `Briz · Слово дня №${issueNo()}: ${st.won ? st.guesses.length : 'X'}/6\n${pic}`,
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
    st.guesses.push(cur);
    const won = cur === answer;
    cur = '';
    revealRow = st.guesses.length - 1;
    if (won || st.guesses.length >= 6) {
      st.done = true; st.won = won;
      if (won) S.balance += 9 - st.guesses.length;
      S.wordTutorial = true;
      markPlayed();
    }
    save();
    busy = true;
    draw();
    timers.push(setTimeout(() => {
      busy = false; revealRow = -1;
      if (screen !== 'word') return;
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
      shareText: `Briz · Эмодзи-кино №${issueNo()}: ${st.correct}/5 — ${emojiTitle(st.correct)}\n${bar}`,
    });
  }

  const p = dailyEmoji()[st.i];
  const r = rng(hashStr(dayKey() + '|e|' + st.i));
  let wrong = shuffled(EMOJI.filter(x => x.c === p.c && x.a !== p.a).map(x => x.a), r).slice(0, 3);
  if (wrong.length < 3) // если в категории мало загадок — добираем из других
    wrong = wrong.concat(shuffled(EMOJI.filter(x => x.c !== p.c).map(x => x.a), r).slice(0, 3 - wrong.length));
  const opts = shuffled([p.a, ...wrong], r);

  $app.innerHTML = `${gameBar()}
    <div class="progress"><div style="width:${st.i * 20}%"></div></div>
    <div class="meta"><span class="tag">${esc(p.c)}</span><span>${st.i + 1} из 5</span></div>
    <div class="emoji-big">${p.e}</div>
    <div class="options">${opts.map((o, k) => `<button class="opt" data-k="${k}">${esc(o)}</button>`).join('')}</div>`;

  answerButtons(opts, p.a, (ok, btn) => {
    st.marks.push(ok ? 1 : 0);
    st.i++;
    if (ok) { st.correct++; award(1, btn); }
    if (st.i >= 5) { st.done = true; markPlayed(); }
    save();
    setTimeout(() => { if (screen === 'emoji') renderEmoji(); }, 1100);
  });
}

// Можно открыть игру сразу по ссылке: index.html#word
go(GAMES.some(g => '#' + g.id === location.hash) ? location.hash.slice(1) : 'home');
