'use strict';
/* Toprak Bilim Kaşifi - istemci (V1.0.0) */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const TR = { C: 'Do', D: 'Re', E: 'Mi', F: 'Fa', G: 'Sol', A: 'La', B: 'Si' };
const trNote = n => (TR[n[0]] || n) + (n.includes('#') ? '♯' : '');
const WORLD_EMOJI = { zeka: '🪐', muzik: '🎹', hafiza: '🧠', kesif: '🔭' };
const MUSIC_CATS = ['muzik_ritim', 'isitsel_hafiza'];
const actions = {};

/* ---------------------------------------------------------------- yardımcılar */
async function api(path, body, method) {
  if (window.__LOCAL_API__) return window.__LOCAL_API__(path, body, method);  // tek dosya (sunucusuz) sürüm
  const opt = { method: method || (body !== undefined ? 'POST' : 'GET'), headers: { 'Content-Type': 'application/json' } };
  const t = sessionStorage.getItem('ptoken');
  if (t) opt.headers['X-Parent-Token'] = t;
  if (body !== undefined) opt.body = JSON.stringify(body);
  let res;
  try { res = await fetch(path, opt); } catch (e) { throw new Error('Sunucuya ulaşılamıyor. Uygulama penceresi açık mı?'); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) { const e = new Error(data.error || 'Bir hata oluştu'); e.status = res.status; throw e; }
  return data;
}
function toast(msg, ms = 2600) { const t = $('#toast'); t.textContent = msg; t.classList.add('on'); clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.remove('on'), ms); }
function setScreen(html) { $('#app').innerHTML = html; window.scrollTo(0, 0); }
function modal(html) {
  return new Promise(resolve => {
    const root = $('#modal-root');
    root.innerHTML = '<div class="ov"><div class="box">' + html + '</div></div>';
    const close = v => { root.innerHTML = ''; resolve(v); };
    root.firstChild.addEventListener('click', e => {
      const b = e.target.closest('[data-m]');
      if (b) { modal.fields = Object.fromEntries($$('input,textarea,select', root).filter(i => i.id).map(i => [i.id, i.value])); close(b.dataset.m); }
      else if (e.target === root.firstChild) close(null);
    });
    modal.close = close;
    const f = $('input,textarea', root); if (f) setTimeout(() => f.focus(), 50);
  });
}
function stars() {
  const sky = $('#sky');
  for (let i = 0; i < 60; i++) {
    const s = document.createElement('i'), z = 2 + Math.random() * 4;
    s.style.cssText = `left:${Math.random() * 100}%;top:${Math.random() * 100}%;width:${z}px;height:${z}px;animation-delay:${Math.random() * 3}s;animation-duration:${2 + Math.random() * 3}s`;
    sky.appendChild(s);
  }
}
function confetti(n = 40) {
  const em = ['⭐', '🌟', '✨', '🎉', '🎈', '💫'];
  for (let i = 0; i < n; i++) {
    const c = document.createElement('div'); c.className = 'confetti'; c.textContent = em[i % em.length];
    c.style.left = Math.random() * 100 + 'vw'; c.style.animationDuration = 2 + Math.random() * 2.5 + 's'; c.style.animationDelay = Math.random() * .8 + 's';
    document.body.appendChild(c); setTimeout(() => c.remove(), 5500);
  }
}
function floatStar(x, y, ch = '⭐') {
  const s = document.createElement('div'); s.className = 'floatstar'; s.textContent = ch; s.style.left = x + 'px'; s.style.top = y + 'px';
  document.body.appendChild(s); setTimeout(() => s.remove(), 1300);
}
const pick = a => a[Math.floor(Math.random() * a.length)];
const OK_MSG = ['Harika! 🌟', 'Süpersin! 🎉', 'Çok güzel! ⭐', 'Muhteşem kaşif! 🚀', 'Aferin Toprak! 👏', 'Bildin! 🎈'];
const TRY_MSG = ['Güzel deneme! Bir kez daha bakalım 🤔', 'Neredeyse! Tekrar dene 💪', 'Dikkatle bir daha düşün 🧐'];
const NO_MSG = ['Sorun değil, birlikte öğrenelim! 💡', 'Yanlışlar bizi güçlendirir! 💪', 'Şimdi doğrusunu öğrendin, harika! 🌈'];
function pctColor(p) { return p >= 75 ? 'g' : (p >= 50 ? '' : 'o'); }
function shortDate(d) { const [y, m, dd] = d.split('-'); return dd + '.' + m; }

/* ---------------------------------------------------------------- ses motoru */
const Snd = {
  ctx: null, token: 0,
  init() {
    if (!this.ctx) { const C = window.AudioContext || window.webkitAudioContext; if (!C) return false; this.ctx = new C(); }
    if (this.ctx.state === 'suspended') this.ctx.resume();
    return true;
  },
  freq(n) {
    const m = /^([A-G])(#?)(\d)$/.exec(n); if (!m) return 440;
    const s = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 }[m[1]] + (m[2] ? 1 : 0);
    return 440 * Math.pow(2, (12 * (+m[3] + 1) + s - 69) / 12);
  },
  tone(n, when, dur, vol = .32) {
    if (!this.init()) return;
    const c = this.ctx, f = this.freq(n), g = c.createGain(), o1 = c.createOscillator(), o2 = c.createOscillator(), g2 = c.createGain();
    o1.type = 'triangle'; o1.frequency.value = f; o2.type = 'sine'; o2.frequency.value = f * 2; g2.gain.value = .25;
    const end = when + Math.max(dur, .25) + .25;
    g.gain.setValueAtTime(0.0001, when); g.gain.exponentialRampToValueAtTime(vol, when + .015);
    g.gain.exponentialRampToValueAtTime(vol * .45, when + Math.min(dur, .5)); g.gain.exponentialRampToValueAtTime(0.0001, end);
    o1.connect(g); o2.connect(g2); g2.connect(g); g.connect(c.destination);
    o1.start(when); o2.start(when); o1.stop(end + .05); o2.stop(end + .05);
  },
  tick(when, vol = .5) {
    if (!this.init()) return;
    const c = this.ctx, o = c.createOscillator(), g = c.createGain();
    o.type = 'square'; o.frequency.setValueAtTime(900, when); o.frequency.exponentialRampToValueAtTime(420, when + .08);
    g.gain.setValueAtTime(vol * .5, when); g.gain.exponentialRampToValueAtTime(0.0001, when + .12);
    o.connect(g); g.connect(c.destination); o.start(when); o.stop(when + .15);
  },
  stop() { this.token++; },
  async melody(notes, dur) {
    this.init(); const my = this.token, t0 = this.ctx.currentTime + .08;
    notes.forEach((n, i) => this.tone(n, t0 + i * dur, dur * .95));
    await sleep((notes.length * dur + .4) * 1000); return my === this.token;
  },
  async rhythm(beats, beat = .55) {
    this.init(); const my = this.token, t0 = this.ctx.currentTime + .08; let t = 0;
    beats.forEach(b => { this.tick(t0 + t * beat); t += b; });
    await sleep((t * beat + .3) * 1000); return my === this.token;
  },
  async clips(list, onClip) {
    const my = this.token;
    for (let i = 0; i < list.length; i++) {
      if (my !== this.token) return false;
      onClip && onClip(i);
      const c = list[i];
      const ok = c.type === 'rhythm' ? await this.rhythm(c.beats, c.beat || .55) : await this.melody(c.notes, c.dur || .6);
      if (!ok) return false;
      if (i < list.length - 1) await sleep(700);
    }
    onClip && onClip(-1); return true;
  },
  good() { if (!this.init()) return; const t = this.ctx.currentTime + .02; ['C5', 'E5', 'G5', 'C6'].forEach((n, i) => this.tone(n, t + i * .09, .2, .22)); },
  soft() { if (!this.init()) return; const t = this.ctx.currentTime + .02; this.tone('E4', t, .18, .16); this.tone('D4', t + .14, .25, .16); },
  done() { if (!this.init()) return; const t = this.ctx.currentTime + .02; ['C5', 'E5', 'G5', 'E5', 'G5', 'C6'].forEach((n, i) => this.tone(n, t + i * .12, .25, .22)); },
};

/* ---------------------------------------------------------------- piyano klavyesi */
function buildKeyboard(root, { onKey, labels = true } = {}) {
  const whites = ['C4', 'D4', 'E4', 'F4', 'G4', 'A4', 'B4', 'C5'];
  const blacks = [['C#4', 0], ['D#4', 1], ['F#4', 3], ['G#4', 4], ['A#4', 5]];
  root.innerHTML = whites.map(n => `<div class="wk" data-n="${n}">${labels ? trNote(n) : ''}</div>`).join('') +
    blacks.map(([n, i]) => `<div class="bk" data-n="${n}" style="left:${(i + 1) * 12.5 - 3.7}%"></div>`).join('');
  root.addEventListener('pointerdown', e => {
    const k = e.target.closest('[data-n]'); if (!k) return; e.preventDefault();
    Snd.init(); const n = k.dataset.n; Snd.tone(n, Snd.ctx.currentTime + .01, .9);
    k.classList.add('down'); setTimeout(() => k.classList.remove('down'), 200);
    onKey && onKey(n, k);
  });
  return {
    mark(n, cls) { $$('.wk', root).forEach(k => k.classList.remove('sel')); const k = $(`[data-n="${n}"]`, root); if (k) k.classList.add(cls); },
    clear() { $$('.wk', root).forEach(k => k.classList.remove('sel', 'right')); },
  };
}

/* ---------------------------------------------------------------- ana ekran */
async function showHome() {
  Snd.stop(); Q = null; $$('.confetti').forEach(e => e.remove());
  let h;
  try { h = await api('/api/home'); } catch (e) { setScreen(`<div class="card center"><h2>😕 ${esc(e.message)}</h2><button class="btn" data-act="home">Tekrar dene</button></div>`); return; }
  const hr = new Date().getHours();
  const greet = hr < 11 ? 'Günaydın' : (hr < 18 ? 'Merhaba' : 'İyi akşamlar');
  const sub = h.sessions_done === 0 ? 'Hadi ilk maceramıza çıkalım!' : (h.today_minutes >= h.goal_minutes ? 'Bugünkü hedefi tamamladın! Muhteşemsin!' : 'Bugün hangi gezegeni keşfedelim?');
  const pct = Math.min(100, Math.round(100 * h.today_minutes / h.goal_minutes));
  setScreen(`
    <div class="topbar"><div class="pill">⭐ ${h.stars}</div><button class="linkbtn" data-act="rewards">🏅 Rozetlerim</button></div>
    <div class="hero"><div class="mascot">🦊</div><div class="bubble">${greet} Toprak! ${sub}</div></div>
    <div class="goal">⏱️ Bugün: <b>${Math.round(h.today_minutes)}</b> / ${h.goal_minutes} dakika
      <div class="meter"><i style="width:${pct}%"></i></div></div>
    <button class="btn green bigplay" data-act="start-daily">🚀 Günlük Macera <small style="font-size:20px">(15 görev)</small></button>
    <div class="planets">${h.worlds.map(w => `
      <button class="planet p-${w.id}" data-act="start-world" data-world="${w.id}">
        <span class="pe">${w.emoji}</span><b>${esc(w.name)}</b><small>${esc(w.desc)}</small>
        <div class="pp"><i style="width:${w.pct || 0}%"></i></div></button>`).join('')}</div>
    <div class="foot"><span>Sürüm ${esc(h.version)}</span><button class="linkbtn" data-act="parent">👪 Ebeveyn</button></div>`);
}
actions.home = showHome;
actions.rewards = async () => {
  const h = await api('/api/home');
  setScreen(`<div class="topbar"><button class="linkbtn" data-act="home">⬅️ Geri</button><div class="pill">⭐ ${h.stars}</div></div>
    <div class="card"><h2>🏅 Rozetlerim</h2><p class="note">Görevleri tamamladıkça yeni rozetler kazanırsın!</p>
    <div class="badges" style="color:var(--ink)">${h.badges.map(b => `<div class="badge ${b.earned ? 'on' : ''}" style="color:var(--ink);width:110px"><span>${b.emoji}</span>${esc(b.name)}</div>`).join('')}</div></div>`);
};

/* ---------------------------------------------------------------- test akışı */
let Q = null;
async function startSession(mode, world) {
  Snd.init(); $$('.confetti').forEach(e => e.remove());
  try {
    const r = await api('/api/sessions', { mode, world });
    Q = { sid: r.session_id, qs: r.questions, i: 0, stars: 0, answered: 0 };
    showQuestion();
  } catch (e) { toast(e.message); }
}
actions['start-daily'] = () => startSession('daily');
actions['start-world'] = b => startSession('world', b.dataset.world);

actions['quit'] = async () => {
  const v = await modal(`<h2>🚪 Görevden çıkalım mı?</h2><p>Şimdiye kadar verdiğin cevaplar kaydedilir.</p>
    <div class="row"><button class="btn green" data-m="stay">Devam et</button><button class="btn gray" data-m="quit">Çık</button></div>`);
  if (v === 'quit') {
    Snd.stop();
    if (Q && Q.answered > 0) await finishSession();
    else { try { await api(`/api/sessions/${Q.sid}/abandon`, {}); } catch (e) { } showHome(); }  // boş oturum kaydı bırakma
  }
};

function questionHtml(q) {
  const t = q.qtype, audio = q.media && q.media.audio;
  let h = `<div class="chip">${WORLD_EMOJI[q.world] || '⭐'} ${esc(q.category_name)}</div>`;
  h += `<div class="qtext">${esc(q.text)}</div>`;
  if (q.visual) h += `<div class="visual">${esc(q.visual)}</div>`;
  if (audio) h += `<div class="audiobar"><button class="btn blue speaker" data-act="listen">🔊 Dinle</button>
      ${audio.clips.length > 1 ? '<div class="clipdots">' + audio.clips.map((_, i) => `<span data-clip="${i}">${['1️⃣', '2️⃣', '3️⃣'][i]}</span>`).join('') + '</div>' : ''}</div>`;
  if (t === 'mcq') {
    const emoji = q.options.every(o => [...o].length <= 4 && /[^\u0000-\u007f]/.test(o) && !/[A-Za-zÇĞİÖŞÜçğıöşü0-9]/.test(o));
    h += `<div class="opts">${q.options.map(o => `<button class="opt ${emoji ? 'emoji' : ''}" data-act="opt" data-val="${esc(o)}">${esc(o)}</button>`).join('')}</div>`;
  } else if (t === 'find_note') {
    h += `<div class="hint">Klavyeye dokun, sesi dinle. Doğru tuşu seçince <b>Cevapla</b>'ya bas. 🎹</div><div class="kb" id="kb"></div>
      <div class="center"><button class="btn green" id="send" data-act="send-note" disabled>✅ Cevapla</button></div>`;
  } else if (t === 'melody_repeat') {
    h += `<div class="hint">Melodiyi dinle, sonra notaları aynı sırayla bas! 🎹</div><div class="entered" id="entered"></div><div class="kb" id="kb"></div>
      <div class="row" style="justify-content:center"><button class="btn gray small" data-act="seq-clear">↺ Baştan</button><button class="btn green" id="send" data-act="send-seq" disabled>✅ Cevapla</button></div>`;
  } else if (t === 'rhythm_echo') {
    h += `<div class="hint">Ritmi dinle, sonra davula aynı ritimle dokun! 🥁</div><div class="pad" id="pad">🥁 Dokun!</div><div class="dots" id="dots"></div>
      <div class="row" style="justify-content:center"><button class="btn gray small" data-act="tap-clear">↺ Baştan</button><button class="btn green" id="send" data-act="send-taps" disabled>✅ Bitti</button></div>`;
  } else if (t === 'parent_task') {
    h += `<div class="hint">👪 Bu görevde cevabını yüksek sesle söylersin ya da yaparsın. Sonra ebeveynin değerlendirir.</div>
      ${q.media && q.media.keyboard ? '<div class="kb" id="kb"></div>' : ''}
      <div class="center"><button class="btn green" data-act="parent-answer">🗣️ Cevabımı söyledim!</button>
      <p><button class="btn gray small" data-act="parent-later">⏳ Sonra değerlendirilsin</button></p></div>`;
  }
  if (t !== 'parent_task' && MUSIC_CATS.includes(q.category)) h += `<div class="assist"><button data-act="parent-answer">👪 Ebeveyn cevabı gir (sözlü cevap)</button></div>`;
  return h;
}

async function showQuestion() {
  Snd.stop();
  const q = Q.qs[Q.i], n = Q.qs.length;
  Q.cur = { q, done: false, busy: false, t0: Date.now(), taps: [], seq: [], sel: null, kb: null, id: Math.random() };
  setScreen(`
    <div class="qtop"><button class="xbtn" data-act="quit" aria-label="Çık">✖</button>
      <div class="prog"><small>Soru ${Q.i + 1} / ${n}</small><div class="meter"><i style="width:${Math.round(100 * Q.i / n)}%"></i></div></div>
      <div class="pill" id="sc">⭐ ${Q.stars}</div></div>
    <div class="card qcard" id="qcard"></div><div id="fb"></div>`);
  const card = $('#qcard'), me = Q.cur.id;
  if (q.media && q.media.memory) {
    card.innerHTML = `<div class="chip">${WORLD_EMOJI[q.world]} ${esc(q.category_name)}</div><div class="memzone" id="mem"></div>`;
    await runMemory(q, me);
    if (!Q || Q.cur.id !== me) return;
  }
  card.innerHTML = questionHtml(q);
  setupInteraction(q);
  Q.cur.t0 = Date.now();
  if (q.media && q.media.audio) setTimeout(() => { if (Q && Q.cur.id === me && !Q.cur.done) actions.listen(); }, 350);
}

async function runMemory(q, me) {
  const m = q.media.memory, items = m.items.split(' '), z = $('#mem');
  const alive = () => Q && Q.cur.id === me;
  z.innerHTML = '<div class="hint" style="font-size:24px">Dikkatle bak ve hatırla! 👀</div><div id="mshow"></div>';
  await sleep(700); if (!alive()) return;
  const show = $('#mshow');
  if (q.subskill === 'sirali_hafiza') {
    for (const it of items) { if (!alive()) return; show.innerHTML = `<div class="one">${esc(it)}</div>`; await sleep(1200); if (!alive()) return; show.innerHTML = '<div class="one">&nbsp;</div>'; await sleep(250); }
  } else {
    show.innerHTML = `<div class="big">${items.map(esc).join(' ')}</div><div class="count"><i id="cd"></i></div>`;
    const cd = $('#cd'); cd.style.transitionDuration = m.seconds + 's'; requestAnimationFrame(() => requestAnimationFrame(() => { cd.style.width = '0%'; }));
    await sleep(m.seconds * 1000);
  }
  if (!alive()) return;
  z.innerHTML = '<div class="hint" style="font-size:30px">Şimdi hatırla! 🤔</div>'; await sleep(900);
}

function setupInteraction(q) {
  const c = Q.cur, kbEl = $('#kb');
  if (q.qtype === 'find_note') {
    c.kb = buildKeyboard(kbEl, { onKey: n => { if (n.includes('#')) { toast('Beyaz tuşlara bas 🎹', 1400); return; } if (c.done) return; c.sel = n; c.kb.mark(n, 'sel'); $('#send').disabled = false; } });
  } else if (q.qtype === 'melody_repeat') {
    const len = (q.media.keyboard && q.media.keyboard.length) || 4;
    c.kb = buildKeyboard(kbEl, { onKey: n => {
      if (n.includes('#')) { toast('Beyaz tuşlara bas 🎹', 1400); return; }
      if (c.done || c.seq.length >= len) return; c.seq.push(n);
      $('#entered').innerHTML = c.seq.map(x => `<b>${trNote(x)}</b>`).join(''); $('#send').disabled = c.seq.length < len;
    } });
  } else if (q.qtype === 'rhythm_echo') {
    const pad = $('#pad');
    pad.addEventListener('pointerdown', e => {
      e.preventDefault(); if (c.done || c.listening) return; Snd.init(); Snd.tick(Snd.ctx.currentTime + .005, .9);
      c.taps.push(performance.now()); pad.classList.add('hit'); setTimeout(() => pad.classList.remove('hit'), 90);
      $('#dots').textContent = '●'.repeat(c.taps.length); $('#send').disabled = c.taps.length < 3;
    });
  } else if (q.qtype === 'parent_task' && kbEl) { buildKeyboard(kbEl, {}); }
}

actions.listen = async b => {
  const q = Q && Q.cur && Q.cur.q; if (!q || !q.media.audio) return;
  Snd.init(); Snd.stop();
  const btn = $('[data-act="listen"]'), c = Q.cur; if (btn) btn.disabled = true;
  c.listening = true;  // dinlerken davula dokunuşlar sayılmaz
  await Snd.clips(q.media.audio.clips, i => $$('[data-clip]').forEach(s => s.classList.toggle('on', +s.dataset.clip === i)));
  c.listening = false;
  if (q.qtype === 'rhythm_echo' && !c.done && $('#dots')) { c.taps = []; $('#dots').textContent = ''; $('#send').disabled = true; }
  if (btn) btn.disabled = false;
};
actions.opt = b => submit(b.dataset.val, b);
actions['send-note'] = () => submit(Q.cur.sel);
actions['send-seq'] = () => submit(Q.cur.seq.slice());
actions['seq-clear'] = () => { Q.cur.seq = []; $('#entered').innerHTML = ''; $('#send').disabled = true; };
actions['tap-clear'] = () => { Q.cur.taps = []; $('#dots').textContent = ''; $('#send').disabled = true; };
actions['send-taps'] = () => submit(Q.cur.taps.map(t => Math.round(t - Q.cur.taps[0])));

/* parola modali: giriş değerini kapanmadan okuyabilmek için özel akış */
function askPassword(setup) {
  return new Promise(resolve => {
    const root = $('#modal-root');
    root.innerHTML = `<div class="ov"><div class="box"><h2>${setup ? '👪 Ebeveyn parolası belirleyin' : '👪 Ebeveyn girişi'}</h2>
      ${setup ? '<p class="note">İlk kullanım: parolayı çocuğunuz görmeden belirleyin (en az 4 karakter). Ayarlardan değiştirebilirsiniz.</p>' : ''}
      <div class="field"><label>${setup ? 'Yeni parola' : 'Parola'}</label><input type="password" id="pw" autocomplete="off"></div>
      <div class="err" id="perr"></div>
      <div class="row"><button class="btn green small" id="pok">Tamam</button><button class="btn gray small" id="pno">Vazgeç</button></div></div></div>`;
    const input = $('#pw'); input.focus();
    const done = v => { root.innerHTML = ''; resolve(v); };
    const go = async () => {
      try {
        const r = await api(setup ? '/api/parent/setup' : '/api/parent/login', { password: input.value });
        sessionStorage.setItem('ptoken', r.token); done(true);
      } catch (e) { $('#perr').textContent = e.message; }
    };
    $('#pok').onclick = go; $('#pno').onclick = () => done(false);
    input.addEventListener('keydown', e => { if (e.key === 'Enter') go(); });
  });
}
async function unlockParent(allowSetup = true) {
  try {
    const s = await api('/api/parent/status'); if (s.logged_in) return true;
    if (!s.password_set && !allowSetup) { await modal(`<h2>👪 Parola gerekli</h2><p>Ebeveyn parolası henüz belirlenmemiş. Ana ekrandaki <b>👪 Ebeveyn</b> düğmesinden parolayı belirleyin; sonra bu özellik çalışır.</p><button class="btn gray small" data-m="ok">Tamam</button>`); return false; }
    return await askPassword(!s.password_set);
  } catch (e) { toast(e.message); return false; }
}
actions['parent-later'] = () => submit(null);  // parolasız: ebeveyn sonra panelden değerlendirir

actions['parent-answer'] = async () => {
  const c = Q.cur; if (c.done || c.busy) return;
  if (!(await unlockParent(false))) return;
  const q = c.q;
  const v = await modal(`<h2>👪 Ebeveyn değerlendirmesi</h2>
    <p class="note">Toprak'ın sözlü cevabını yazın ve değerlendirin. Cevap test kaydına eklenir.</p>
    ${q.qtype === 'parent_task' ? '' : `<p class="note">Soru: ${esc(q.text)}</p>`}
    <div class="field"><label>Toprak'ın cevabı (isteğe bağlı)</label><textarea id="ptxt" rows="2"></textarea></div>
    <div class="row"><button class="btn green small" data-m="correct">✅ Doğru</button><button class="btn red small" data-m="wrong">❌ Yanlış</button></div>
    <div class="row" style="margin-top:12px"><button class="btn gray small" data-m="pending">⏳ Sonra değerlendireceğim</button><button class="btn gray small" data-m="cancel">Vazgeç</button></div>`
  );
  if (['correct', 'wrong', 'pending'].includes(v)) await submit(null, null, { text: (modal.fields || {}).ptxt || '', verdict: v });
};

async function submit(answer, btn, parent) {
  const c = Q && Q.cur; if (!c || c.done || c.busy) return; c.busy = true;
  Snd.stop();
  const ms = Date.now() - c.t0, q = c.q;
  let res;
  try { res = await api(`/api/sessions/${Q.sid}/answer`, { question_id: q.id, answer, time_ms: ms, parent }); }
  catch (e) { c.busy = false; if (e.status === 401) { sessionStorage.removeItem('ptoken'); } toast(e.message); return; }
  c.busy = false;
  if (res.retry) {
    Snd.soft(); const fb = $('#fb');
    if (btn) { btn.classList.add('soft'); btn.disabled = true; }
    if (q.qtype === 'find_note') { c.kb.clear(); c.sel = null; $('#send').disabled = true; }
    if (q.qtype === 'melody_repeat') { c.seq = []; $('#entered').innerHTML = ''; $('#send').disabled = true; }
    if (q.qtype === 'rhythm_echo') { c.taps = []; $('#dots').textContent = ''; $('#send').disabled = true; }
    fb.innerHTML = `<div class="feedback neutral"><h3>${pick(TRY_MSG)}</h3><p>Bir tane daha şansın var.</p></div>`;
    c.t0 = Date.now(); return;
  }
  c.done = true; Q.answered++;
  let earned = 0, cls = 'neutral', title, extra = '';
  if (parent) {
    title = res.status === 'pending_parent' ? 'Teşekkürler! Ebeveynin sonra değerlendirecek ⏳' : (res.correct ? pick(OK_MSG) : pick(NO_MSG));
    cls = res.status === 'pending_parent' ? 'neutral' : (res.correct ? 'ok' : 'no'); if (res.correct) earned = 2;
  } else if (res.correct) { cls = 'ok'; title = pick(OK_MSG); earned = res.first_try ? 2 : 1; }
  else { cls = 'no'; title = pick(NO_MSG); }
  if (cls === 'ok') { Snd.good(); const r = (btn || $('#qcard')).getBoundingClientRect(); floatStar(r.left + r.width / 2 - 20, r.top); if (earned === 2) setTimeout(() => floatStar(r.left + r.width / 2 + 30, r.top + 10, '🌟'), 150); }
  else Snd.soft();
  Q.stars += earned; $('#sc').textContent = '⭐ ' + Q.stars;
  // doğru seçeneği işaretle
  $$('.opt').forEach(o => { o.disabled = true; if (o.dataset.val === res.correct_answer) o.classList.add('right'); else if (cls !== 'ok' || o !== btn) o.classList.add('dim'); });
  if (q.qtype === 'find_note' && res.correct_answer) { c.kb.clear(); $(`[data-n="${res.correct_answer}"]`, $('#kb')).classList.add('right'); extra = `<p>Doğru nota: <b>${trNote(res.correct_answer)}</b> 🎹</p>`; }
  if (q.qtype === 'melody_repeat' && !res.correct) extra = `<p>Doğru melodi: <b>${res.correct_answer.split(',').map(trNote).join(' – ')}</b></p>`;
  if (q.qtype === 'rhythm_echo' && !res.correct) extra = `<p>Ritmi tekrar dinlemek için 🔊 tuşuna basabilirsin; sonraki sefere daha kolay gelecek!</p>`;
  if (!res.correct && q.qtype === 'mcq' && res.correct_answer) extra = `<p>Doğru cevap: <b>${esc(res.correct_answer)}</b></p>`;
  if (res.correct === true && !res.first_try && !parent) extra += '<p>İkinci denemede buldun, pes etmedin! 💪</p>';
  const last = Q.i === Q.qs.length - 1;
  c.nextAt = Date.now() + 500;  // hızlı çift dokunmada yanlışlıkla atlamayı önler
  $('#fb').innerHTML = `<div class="feedback ${cls}"><h3>${title}</h3>${extra}${res.explanation ? `<p>💡 ${esc(res.explanation)}</p>` : ''}
    <div class="center" style="margin-top:12px"><button class="btn ${last ? 'green' : 'blue'}" data-act="next">${last ? '🏁 Bitir' : 'Devam ➡️'}</button></div></div>`;
  $('#fb').scrollIntoView({ behavior: 'smooth', block: 'center' });
}
actions.next = async () => { if (Date.now() < (Q.cur.nextAt || 0)) return; if (Q.i >= Q.qs.length - 1) await finishSession(); else { Q.i++; showQuestion(); } };

/* ---------------------------------------------------------------- sonuç ekranı */
function lineChart(pts, { w = 560, h = 210, ymax = 100 } = {}) {
  if (!pts.length) return '<p class="note">Henüz veri yok.</p>';
  const L = 38, R = 14, T = 14, B = 34, iw = w - L - R, ih = h - T - B;
  const x = i => L + (pts.length === 1 ? iw / 2 : iw * i / (pts.length - 1)), y = v => T + ih * (1 - v / ymax);
  let s = `<svg class="chart" viewBox="0 0 ${w} ${h}">`;
  [0, 50, 100].forEach(g => { s += `<line x1="${L}" x2="${w - R}" y1="${y(g)}" y2="${y(g)}" stroke="#e6e1fb"/><text x="${L - 6}" y="${y(g) + 5}" font-size="13" text-anchor="end" fill="#6c6694">${g}</text>`; });
  s += `<polyline fill="none" stroke="#7b5cff" stroke-width="4" stroke-linejoin="round" points="${pts.map((p, i) => x(i) + ',' + y(p.value)).join(' ')}"/>`;
  pts.forEach((p, i) => { s += `<circle cx="${x(i)}" cy="${y(p.value)}" r="6" fill="#ffd23f" stroke="#7b5cff" stroke-width="3"/><text x="${x(i)}" y="${y(p.value) - 11}" font-size="13" text-anchor="middle" font-weight="700" fill="#2a2350">${Math.round(p.value)}</text>`;
    if (pts.length <= 10 || i % 2 === 0) s += `<text x="${x(i)}" y="${h - 10}" font-size="12" text-anchor="middle" fill="#6c6694">${esc(p.label)}</text>`; });
  return s + '</svg>';
}
function fmtGiven(it) {
  if (it.qtype === 'parent_task' || it.given === '(ebeveyn)') return it.parent_text ? 'Söylediği: ' + esc(it.parent_text) : '';
  if (!it.given) return '';
  if (it.qtype === 'melody_repeat') try { return 'Çaldığın: ' + JSON.parse(it.given).map(x => esc(trNote(String(x)))).join(' – '); } catch (e) { }
  if (it.qtype === 'find_note') return 'Seçtiğin: ' + esc(trNote(String(it.given)));
  if (it.qtype === 'rhythm_echo') return 'Ritim denemen kaydedildi.';
  return 'Senin cevabın: ' + esc(it.given);
}
function fmtCorrect(it) {
  if (!it.correct_answer) return '';
  if (it.qtype === 'find_note') return esc(trNote(it.correct_answer));
  if (it.qtype === 'melody_repeat') return it.correct_answer.split(',').map(x => esc(trNote(x))).join(' – ');
  if (it.qtype === 'rhythm_echo') return '';
  return esc(it.correct_answer);
}
async function finishSession() {
  try { const r = await api(`/api/sessions/${Q.sid}/finish`, {}); showResult(r); }
  catch (e) { toast(e.message); showHome(); }
}
function showResult(r) {
  const s = r.session, pct = s.pct, graded = s.correct + s.wrong;
  const msg = pct === null ? 'Görevi tamamladın, harikasın!' : pct >= 80 ? 'Muhteşem kaşif! 🚀' : pct >= 50 ? 'Çok güzel gidiyorsun! 🌈' : 'Yanlışlardan öğrenmek bir süper güçtür! 💪';
  const circ = 2 * Math.PI * 80, off = pct === null ? circ : circ * (1 - pct / 100);
  const cmp = r.comparison; let cmpTxt = 'Bu ilk testin! Sonraki testlerde gelişimini göreceğiz. 🌱';
  if (cmp.last_pct !== null && pct !== null) {
    const d = cmp.diff_last; cmpTxt = `Önceki test: %${Math.round(cmp.last_pct)} · Önceki ortalama: %${Math.round(cmp.avg_pct)}<br>` + (d > 0 ? `📈 Önceki testten <b>${Math.round(d)}</b> puan daha iyi!` : d < 0 ? `Önceki testten ${Math.abs(Math.round(d))} puan farkla; her gün biraz daha gelişiyoruz. 🌟` : 'Önceki testle aynı seviyedesin, istikrarlı! 👍');
  }
  setScreen(`
    <div class="hero"><div class="mascot">🦊</div><div class="bubble">${msg}</div></div>
    <div class="card center">
      <h2>🏁 Görev Tamamlandı!</h2>
      <div class="ring"><svg width="190" height="190" viewBox="0 0 190 190"><circle cx="95" cy="95" r="80" fill="none" stroke="#ece8ff" stroke-width="16"/>
        <circle cx="95" cy="95" r="80" fill="none" stroke="url(#gr)" stroke-width="16" stroke-linecap="round" stroke-dasharray="${circ}" stroke-dashoffset="${off}"/>
        <defs><linearGradient id="gr"><stop offset="0" stop-color="#ffd23f"/><stop offset="1" stop-color="#2ec27e"/></linearGradient></defs></svg>
        <div class="t">${pct === null ? '—' : '%' + Math.round(pct)}<small>başarı</small></div></div>
      <div class="stats">
        <div class="stat"><b>${s.total}</b><small>Toplam soru</small></div><div class="stat"><b style="color:#1b8c59">${s.correct}</b><small>Doğru</small></div>
        <div class="stat"><b style="color:#c46b00">${s.wrong}</b><small>Yanlış</small></div><div class="stat"><b>⭐ ${s.stars}</b><small>Kazanılan yıldız</small></div></div>
      ${s.pending ? `<p class="note">⏳ ${s.pending} ses/yaratıcılık görevi ebeveyn değerlendirmesi bekliyor (başarı yüzdesine dahil değil).</p>` : ''}
      ${s.skipped ? `<p class="note">${s.skipped} soru cevaplanmadı.</p>` : ''}
    </div>
    ${r.new_badges.length ? `<div class="card center" style="margin-top:16px"><h2>🎉 Yeni rozet!</h2><div class="badges" style="justify-content:center">${r.new_badges.map(b => `<div class="badge on" style="color:var(--ink);width:120px"><span>${b.emoji}</span>${esc(b.name)}</div>`).join('')}</div></div>` : ''}
    <div class="card" style="margin-top:16px"><h2>📊 Alanlara göre</h2>${r.categories.map(c => `<div class="cat"><div class="l"><span>${esc(c.name)}</span><span>${c.total ? c.correct + '/' + c.total : '⏳'}</span></div>
      <div class="bar ${c.pct === null ? '' : pctColor(c.pct)}"><i style="width:${c.pct || 0}%"></i></div></div>`).join('')}</div>
    <div class="card" style="margin-top:16px"><h2>📈 Gelişimim</h2><p>${cmpTxt}</p>${lineChart(r.history.map(h => ({ label: shortDate(h.date), value: h.pct })))}</div>
    ${r.wrong.length ? `<div class="card" style="margin-top:16px"><h2>💡 Birlikte öğrenelim</h2><p class="note">Bunlar üzerinde biraz daha düşünelim; her biri yeni bir şey öğretti!</p>
      ${r.wrong.map(w => `<div class="wrongitem"><b>${esc(w.text)}</b>${w.visual ? `<div class="v">${esc(w.visual)}</div>` : ''}
        <p>${fmtGiven(w)}</p>${fmtCorrect(w) ? `<p>✅ Doğru cevap: <b>${fmtCorrect(w)}</b></p>` : ''}<p>💡 ${esc(w.explanation)}</p></div>`).join('')}</div>` : ''}
    <div class="center" style="margin:22px 0"><button class="btn green" data-act="home">🏠 Ana ekrana dön</button></div>`);
  Snd.done(); if (pct === null || pct >= 60) confetti(pct >= 80 ? 60 : 30);
}

/* ---------------------------------------------------------------- ebeveyn paneli */
let PTAB = 'ozet';
actions.parent = async () => {
  if (!(await unlockParent())) return;
  PTAB = 'ozet'; renderParent();
};
const TABS = [['ozet', '📊 Özet'], ['testler', '📝 Testler'], ['sorular', '❓ Sorular'], ['degerlendirme', '🗣️ Değerlendirme'], ['ayarlar', '⚙️ Ayarlar']];
async function renderParent() {
  let pend = 0;
  try { pend = (await api('/api/parent/pending')).length; } catch (e) { if (e.status === 401) { sessionStorage.removeItem('ptoken'); return showHome(); } }
  setScreen(`<div class="topbar"><button class="linkbtn" data-act="home">⬅️ Çocuk ekranı</button><div class="pill">👪 Ebeveyn paneli</div></div>
    <div class="ptabs">${TABS.map(([id, n]) => `<button class="tab ${PTAB === id ? 'on' : ''}" data-act="ptab" data-tab="${id}">${n}${id === 'degerlendirme' && pend ? `<i>${pend}</i>` : ''}</button>`).join('')}</div><div id="pbody"><div class="loading">…</div></div>`);
  const fn = { ozet: pOzet, testler: pTestler, sorular: pSorular, degerlendirme: pDegerlendirme, ayarlar: pAyarlar }[PTAB];
  try { await fn($('#pbody')); } catch (e) { $('#pbody').innerHTML = `<div class="pcard err">${esc(e.message)}</div>`; }
}
actions.ptab = b => { PTAB = b.dataset.tab; renderParent(); };
const QT = { mcq: 'Çoktan seçmeli', find_note: 'Nota bulma', melody_repeat: 'Melodi tekrarı', rhythm_echo: 'Ritim tekrarı', parent_task: 'Ebeveyn görevi' };

async function pOzet(el) {
  const r = await api('/api/parent/report'), o = r.overview;
  const n = (v, suf = '') => v === null || v === undefined ? '—' : (suf === '%' ? '%' + Math.round(v) : v + suf);
  const days = r.daily, maxm = Math.max(30, ...days.map(d => d.minutes));
  const tips = [];
  if (r.strong.length) tips.push(`💪 <b>Güçlü alanlar:</b> ${r.strong.map(c => `${esc(c.name)} (%${Math.round(c.pct)})`).join(', ')}`);
  if (r.weak.length) tips.push(`🌱 <b>Geliştirilecek alanlar:</b> ${r.weak.map(c => `${esc(c.name)} (%${Math.round(c.pct)})`).join(', ')}`);
  if (!r.strong.length && !r.weak.length) tips.push('Güçlü/zayıf alan analizi için her alanda en az 3 cevap gerekir. Birkaç test sonra burada görünecek.');
  el.innerHTML = `
    <div class="pcard"><h3>Genel durum</h3><div class="kpis">
      <div class="kpi"><b>${o.sessions}</b><small>Tamamlanan test</small></div><div class="kpi"><b>${n(o.avg_pct, '%')}</b><small>Ortalama başarı</small></div>
      <div class="kpi"><b>${n(o.last_pct, '%')}</b><small>Son test</small></div><div class="kpi"><b>${n(o.best_pct, '%')}</b><small>En iyi test</small></div>
      <div class="kpi"><b>${o.answered}</b><small>Cevaplanan soru</small></div><div class="kpi"><b>${Math.round(o.total_minutes)}</b><small>Toplam dakika</small></div>
      <div class="kpi"><b>${o.pending}</b><small>Bekleyen ebeveyn değerlendirmesi</small></div></div></div>
    <div class="pcard"><h3>Güçlü ve gelişime açık alanlar</h3>${tips.map(t => `<p>${t}</p>`).join('')}</div>
    <div class="pcard"><h3>Kategori bazında performans</h3><table><tr><th>Alan</th><th>Başarı</th><th>Seviye (1–5)</th><th>Cevap</th><th>Ort. süre</th><th>2. deneme</th></tr>
      ${r.categories.map(c => `<tr><td>${esc(c.name)}</td><td style="min-width:130px">${c.pct === null ? '—' : `%${Math.round(c.pct)}<div class="bar ${pctColor(c.pct)}"><i style="width:${c.pct}%"></i></div>`}</td>
      <td>${(c.level || 1.5).toFixed(1)}</td><td>${c.correct}/${c.answered}</td><td>${c.avg_time_s} sn</td><td>${c.retried ? c.fixed_on_retry + '/' + c.retried + ' düzeltti' : '—'}</td></tr>`).join('')}</table></div>
    <div class="pcard"><h3>Soru türüne göre</h3>${r.types.length ? `<table><tr><th>Tür</th><th>Başarı</th><th>Cevap</th><th>Ort. süre</th></tr>${r.types.map(t => `<tr><td>${QT[t.qtype] || t.qtype}</td><td>%${Math.round(t.pct)}</td><td>${t.answered}</td><td>${t.avg_time_s} sn</td></tr>`).join('')}</table>` : '<p class="note">Henüz veri yok.</p>'}</div>
    ${r.subskills.length ? `<div class="pcard"><h3>Alt becerilere göre (en az 3 cevap)</h3><table><tr><th>Alt beceri</th><th>Alan</th><th>Başarı</th><th>Cevap</th></tr>${r.subskills.map(s => `<tr><td>${esc(s.subskill)}</td><td>${esc(s.name)}</td><td><span class="tag ${s.pct >= 75 ? 'g' : s.pct >= 50 ? 'b' : 'o'}">%${Math.round(s.pct)}</span></td><td>${s.answered}</td></tr>`).join('')}</table></div>` : ''}
    <div class="pcard"><h3>Gelişim grafiği (son testler)</h3>${lineChart(r.growth.map(g => ({ label: shortDate(g.date), value: g.pct })))}</div>
    <div class="pcard"><h3>Günlük kullanım (dakika, hedef 30)</h3>
      <div class="dayrow"><div class="goalline" style="bottom:${100 * 30 / maxm}%"></div>${days.map(d => `<div class="d"><span>${d.minutes}</span><i style="height:${Math.max(2, 100 * d.minutes / maxm * .8)}%"></i></div>`).join('')}</div>
      <div class="dayrow" style="height:auto;border:0;margin:0">${days.map(d => `<div class="d" style="height:auto">${shortDate(d.date)}</div>`).join('')}</div></div>
    <div class="pcard"><h3>Haftalık kullanım</h3><table><tr><th>Hafta</th><th>Toplam dakika</th><th>Aktif gün</th></tr>${r.weekly.map(w => `<tr><td>${shortDate(w.from)} – ${shortDate(w.to)}</td><td>${w.minutes}</td><td>${w.active_days}/7</td></tr>`).join('')}</table></div>`;
}

async function pTestler(el) {
  const rows = await api('/api/parent/sessions');
  el.innerHTML = `<div class="pcard"><h3>Testler</h3>${rows.length ? `<table><tr><th>#</th><th>Tarih</th><th>Tür</th><th>Doğru/Yanlış</th><th>Başarı</th><th>Süre</th><th></th></tr>
    ${rows.map(s => `<tr class="click" data-act="sess" data-id="${s.id}"><td>${s.id}</td><td>${esc(s.started_at.replace('T', ' ').slice(0, 16))}</td>
      <td>${s.mode === 'daily' ? 'Günlük' : 'Gezegen: ' + esc(s.world)}</td><td>${s.correct}/${s.wrong}${s.pending ? ' · ⏳' + s.pending : ''}</td>
      <td>${s.pct === null ? '—' : '%' + Math.round(s.pct)}</td><td>${Math.round(s.duration_s / 60)} dk</td><td>${s.finished_at ? '' : '<span class="tag o">yarım</span>'}</td></tr>`).join('')}</table>` : '<p class="note">Henüz test yok.</p>'}</div>`;
}
actions.sess = async b => {
  const r = await api('/api/parent/sessions/' + b.dataset.id), s = r.session;
  const mark = a => a.is_correct === 1 ? '<span class="tag g">✔ doğru</span>' : a.is_correct === 0 ? '<span class="tag r">✖ yanlış</span>' : a.status === 'pending_parent' ? '<span class="tag o">⏳ bekliyor</span>' : '<span class="tag b">—</span>';
  $('#pbody').innerHTML = `<div class="pcard"><button class="btn gray small" data-act="ptab" data-tab="testler">⬅️ Testler</button>
    <h3 style="margin-top:12px">Test #${s.id} · ${esc(s.started_at.replace('T', ' ').slice(0, 16))}</h3>
    <p>${s.correct} doğru · ${s.wrong} yanlış · ${s.pending} bekleyen · başarı ${s.pct === null ? '—' : '%' + Math.round(s.pct)}</p>
    <table><tr><th>#</th><th>Soru</th><th>Sonuç</th><th>Cevap</th><th>Süre</th><th>Deneme</th></tr>
    ${r.answers.map((a, i) => `<tr><td>${i + 1}</td><td>${esc(a.question_id)}<br>${esc(a.text)}</td><td>${mark(a)}</td><td>${esc(a.parent_text || a.given || '')}</td><td>${Math.round(a.time_ms / 1000)} sn</td><td>${a.attempts}</td></tr>`).join('')}</table></div>`;
};

async function pSorular(el) {
  const cats = { '': 'Tüm kategoriler', mantik_oruntu: 'Mantık ve Örüntü', gorsel_algi: 'Görsel Algı', hafiza_dikkat: 'Hafıza ve Dikkat', problem_cozme: 'Problem Çözme', muzik_ritim: 'Müzik ve Ritim', isitsel_hafiza: 'İşitsel Hafıza' };
  el.innerHTML = `<div class="pcard"><h3>Soru bazında geçmiş</h3><div class="row"><select id="qc" style="width:auto">${Object.entries(cats).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select>
    <input type="text" id="qs" placeholder="Ara…" style="width:auto;flex:1"></div><div id="qlist"></div></div>`;
  const load = async () => {
    const r = await api('/api/parent/questions?category=' + encodeURIComponent($('#qc').value) + '&q=' + encodeURIComponent($('#qs').value));
    $('#qlist').innerHTML = `<p class="note">${r.items.length} soru gösteriliyor (havuzda toplam ${r.total}).</p><table><tr><th>ID</th><th>Soru</th><th>Zorluk</th><th>Gösterim</th><th>✔/✖</th><th>Son</th></tr>
      ${r.items.map(q => `<tr class="click" data-act="qdet" data-id="${q.id}"><td>${q.id}</td><td>${esc(q.text.slice(0, 70))}</td><td>${'⭐'.repeat(q.difficulty)}</td><td>${q.times_shown}</td><td>${q.times_correct}/${q.times_wrong}</td><td>${q.last_shown ? shortDate(q.last_shown.slice(0, 10)) : '—'}</td></tr>`).join('')}</table>`;
  };
  $('#qc').onchange = load; $('#qs').oninput = () => { clearTimeout(load.h); load.h = setTimeout(load, 300); }; load();
}
actions.qdet = async b => {
  const r = await api('/api/parent/questions/' + b.dataset.id), q = r.question;
  await modal(`<h2>${esc(q.id)}</h2><p><b>${esc(q.text)}</b></p>${q.visual ? `<div class="visual" style="font-size:28px">${esc(q.visual)}</div>` : ''}
    <p>Doğru cevap: <b>${esc(q.correct || '(ebeveyn değerlendirir)')}</b></p><p class="note">💡 ${esc(q.explanation)}</p>
    <p class="note">Alt beceri: ${esc(q.subskill)} · Tür: ${QT[q.qtype]} · Sonraki tekrar: ${q.next_due ? esc(q.next_due.slice(0, 10)) : 'yeni soru'}</p>
    ${r.history.length ? `<table><tr><th>Tarih</th><th>Sonuç</th><th>Cevap</th><th>Süre</th></tr>${r.history.map(h => `<tr><td>${esc((h.answered_at || '').slice(0, 16).replace('T', ' '))}</td><td>${h.is_correct === 1 ? '✔' : h.is_correct === 0 ? '✖' : '⏳'}${h.attempts > 1 ? ' (2. deneme)' : ''}</td><td>${esc(h.parent_text || h.given || '')}</td><td>${Math.round(h.time_ms / 1000)} sn</td></tr>`).join('')}</table>` : '<p class="note">Bu soru henüz sorulmadı.</p>'}
    <div class="center"><button class="btn gray small" data-m="x">Kapat</button></div>`);
};

async function pDegerlendirme(el) {
  const rows = await api('/api/parent/pending');
  el.innerHTML = `<div class="pcard"><h3>Ebeveyn değerlendirmesi bekleyen görevler</h3>
    <p class="note">Mikrofonla otomatik değerlendirilemeyen müzik/ses ve yaratıcılık görevleri burada ayrıca raporlanır. Değerlendirdiğinizde test kayıtlarına eklenir.</p>
    ${rows.length ? rows.map(r => `<div class="wrongitem" style="border-color:var(--blue);background:#f2f8ff"><b>${esc(r.text)}</b><p class="note">${esc(r.category_name)} · Test #${r.session_id} · ${esc((r.answered_at || '').slice(0, 16).replace('T', ' '))}</p>
      <p class="note">💡 ${esc(r.explanation)}</p><div class="field"><input type="text" id="pt${r.id}" placeholder="Toprak'ın cevabı (isteğe bağlı)" value="${esc(r.parent_text || '')}"></div>
      <div class="row"><button class="btn green small" data-act="grade" data-id="${r.id}" data-v="correct">✅ Doğru</button><button class="btn red small" data-act="grade" data-id="${r.id}" data-v="wrong">❌ Yanlış</button></div></div>`).join('') : '<p>🎉 Bekleyen görev yok.</p>'}</div>`;
}
actions.grade = async b => {
  try { await api('/api/parent/grade', { answer_id: +b.dataset.id, verdict: b.dataset.v, text: ($('#pt' + b.dataset.id) || {}).value }); toast('Kaydedildi ✔'); renderParent(); }
  catch (e) { toast(e.message); }
};

async function pAyarlar(el) {
  const info = await api('/api/parent/info');
  el.innerHTML = `
    <div class="pcard"><h3>💾 Yedekleme</h3><p class="note">Tüm test geçmişini JSON dosyası olarak indirin. Bilgisayar değiştirirken veya yedek almak için kullanın. Uygulama her test sonunda <code>data/backups</code> klasörüne de otomatik yedek yazar.</p>
      <div class="row"><button class="btn blue small" data-act="backup">⬇️ Yedek indir</button><button class="btn gray small" data-act="restore">⬆️ Dosyadan geri yükle</button><button class="btn gray small" data-act="restore-text">📥 Yapıştırarak geri yükle</button></div>
      <input type="file" id="rfile" accept=".json,application/json" style="display:none"></div>
    ${info.standalone ? `<div class="pcard"><h3>📱 Bu sürüm</h3><p class="note">Bu tek dosyalık sürüm sunucu gerektirmez; veriler <b>yalnızca bu cihazdaki bu tarayıcıda</b> saklanır. Tarayıcı verilerini silmeden önce yedek alın. Cihazlar arası geçiş için yedek / geri yükle kullanın.</p>${info.persistent ? '' : '<p class="err">⚠️ Tarayıcı deposu kullanılamıyor; uygulamayı kapatınca veriler kaybolur. Yedek almayı unutmayın.</p>'}</div>` : `<div class="pcard"><h3>📱 iPad / telefon erişimi</h3><p class="note">iPad ve bilgisayar aynı Wi-Fi ağında olmalı. iPad'in Safari tarayıcısında şu adreslerden birini açın:</p>
      ${info.urls.map(u => `<p style="font-size:24px"><b>${esc(u)}</b></p>`).join('')}<p class="note">Safari → Paylaş → "Ana Ekrana Ekle" ile uygulama simgesi oluşturun.</p></div>`}
    <div class="pcard"><h3>🔑 Parolayı değiştir</h3><div class="field"><label>Eski parola</label><input type="password" id="op"></div><div class="field"><label>Yeni parola</label><input type="password" id="np"></div>
      <button class="btn small" data-act="chpw">Değiştir</button></div>
    <div class="pcard"><h3>ℹ️ Hakkında</h3><p class="note">Toprak Bilim Kaşifi v${esc(info.version)}<br>Veritabanı: ${esc(info.db_path)}<br>Bu uygulama resmî BİLSEM sınavı değildir; özgün eğitim ve gözlem materyalleri içerir ve sınav başarısı garantisi vermez.</p>
      <button class="btn gray small" data-act="plock">🔒 Panelden çık</button></div>`;
}
actions.backup = async () => {
  try {
    const text = JSON.stringify(await api('/api/parent/backup'), null, 1);
    try {  // indirmeyi dene (bazı ortamlarda engellenebilir)
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([text], { type: 'application/json' })); a.download = 'toprak_yedek_' + new Date().toISOString().slice(0, 10) + '.json';
      document.body.appendChild(a); a.click(); a.remove();
    } catch (e) { /* kopyala yöntemi aşağıda */ }
    const root = $('#modal-root');
    root.innerHTML = `<div class="ov"><div class="box"><h2>💾 Yedek hazır</h2><p class="note">Dosya inmediyse aşağıdaki metni <b>Kopyala</b> ile alıp Notlar gibi bir yere yapıştırarak saklayın. Geri yüklerken “Yapıştırarak geri yükle”yi kullanın.</p>
      <textarea id="bk" rows="6" readonly style="font-size:13px"></textarea><div class="row" style="margin-top:12px"><button class="btn blue small" id="bkcopy">📋 Kopyala</button><button class="btn gray small" id="bkclose">Kapat</button></div></div></div>`;
    const ta = $('#bk'); ta.value = text;
    $('#bkcopy').onclick = async () => { try { await navigator.clipboard.writeText(text); toast('Kopyalandı ✔'); } catch (e) { ta.focus(); ta.select(); toast('Metin seçildi: Kopyala komutunu kullanın'); } };
    $('#bkclose').onclick = () => { root.innerHTML = ''; };
  } catch (e) { toast(e.message); }
};
actions['restore-text'] = async () => {
  const v = await modal(`<h2>📥 Yapıştırarak geri yükle</h2><p class="note">Daha önce kopyaladığınız yedek metnini yapıştırın. Mevcut tüm kayıtlar silinir.</p>
    <textarea id="rt" rows="6" style="font-size:13px"></textarea><div class="row" style="margin-top:12px"><button class="btn red small" data-m="yes">Geri yükle</button><button class="btn gray small" data-m="no">Vazgeç</button></div>`);
  if (v !== 'yes') return;
  try { const r = await api('/api/parent/restore', JSON.parse((modal.fields || {}).rt || '')); toast(`Geri yüklendi: ${r.sessions} test ✔`); renderParent(); }
  catch (e) { toast(e instanceof SyntaxError ? 'Metin geçerli bir yedek değil' : e.message); }
};
actions.restore = () => {
  const f = $('#rfile'); f.value = '';
  f.onchange = async () => {
    const file = f.files[0]; if (!file) return;
    try {
      const data = JSON.parse(await file.text());
      const v = await modal(`<h2>⚠️ Geri yükleme</h2><p>Mevcut tüm test kayıtları silinip yedekteki <b>${(data.sessions || []).length}</b> test yüklenecek. Emin misiniz?</p>
        <div class="row"><button class="btn red small" data-m="yes">Evet, geri yükle</button><button class="btn gray small" data-m="no">Vazgeç</button></div>`);
      if (v !== 'yes') return;
      const r = await api('/api/parent/restore', data); toast(`Geri yüklendi: ${r.sessions} test ✔`); renderParent();
    } catch (e) { toast(e.message.includes('JSON') ? 'Dosya okunamadı' : e.message); }
  };
  f.click();
};
actions.chpw = async () => {
  try { await api('/api/parent/password', { old: $('#op').value, new: $('#np').value }); toast('Parola değiştirildi ✔'); $('#op').value = $('#np').value = ''; }
  catch (e) { toast(e.message); }
};
actions.plock = () => { sessionStorage.removeItem('ptoken'); showHome(); };

/* ---------------------------------------------------------------- başlangıç */
document.addEventListener('click', e => {
  const b = e.target.closest('[data-act]');
  if (b && actions[b.dataset.act] && !b.disabled) { Snd.init(); actions[b.dataset.act](b, e); }
});
stars();
showHome();
if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1')) {
  navigator.serviceWorker.register('/sw.js').catch(() => { });
}
