'use strict';
/* Toprak Bilim Kaşifi - sunucusuz (tek dosya) arka uç.
   Flask sunucusundaki engine.py / app.py mantığının JavaScript karşılığıdır; veriler tarayıcı deposunda (localStorage) tutulur.
   app.js içindeki api() çağrıları window.__LOCAL_API__ varsa buraya yönlenir. */
(function () {
  const QUESTIONS = window.__QUESTIONS__ || [];
  const KEY = 'toprak_bilim_kasifi_v1';
  const CATN = { mantik_oruntu: 'Mantık ve Örüntü', gorsel_algi: 'Görsel Algı', hafiza_dikkat: 'Hafıza ve Dikkat', problem_cozme: 'Problem Çözme', muzik_ritim: 'Müzik ve Ritim', isitsel_hafiza: 'İşitsel Hafıza' };
  const MUSIC = ['muzik_ritim', 'isitsel_hafiza'];
  const WORLDS = {
    zeka: { name: 'Zekâ Gezegeni', emoji: '🪐', cats: ['mantik_oruntu', 'gorsel_algi'], desc: 'Mantık, örüntü ve şekiller' },
    muzik: { name: 'Müzik Gezegeni', emoji: '🎹', cats: ['muzik_ritim', 'isitsel_hafiza'], desc: 'Ritim, ses ve melodi' },
    hafiza: { name: 'Hafıza Gezegeni', emoji: '🧠', cats: ['hafiza_dikkat', 'isitsel_hafiza'], desc: 'Hatırla ve dikkat et' },
    kesif: { name: 'Keşif Gezegeni', emoji: '🔭', cats: ['problem_cozme'], desc: 'Problem çöz, yaratıcı ol' },
  };
  const DAILY = [[['mantik_oruntu'], 5], [['gorsel_algi', 'problem_cozme'], 5], [['muzik_ritim', 'isitsel_hafiza', 'hafiza_dikkat'], 5]];
  const MAX_PARENT = 2, RETRY = ['mcq', 'find_note', 'melody_repeat', 'rhythm_echo'], REVIEW = [1, 3, 7, 14, 30];
  const BADGES = [['ilk_gorev', '🚀', 'İlk Görev'], ['yildiz_10', '⭐', 'Yıldız Avcısı'], ['yildiz_50', '🌟', 'Yıldız Ustası'], ['yildiz_150', '💫', 'Yıldız Kralı'],
    ['mukemmel', '🏆', 'Mükemmel Test'], ['muzik_kasifi', '🎵', 'Müzik Kaşifi'], ['mantik_dehasi', '🧩', 'Mantık Dehası'], ['gorsel_kartal', '🦅', 'Görsel Kartal'],
    ['hafiza_ustasi', '🧠', 'Hafıza Ustası'], ['kesif_kaptani', '🔭', 'Keşif Kaptanı'], ['uc_gun', '🔥', 'Ateşli Kaşif']];
  const BASE = {}; QUESTIONS.forEach(q => { BASE[q.id] = q; });

  /* ------------------------------------------------ depo */
  let persistent = true;
  function load() {
    try { const s = JSON.parse(localStorage.getItem(KEY)); if (s && s.v === 1) return s; } catch (e) { persistent = false; }
    return { v: 1, qs: {}, sessions: [], answers: [], settings: {}, sid: 1, aid: 1 };
  }
  let S = load();
  function save() { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) { persistent = false; } }
  const pad = n => String(n).padStart(2, '0');
  const iso = d => d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + 'T' + pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
  const now = () => iso(new Date());
  const plusDays = n => { const d = new Date(); d.setDate(d.getDate() + n); d.setHours(0, 0, 0, 0); return iso(d); };
  const plusDaysExact = n => { const d = new Date(); d.setDate(d.getDate() + n); return iso(d); };
  const day = s => (s || '').slice(0, 10);
  const err = (m, status) => Object.assign(new Error(m), { status: status || 400 });
  const rnd = () => Math.random();
  const shuffle = a => { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  const hash = s => { let h1 = 0xdeadbeef, h2 = 0x41c6ce57; for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); h1 = Math.imul(h1 ^ c, 2654435761); h2 = Math.imul(h2 ^ c, 1597334677); } h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909); h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909); return String(4294967296 * (2097151 & h2) + (h1 >>> 0)); };

  function stat(id) { return S.qs[id] || (S.qs[id] = { times_shown: 0, times_correct: 0, times_wrong: 0, last_shown: null, next_due: null, last_correct: null, streak: 0 }); }
  function Qm(id) { return Object.assign({}, BASE[id], stat(id)); }
  const answersOf = sid => S.answers.filter(a => a.session_id === sid);
  const sessionOf = sid => S.sessions.find(s => s.id === sid);

  /* ------------------------------------------------ seçim */
  const CATS = Object.keys(CATN);
  function getLevel(cat) { const v = parseFloat(S.settings['level:' + cat]); return Number.isFinite(v) ? Math.max(1, Math.min(5, v)) : 1.5; }
  function updLevel(cat, ok, qd) {
    let lv = getLevel(cat);
    if (ok) lv += qd >= lv - 0.5 ? 0.25 : 0.08;
    else {
      lv -= qd <= lv + 1 ? 0.3 : 0.1;
      const last = S.answers.filter(a => a.category === cat && a.is_correct !== null).slice(-2);
      if (last.length === 2 && last.every(r => r.is_correct === 0)) lv -= 0.2;  // üst üste yanlış: moral koruması
    }
    S.settings['level:' + cat] = Math.max(1, Math.min(5, lv)).toFixed(2);
  }
  const TIERP = { 0: -0.6, 1: 0, 2: 0.8, 3: 1.8 };
  const ramp = k => k <= 1 ? [0] : Array.from({ length: k }, (_, i) => -0.8 + 1.3 * i / (k - 1));
  const FIXED = new Set(['aynı', 'farklı', 'evet', 'hayır', 'doğru', 'yanlış', 'yukarı', 'aşağı', 'birinci', 'ikinci', 'üçüncü', 'kalın', 'ince', 'hızlı', 'yavaş', 'yüksek', 'alçak', 'ilk', 'son', 'kısa', 'uzun', 'yok']);
  function serveOpts(q) {
    const o = q.options || [];
    if (q.qtype !== 'mcq' || o.length < 3) return o;
    if (o.some(x => { const w = String(x).trim().toLowerCase(); return w && (FIXED.has(w.split(' ')[0].replace(/[.,]+$/, '')) || /^[123]\./.test(w)); })) return o;
    return shuffle(o);
  }
  function tier(q, t) {
    if (!q.times_shown) return 1;
    const due = (q.next_due || '') <= t;
    if (due && q.last_correct === 0) return 0;
    return due ? 2 : 3;
  }
  function pickCat(cat, k, used, st, t) {
    if (k <= 0) return [];
    const level = getLevel(cat);
    const cands = QUESTIONS.filter(q => q.category === cat && !used.has(q.id)).map(q => { const m = Qm(q.id); let tr = tier(m, t); if (tr === 0 && m.difficulty > level + 0.7) tr = 2; return { q: m, tr }; });
    const out = [], deferred = new Set(); const cap = Math.max(1, Math.ceil(k * 0.4)); let wr = 0;
    const take = q => { if (q.qtype === 'parent_task') { if (st.parent >= MAX_PARENT) return false; st.parent++; } out.push(q); used.add(q.id); return true; };
    for (const off of ramp(k)) {
      const tgt = level + off;
      const ord = cands.filter(c => !used.has(c.q.id)).map(c => ({ c, key: Math.abs(c.q.difficulty - tgt) + TIERP[c.tr] + rnd() * 0.6 }))
        .sort((a, b) => a.key - b.key || ((a.c.q.last_shown || '') < (b.c.q.last_shown || '') ? -1 : 1));
      for (const { c } of ord) {
        if (c.tr === 0 && wr >= cap) { deferred.add(c.q.id); continue; }
        if (take(c.q)) { if (c.tr === 0) wr++; break; }
      }
    }
    for (const c of cands) { if (out.length >= k) break; if (deferred.has(c.q.id) && !used.has(c.q.id)) take(c.q); }  // soru sayısı eksik kalmasın
    return out;
  }
  function pickGroup(cats, k, used, st, t) {
    const base = cats.map(() => Math.floor(k / cats.length));
    shuffle(cats.map((_, i) => i)).slice(0, k % cats.length).forEach(i => base[i]++);
    let out = [];
    cats.forEach((c, i) => { out = out.concat(pickCat(c, base[i], used, st, t)); });
    if (out.length < k) for (const c of shuffle(cats)) { out = out.concat(pickCat(c, k - out.length, used, st, t)); if (out.length >= k) break; }
    return out;
  }
  function pick(mode, world) {
    const t = now(), used = new Set(), st = { parent: 0 };
    if (mode === 'world') return pickGroup(WORLDS[world].cats, 5, used, st, t);
    const groups = DAILY.map(([cats, k]) => pickGroup(cats, k, used, st, t).sort((a, b) => a.difficulty - b.difficulty));
    const out = []; for (let i = 0; i < 6; i++) groups.forEach(g => { if (i < g.length) out.push(g[i]); });
    if (out.length < 15) pickGroup(Object.keys(CATN), 15 - out.length, used, st, t).forEach(q => out.push(q));
    return out;
  }
  const pub = q => ({ id: q.id, category: q.category, category_name: CATN[q.category], subskill: q.subskill, difficulty: q.difficulty, text: q.text, visual: q.visual, media: q.media || {}, options: serveOpts(q), qtype: q.qtype, world: q.world });

  /* ------------------------------------------------ değerlendirme */
  function gradeRhythm(correct, taps) {
    let beats; try { beats = correct.split(',').map(Number); taps = taps.map(Number).sort((a, b) => a - b); } catch (e) { return false; }
    if (taps.length !== beats.length) return false;
    const exp = beats.slice(0, -1), got = taps.slice(1).map((b, i) => b - taps[i]);
    const sg = got.reduce((a, b) => a + b, 0); if (!exp.length || sg <= 0) return false;
    const scale = sg / exp.reduce((a, b) => a + b, 0);
    return got.every((g, i) => Math.abs(g / scale - exp[i]) <= 0.38);
  }
  function grade(q, ans) {
    const t = q.qtype;
    if (t === 'parent_task') return null;
    if (t === 'mcq' || t === 'find_note') return String(ans).trim() === String(q.correct).trim();
    if (t === 'melody_repeat') return (Array.isArray(ans) ? ans.join(',') : String(ans)) === q.correct;
    if (t === 'rhythm_echo') return gradeRhythm(q.correct, ans);
    return null;
  }
  function updStats(id, ok) {
    const s = stat(id);
    if (ok) { s.times_correct++; s.streak = (s.streak || 0) + 1; s.last_correct = 1; s.next_due = plusDays(REVIEW[Math.min(Math.max(s.streak, 1), REVIEW.length) - 1]); }
    else { s.times_wrong++; s.streak = 0; s.last_correct = 0; s.next_due = plusDays(1); }
  }
  function createSession(mode, world) {
    const qs = pick(mode, world);
    if (!qs.length) throw err('Soru bulunamadı', 500);
    const sid = S.sid++;
    S.sessions.push({ id: sid, started_at: now(), finished_at: null, mode, world: world || null, total: qs.length, correct: 0, wrong: 0, pending: 0, skipped: 0, pct: null, stars: 0, duration_s: 0 });
    qs.forEach((q, i) => S.answers.push({ id: S.aid++, session_id: sid, question_id: q.id, position: i, category: q.category, status: 'open', given: null, is_correct: null, attempts: 0, solved_on_retry: 0, final: 0, time_ms: 0, parent_text: null, answered_at: null }));
    save();
    return { session_id: sid, questions: qs.map(pub) };
  }
  function answer(sid, qid, ans, ms, parent) {
    const a = S.answers.find(x => x.session_id === sid && x.question_id === qid);
    if (!a) throw err('Bu soru bu testte yok', 404);
    const q = Qm(qid); ms = Math.max(0, Math.min(parseInt(ms || 0, 10), 180000)); const t = now();
    if (a.final) throw err('Bu soru zaten cevaplandı', 409);
    const first = a.attempts === 0, rev = () => ({ correct_answer: q.correct, explanation: q.explanation });
    if (parent || q.qtype === 'parent_task') {
      parent = parent || {}; const v = parent.verdict || 'pending'; const ic = v === 'correct' ? 1 : v === 'wrong' ? 0 : null;
      const status = ic !== null ? 'parent_graded' : 'pending_parent';
      Object.assign(a, { status, given: '(ebeveyn)', parent_text: (parent.text || '').trim(), is_correct: ic, attempts: a.attempts + 1, final: 1, time_ms: a.time_ms + ms, answered_at: t });
      if (first) { const s = stat(qid); s.times_shown++; s.last_shown = t; }
      if (ic !== null) updStats(qid, !!ic); else stat(qid).next_due = plusDaysExact(7);
      refresh(sid); return Object.assign({ final: true, status, correct: ic === null ? null : !!ic }, rev());
    }
    const ok = grade(q, ans), given = (typeof ans === 'object') ? JSON.stringify(ans) : String(ans);
    if (first) {
      const s = stat(qid); s.times_shown++; s.last_shown = t; updStats(qid, ok); updLevel(q.category, ok, q.difficulty);
      const can = !ok && RETRY.includes(q.qtype);
      Object.assign(a, { status: 'auto', given, is_correct: ok ? 1 : 0, attempts: 1, final: can ? 0 : 1, time_ms: a.time_ms + ms, answered_at: t });
      refresh(sid); return can ? { final: false, retry: true, correct: false } : Object.assign({ final: true, correct: ok, first_try: ok }, rev());
    }
    Object.assign(a, { attempts: a.attempts + 1, final: 1, solved_on_retry: ok ? 1 : 0, time_ms: a.time_ms + ms, answered_at: t });
    refresh(sid); return Object.assign({ final: true, correct: ok, first_try: false, solved_on_retry: ok }, rev());
  }
  function gradePending(aid, verdict, text) {
    const a = S.answers.find(x => x.id === aid); if (!a || !['pending_parent', 'parent_graded'].includes(a.status)) throw err('Cevap bulunamadı', 404);
    const ic = verdict === 'correct' ? 1 : 0, s = stat(a.question_id);
    if (a.is_correct !== null && a.is_correct !== ic) { if (a.is_correct === 1) s.times_correct--; else s.times_wrong--; updStats(a.question_id, !!ic); }
    else if (a.is_correct === null) updStats(a.question_id, !!ic);
    a.is_correct = ic; a.status = 'parent_graded'; if (text) a.parent_text = text;
    refresh(a.session_id); return true;
  }
  const starsOf = a => a.solved_on_retry ? 1 : (a.is_correct === 1 ? 2 : 0);
  function refresh(sid, fin) {
    const rows = answersOf(sid), s = sessionOf(sid);
    s.total = rows.length; s.correct = rows.filter(r => r.is_correct === 1).length; s.wrong = rows.filter(r => r.is_correct === 0).length;
    s.pending = rows.filter(r => r.status === 'pending_parent').length; s.skipped = rows.filter(r => r.status === 'open').length;
    const g = s.correct + s.wrong; s.pct = g ? Math.round(1000 * s.correct / g) / 10 : null;
    s.stars = rows.reduce((x, r) => x + starsOf(r), 0); s.duration_s = Math.floor(rows.reduce((x, r) => x + (r.time_ms || 0), 0) / 1000);
    if (!s.finished_at && fin) s.finished_at = now();
    save();
  }

  /* ------------------------------------------------ rozet / ana ekran */
  function badges(maxSid) {
    const rows = S.answers.filter(a => maxSid === undefined || a.session_id <= maxSid);
    const stars = rows.reduce((x, r) => x + starsOf(r), 0), by = {};
    rows.forEach(r => { if (r.is_correct === 1) by[r.category] = (by[r.category] || 0) + 1; });
    const sess = S.sessions.filter(s => s.finished_at && (maxSid === undefined || s.id <= maxSid));
    const perfect = sess.some(s => s.correct + s.wrong >= 10 && s.wrong === 0);
    const days = [...new Set(sess.map(s => day(s.started_at)))].sort(); let st = 0, best = 0, prev = null;
    days.forEach(d => { const dd = new Date(d + 'T00:00:00'); st = prev && Math.round((dd - prev) / 864e5) === 1 ? st + 1 : 1; best = Math.max(best, st); prev = dd; });
    const music = MUSIC.reduce((x, c) => x + (by[c] || 0), 0);
    const ok = { ilk_gorev: sess.length >= 1, yildiz_10: stars >= 10, yildiz_50: stars >= 50, yildiz_150: stars >= 150, mukemmel: perfect, muzik_kasifi: music >= 10,
      mantik_dehasi: (by.mantik_oruntu || 0) >= 10, gorsel_kartal: (by.gorsel_algi || 0) >= 10, hafiza_ustasi: (by.hafiza_dikkat || 0) >= 10, kesif_kaptani: (by.problem_cozme || 0) >= 10, uc_gun: best >= 3 };
    return BADGES.filter(b => ok[b[0]]).map(([id, emoji, name]) => ({ id, emoji, name }));
  }
  function dailyMinutes(n) {
    const out = [];
    for (let i = n - 1; i >= 0; i--) { const d = new Date(); d.setDate(d.getDate() - i); const k = iso(d).slice(0, 10); const rs = S.answers.filter(a => day(a.answered_at) === k); out.push({ date: k, minutes: Math.round(rs.reduce((x, r) => x + r.time_ms, 0) / 6000) / 10, answers: rs.length }); }
    return out;
  }
  function home() {
    const stars = S.answers.reduce((x, r) => x + starsOf(r), 0), have = new Set(badges().map(b => b.id));
    const worlds = Object.entries(WORLDS).map(([id, w]) => {
      const rs = S.answers.filter(a => a.is_correct !== null && w.cats.includes(a.category));
      return { id, name: w.name, emoji: w.emoji, desc: w.desc, answered: rs.length, pct: rs.length ? Math.round(100 * rs.reduce((x, r) => x + r.is_correct, 0) / rs.length) : null };
    });
    const fin = S.sessions.filter(s => s.finished_at && s.pct !== null), done = S.sessions.filter(s => s.finished_at).length;
    return { stars, worlds, today_minutes: dailyMinutes(1)[0].minutes, goal_minutes: 30, badges: BADGES.map(([id, emoji, name]) => ({ id, emoji, name, earned: have.has(id) })), last_pct: fin.length ? fin[fin.length - 1].pct : null, sessions_done: done, version: window.__VERSION__ || '1.0.0' };
  }

  /* ------------------------------------------------ sonuç / rapor */
  function result(sid) {
    const s = sessionOf(sid); if (!s) throw err('Test bulunamadı', 404);
    const rows = answersOf(sid).sort((a, b) => a.position - b.position).map(a => Object.assign({}, a, { q: BASE[a.question_id] }));
    const cats = {};
    rows.forEach(r => { const c = cats[r.category] || (cats[r.category] = { category: r.category, name: CATN[r.category], correct: 0, total: 0, pending: 0 }); if (r.is_correct !== null) { c.total++; c.correct += r.is_correct; } else if (r.status === 'pending_parent') c.pending++; });
    Object.values(cats).forEach(c => { c.pct = c.total ? Math.round(1000 * c.correct / c.total) / 10 : null; });
    const item = r => ({ answer_id: r.id, question_id: r.question_id, text: r.q.text, visual: r.q.visual, qtype: r.q.qtype, category_name: CATN[r.category], given: r.given, parent_text: r.parent_text, correct_answer: r.status === 'open' ? null : r.q.correct, explanation: r.status === 'open' ? null : r.q.explanation, time_s: Math.round((r.time_ms || 0) / 100) / 10, attempts: r.attempts, options: r.q.options });
    const prev = S.sessions.filter(p => p.id < sid && p.finished_at && p.pct !== null).reverse();
    const lastP = prev.length ? prev[0].pct : null, avgP = prev.length ? Math.round(10 * prev.reduce((x, p) => x + p.pct, 0) / prev.length) / 10 : null;
    const hist = S.sessions.filter(p => p.finished_at && p.pct !== null && p.id <= sid).slice(-10);
    const before = new Set(badges(sid - 1).map(b => b.id));
    return { session: Object.assign({}, s), categories: Object.values(cats), wrong: rows.filter(r => r.is_correct === 0).map(item), pending: rows.filter(r => r.status === 'pending_parent').map(item), skipped: rows.filter(r => r.status === 'open').map(item),
      comparison: { last_pct: lastP, avg_pct: avgP, diff_last: lastP === null || s.pct === null ? null : Math.round(10 * (s.pct - lastP)) / 10, diff_avg: avgP === null || s.pct === null ? null : Math.round(10 * (s.pct - avgP)) / 10 },
      history: hist.map(h => ({ id: h.id, pct: h.pct, date: day(h.started_at) })), new_badges: badges(sid).filter(b => !before.has(b.id)) };
  }
  function report() {
    const fin = S.sessions.filter(s => s.finished_at), graded = fin.filter(s => s.pct !== null);
    const dgd = graded.filter(s => s.mode === 'daily'), dg = dgd.length ? dgd : graded;  // son/en iyi: günlük testler
    const gr = S.answers.filter(a => a.is_correct !== null), cats = [];
    Object.keys(CATN).forEach(c => {
      const rs = gr.filter(a => a.category === c);
      if (!rs.length) { cats.push({ category: c, name: CATN[c], answered: 0, correct: 0, pct: null, avg_time_s: 0, retried: 0, fixed_on_retry: 0 }); return; }
      const co = rs.reduce((x, r) => x + r.is_correct, 0);
      cats.push({ category: c, name: CATN[c], answered: rs.length, correct: co, pct: Math.round(1000 * co / rs.length) / 10, avg_time_s: Math.round(rs.reduce((x, r) => x + r.time_ms, 0) / rs.length / 100) / 10, retried: rs.filter(r => r.attempts > 1).length, fixed_on_retry: rs.filter(r => r.solved_on_retry).length });
    });
    cats.forEach(c => { c.level = Math.round(getLevel(c.category) * 10) / 10; });
    const grp = (keyf) => { const m = {}; gr.forEach(a => { const k = keyf(a); (m[k] = m[k] || []).push(a); }); return m; };
    const subs = []; Object.entries(grp(a => BASE[a.question_id].subskill + '|' + a.category)).forEach(([k, rs]) => { if (rs.length >= 3) { const [sk, c] = k.split('|'); subs.push({ subskill: sk, name: CATN[c], answered: rs.length, pct: Math.round(1000 * rs.reduce((x, r) => x + r.is_correct, 0) / rs.length) / 10 }); } });
    const types = Object.entries(grp(a => BASE[a.question_id].qtype)).map(([k, rs]) => ({ qtype: k, answered: rs.length, pct: Math.round(1000 * rs.reduce((x, r) => x + r.is_correct, 0) / rs.length) / 10, avg_time_s: Math.round(rs.reduce((x, r) => x + r.time_ms, 0) / rs.length / 100) / 10 }));
    const ranked = cats.filter(c => c.answered >= 3);
    const weeks = []; for (let w = 3; w >= 0; w--) {
      const e = new Date(); e.setDate(e.getDate() - 7 * w); const b = new Date(e); b.setDate(b.getDate() - 6); const ek = iso(e).slice(0, 10), bk = iso(b).slice(0, 10);
      const rs = S.answers.filter(a => a.answered_at && day(a.answered_at) >= bk && day(a.answered_at) <= ek);
      weeks.push({ from: bk, to: ek, minutes: Math.round(rs.reduce((x, r) => x + r.time_ms, 0) / 6000) / 10, active_days: new Set(rs.map(r => day(r.answered_at))).size });
    }
    const ans = S.answers.filter(a => a.answered_at);
    return { overview: { sessions: fin.length, avg_pct: graded.length ? Math.round(1000 * graded.reduce((x, s) => x + s.correct, 0) / graded.reduce((x, s) => x + s.correct + s.wrong, 0)) / 10 : null, last_pct: dg.length ? dg[dg.length - 1].pct : null, best_pct: dg.length ? Math.max(...dg.map(s => s.pct)) : null, answered: ans.length, total_minutes: Math.round(ans.reduce((x, r) => x + r.time_ms, 0) / 6000) / 10, pending: S.answers.filter(a => a.status === 'pending_parent').length },
      categories: cats, subskills: subs.sort((a, b) => a.pct - b.pct), types, strong: ranked.filter(c => c.pct >= 75).sort((a, b) => b.pct - a.pct), weak: ranked.filter(c => c.pct < 60).sort((a, b) => a.pct - b.pct),
      daily: dailyMinutes(7), weekly: weeks, growth: graded.slice(-20).map(s => ({ id: s.id, pct: s.pct, date: day(s.started_at), mode: s.mode })) };
  }
  function backup() {
    return { format: 'toprak-bilim-kasifi-yedek', version: 1, app_version: window.__VERSION__ || '1.0.0', created_at: now(), sessions: S.sessions, answers: S.answers,
      question_stats: Object.entries(S.qs).map(([id, s]) => Object.assign({ id }, s)), settings: Object.fromEntries(Object.entries(S.settings).filter(([k, v]) => (k === 'parent_hash' || /^level:/.test(k)) && typeof v === 'string')) };
  }
  function restore(d) {
    if (!d || d.format !== 'toprak-bilim-kasifi-yedek') throw err('Bu dosya geçerli bir Toprak Bilim Kaşifi yedeği değil');
    if (!Array.isArray(d.sessions) || !Array.isArray(d.answers)) throw err('Yedek geçersiz: oturum/cevap listesi yok');
    const ids = new Set();
    d.sessions.forEach(s => { if (!s || !Number.isInteger(s.id) || typeof s.started_at !== 'string' || ids.has(s.id)) throw err('Yedek geçersiz: oturum kayıtları bozuk'); ids.add(s.id); });
    const ans = d.answers.filter(a => a && BASE[a.question_id] && ids.has(a.session_id));
    const num = v => Number.isFinite(+v) ? +v : 0;
    const sess = d.sessions.map(s => Object.assign({}, s, { total: num(s.total), correct: num(s.correct), wrong: num(s.wrong), pending: num(s.pending), skipped: num(s.skipped), stars: num(s.stars), duration_s: num(s.duration_s), pct: s.pct === null || s.pct === undefined ? null : num(s.pct) }));
    const clean = ans.map(a => Object.assign({}, a, { id: num(a.id), session_id: num(a.session_id), attempts: num(a.attempts), solved_on_retry: num(a.solved_on_retry), final: num(a.final), time_ms: num(a.time_ms), is_correct: a.is_correct === null || a.is_correct === undefined ? null : num(a.is_correct) }));
    const qs = {};
    (Array.isArray(d.question_stats) ? d.question_stats : []).forEach(q => { if (q && BASE[q.id]) qs[q.id] = { times_shown: num(q.times_shown), times_correct: num(q.times_correct), times_wrong: num(q.times_wrong), last_shown: q.last_shown || null, next_due: q.next_due || null, last_correct: q.last_correct === undefined ? null : q.last_correct, streak: num(q.streak) }; });
    S.sessions = sess; S.answers = clean; S.qs = qs;  // her şey doğrulandı: şimdi uygula
    S.sid = sess.reduce((m, s) => Math.max(m, s.id), 0) + 1; S.aid = clean.reduce((m, a) => Math.max(m, a.id), 0) + 1;
    if (d.settings && typeof d.settings.parent_hash === 'string') S.settings.parent_hash = d.settings.parent_hash;
    CATS.forEach(c => { const v = d.settings && parseFloat(d.settings['level:' + c]); if (Number.isFinite(v)) S.settings['level:' + c] = Math.max(1, Math.min(5, v)).toFixed(2); });
    save(); return S.sessions.length;
  }

  /* ------------------------------------------------ yönlendirici */
  const authed = () => sessionStorage.getItem('ptoken') === 'local-ok';
  const need = () => { if (!authed()) throw err('Ebeveyn girişi gerekli', 401); };
  window.__LOCAL_API__ = async function (path, body, method) {
    method = method || (body !== undefined ? 'POST' : 'GET'); body = body || {};
    const [p, qs] = path.split('?'); const q = new URLSearchParams(qs || ''); let m;
    if (p === '/api/home') return home();
    if (p === '/api/sessions' && method === 'POST') { if (!['daily', 'world'].includes(body.mode || 'daily') || (body.mode === 'world' && !WORLDS[body.world])) throw err('Geçersiz görev'); return createSession(body.mode || 'daily', body.world); }
    if ((m = /^\/api\/sessions\/(\d+)\/answer$/.exec(p))) { if (body.parent) need(); return answer(+m[1], body.question_id, body.answer, body.time_ms, body.parent); }
    if ((m = /^\/api\/sessions\/(\d+)\/finish$/.exec(p))) { if (!sessionOf(+m[1])) throw err('Test bulunamadı', 404); refresh(+m[1], true); return result(+m[1]); }
    if ((m = /^\/api\/sessions\/(\d+)\/abandon$/.exec(p))) { const id = +m[1]; if (answersOf(id).some(a => a.answered_at)) return { deleted: false }; S.answers = S.answers.filter(a => a.session_id !== id); S.sessions = S.sessions.filter(x => x.id !== id); save(); return { deleted: true }; }
    if ((m = /^\/api\/sessions\/(\d+)\/result$/.exec(p))) return result(+m[1]);
    if (p === '/api/parent/status') return { password_set: !!S.settings.parent_hash, logged_in: authed() };
    if (p === '/api/parent/setup') { if (S.settings.parent_hash) throw err('Parola zaten belirlenmiş', 409); if ((body.password || '').length < 4) throw err('Parola en az 4 karakter olmalı'); S.settings.parent_hash = hash(body.password); save(); return { token: 'local-ok' }; }
    if (p === '/api/parent/login') { if (!S.settings.parent_hash || hash(body.password || '') !== S.settings.parent_hash) throw err('Parola yanlış', 401); return { token: 'local-ok' }; }
    need();
    if (p === '/api/parent/password') { if (hash(body.old || '') !== S.settings.parent_hash) throw err('Eski parola yanlış', 401); if ((body.new || '').length < 4) throw err('Yeni parola en az 4 karakter olmalı'); S.settings.parent_hash = hash(body.new); save(); return { ok: true }; }
    if (p === '/api/parent/report') return report();
    if (p === '/api/parent/sessions') return S.sessions.slice().reverse().slice(0, 200).map(s => Object.assign({}, s));
    if ((m = /^\/api\/parent\/sessions\/(\d+)$/.exec(p))) { const r = result(+m[1]); r.answers = answersOf(+m[1]).sort((a, b) => a.position - b.position).map(a => Object.assign({}, a, { text: BASE[a.question_id].text, visual: BASE[a.question_id].visual, correct: BASE[a.question_id].correct })); return r; }
    if (p === '/api/parent/questions') {
      const cat = q.get('category'), t = (q.get('q') || '').trim().toLowerCase();
      const items = QUESTIONS.filter(x => (!cat || x.category === cat) && (!t || x.text.toLowerCase().includes(t) || x.id.toLowerCase().includes(t))).slice(0, 600).map(x => { const s = stat(x.id); return { id: x.id, category: x.category, subskill: x.subskill, difficulty: x.difficulty, qtype: x.qtype, text: x.text, times_shown: s.times_shown, times_correct: s.times_correct, times_wrong: s.times_wrong, last_shown: s.last_shown, next_due: s.next_due }; });
      return { total: QUESTIONS.length, items };
    }
    if ((m = /^\/api\/parent\/questions\/([\w-]+)$/.exec(p))) {
      if (!BASE[m[1]]) throw err('Soru bulunamadı', 404);
      return { question: Qm(m[1]), history: S.answers.filter(a => a.question_id === m[1] && a.answered_at).slice(-50).reverse().map(a => ({ session_id: a.session_id, answered_at: a.answered_at, given: a.given, is_correct: a.is_correct, attempts: a.attempts, time_ms: a.time_ms, parent_text: a.parent_text, status: a.status })) };
    }
    if (p === '/api/parent/pending') return S.answers.filter(a => a.status === 'pending_parent').reverse().map(a => ({ id: a.id, session_id: a.session_id, answered_at: a.answered_at, parent_text: a.parent_text, text: BASE[a.question_id].text, explanation: BASE[a.question_id].explanation, category: a.category, category_name: CATN[a.category] }));
    if (p === '/api/parent/grade') { if (!['correct', 'wrong'].includes(body.verdict)) throw err('Geçersiz değerlendirme'); gradePending(body.answer_id, body.verdict, body.text); return { ok: true }; }
    if (p === '/api/parent/info') return { version: window.__VERSION__ || '1.0.0', urls: [], db_path: persistent ? 'Bu cihazın tarayıcı deposu (localStorage)' : '⚠️ Tarayıcı deposu kullanılamıyor: veriler yalnızca bu açılış boyunca saklanır', standalone: true, persistent };
    if (p === '/api/parent/backup') return backup();
    if (p === '/api/parent/restore') return { ok: true, sessions: restore(body) };
    throw err('Bilinmeyen istek: ' + p, 404);
  };
})();
