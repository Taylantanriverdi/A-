# -*- coding: utf-8 -*-
"""Oyun motoru: soru seçimi, değerlendirme, puanlama, rozetler ve raporlar."""
import json
import math
import random
from datetime import datetime, timedelta, date

from db import now

CATEGORY_NAMES = {
    "mantik_oruntu": "Mantık ve Örüntü", "gorsel_algi": "Görsel Algı", "hafiza_dikkat": "Hafıza ve Dikkat",
    "problem_cozme": "Problem Çözme", "muzik_ritim": "Müzik ve Ritim", "isitsel_hafiza": "İşitsel Hafıza",
}
MUSIC_CATS = ("muzik_ritim", "isitsel_hafiza")
WORLDS = {
    "zeka": {"name": "Zekâ Gezegeni", "emoji": "🪐", "cats": ["mantik_oruntu", "gorsel_algi"], "desc": "Mantık, örüntü ve şekiller"},
    "muzik": {"name": "Müzik Gezegeni", "emoji": "🎹", "cats": ["muzik_ritim", "isitsel_hafiza"], "desc": "Ritim, ses ve melodi"},
    "hafiza": {"name": "Hafıza Gezegeni", "emoji": "🧠", "cats": ["hafiza_dikkat", "isitsel_hafiza"], "desc": "Hatırla ve dikkat et"},
    "kesif": {"name": "Keşif Gezegeni", "emoji": "🔭", "cats": ["problem_cozme"], "desc": "Problem çöz, yaratıcı ol"},
}
# Günlük 15 soruluk görev: 5 genel zihinsel yetenek, 5 görsel-mantıksal, 5 müzik ve hafıza
DAILY_GROUPS = [
    (["mantik_oruntu"], 5),
    (["gorsel_algi", "problem_cozme"], 5),
    (["muzik_ritim", "isitsel_hafiza", "hafiza_dikkat"], 5),
]
MAX_PARENT_TASKS = 2
RETRY_TYPES = ("mcq", "find_note", "melody_repeat", "rhythm_echo")
RHYTHM_TOLERANCE = 0.38  # vuruş cinsinden; 7-8 yaş dokunma sapmasına uygun
REVIEW_DAYS = [1, 3, 7, 14, 30]


def jload(s, default):
    try:
        return json.loads(s) if s else default
    except Exception:
        return default


# --------------------------------------------------------------------- seçim
LEVEL_MIN, LEVEL_MAX, LEVEL_START = 1.0, 5.0, 1.5


def get_level(conn, cat):
    from db import get_setting
    try:
        return max(LEVEL_MIN, min(LEVEL_MAX, float(get_setting(conn, "level:" + cat) or LEVEL_START)))
    except Exception:
        return LEVEL_START


def update_level(conn, cat, correct, qdiff):
    """Kademeli seviye: doğruda yavaş yükselir, yanlışta daha çok iner (çocuk sıkılmasın)."""
    from db import set_setting
    lv = get_level(conn, cat)
    if correct:
        lv += 0.25 if qdiff >= lv - 0.5 else 0.08
    else:
        lv -= 0.3 if qdiff <= lv + 1 else 0.1
        last = conn.execute("""SELECT is_correct FROM answers WHERE category=? AND is_correct IS NOT NULL
                               ORDER BY id DESC LIMIT 2""", (cat,)).fetchall()
        if len(last) == 2 and all(r["is_correct"] == 0 for r in last):
            lv -= 0.2  # üst üste yanlış: moral koruması
    set_setting(conn, "level:" + cat, "%.2f" % max(LEVEL_MIN, min(LEVEL_MAX, lv)))


# yenilik/tekrar tercihi ile zorluk uyumunu birlikte tartar (düşük puan = önce)
TIER_PENALTY = {0: -0.6, 1: 0.0, 2: 0.8, 3: 1.8}


def _ramp(k):
    """Test içi eğri: kolay ısınma, orta, sonda hafif zorlayıcı."""
    if k <= 1:
        return [0.0]
    return [-0.8 + 1.3 * i / (k - 1) for i in range(k)]


def _tier(q, t):
    if not q["times_shown"]:
        return 1
    due = (q["next_due"] or "") <= t
    if due and q["last_correct"] == 0:
        return 0
    return 2 if due else 3


def _pick_category(conn, cat, k, used, state, rng, t):
    if k <= 0:
        return []
    level = get_level(conn, cat)
    rows = conn.execute("SELECT * FROM questions WHERE category=?", (cat,)).fetchall()
    # yanlış yapılan soru seviyeden çok zorsa hemen geri getirilmez (moral koruması); normal tekrar sırasına girer
    cands = [(r, 2 if (_tier(r, t) == 0 and r["difficulty"] > level + 0.7) else _tier(r, t)) for r in rows if r["id"] not in used]
    picked, deferred, wrong_cap = [], set(), max(1, math.ceil(k * 0.4))
    wrong_used = 0

    def take(q):
        if q["qtype"] == "parent_task":
            if state["parent"] >= MAX_PARENT_TASKS:
                return False
            state["parent"] += 1
        picked.append(q)
        used.add(q["id"])
        return True

    for off in _ramp(k):
        tgt = level + off
        ordered = sorted((c for c in cands if c[0]["id"] not in used),
                         key=lambda c: (abs(c[0]["difficulty"] - tgt) + TIER_PENALTY[c[1]] + rng.random() * 0.6,
                                        c[0]["last_shown"] or ""))
        for q, tr in ordered:
            if tr == 0 and wrong_used >= wrong_cap:
                deferred.add(q["id"])
                continue
            if take(q):
                if tr == 0:
                    wrong_used += 1
                break
    for q, tr in cands:  # soru sayısı eksik kalmasın
        if len(picked) >= k:
            break
        if q["id"] in deferred and q["id"] not in used:
            take(q)
    return picked


def _split(k, n, rng):
    base = [k // n] * n
    for i in rng.sample(range(n), k % n):
        base[i] += 1
    return base


def _pick_group(conn, cats, k, used, state, rng, t):
    quota = _split(k, len(cats), rng)
    out = []
    for c, q in zip(cats, quota):
        out += _pick_category(conn, c, q, used, state, rng, t)
    short = k - len(out)
    if short > 0:  # eksik kalırsa diğer kategorilerden tamamla
        for c in rng.sample(cats, len(cats)):
            out += _pick_category(conn, c, short, used, state, rng, t)
            short = k - len(out)
            if short <= 0:
                break
    return out


def pick_questions(conn, mode, world=None, rng=None):
    rng = rng or random.Random()
    t, used, state = now(), set(), {"parent": 0}
    if mode == "world":
        cats = WORLDS[world]["cats"]
        return _pick_group(conn, cats, 5, used, state, rng, t)
    groups = [sorted(_pick_group(conn, cats, k, used, state, rng, t), key=lambda q: q["difficulty"])  # kolaydan zora
              for cats, k in DAILY_GROUPS]
    out = []
    for i in range(max(len(g) for g in groups)):  # gruplar arası karıştır: sıkıcı olmasın
        for g in groups:
            if i < len(g):
                out.append(g[i])
    if len(out) < 15:  # bir grup yetmediyse tüm havuzdan tamamla
        out += _pick_group(conn, list(CATEGORY_NAMES), 15 - len(out), used, state, rng, t)
    return out


FIXED_ORDER_WORDS = {"aynı", "farklı", "evet", "hayır", "doğru", "yanlış", "yukarı", "aşağı", "birinci", "ikinci", "üçüncü",
                     "kalın", "ince", "hızlı", "yavaş", "yüksek", "alçak", "ilk", "son", "kısa", "uzun", "yok"}


def _serve_options(q, rng=None):
    """Seçenek sırası her gösterimde karışır; Aynı/Farklı gibi sabit sıralı kümeler korunur."""
    opts = jload(q["options"], [])
    if q["qtype"] != "mcq" or len(opts) < 3:
        return opts
    low = [str(o).strip().lower() for o in opts]
    if any(w.split()[0].rstrip(".,") in FIXED_ORDER_WORDS or w[:2] in ("1.", "2.", "3.") for w in low if w):
        return opts
    out = list(opts)
    (rng or random).shuffle(out)
    return out


def public_question(q):
    """İstemciye giden soru: doğru cevap ve çözüm gizlidir."""
    return {"id": q["id"], "category": q["category"], "category_name": CATEGORY_NAMES[q["category"]],
            "subskill": q["subskill"], "difficulty": q["difficulty"], "text": q["text"], "visual": q["visual"],
            "media": jload(q["media"], {}), "options": _serve_options(q), "qtype": q["qtype"], "world": q["world"]}


def create_session(conn, mode, world=None, rng=None):
    qs = pick_questions(conn, mode, world, rng)
    cur = conn.execute("INSERT INTO sessions(started_at,mode,world,total) VALUES(?,?,?,?)", (now(), mode, world, len(qs)))
    sid = cur.lastrowid
    for i, q in enumerate(qs):
        conn.execute("INSERT INTO answers(session_id,question_id,position,category) VALUES(?,?,?,?)", (sid, q["id"], i, q["category"]))
    conn.commit()
    return sid, [public_question(q) for q in qs]


# ------------------------------------------------------------ değerlendirme
def grade(q, answer):
    """True / False / None (otomatik değerlendirilemez)."""
    t = q["qtype"]
    if t == "parent_task":
        return None
    if t in ("mcq", "find_note"):
        return str(answer).strip() == str(q["correct"]).strip()
    if t == "melody_repeat":
        got = ",".join(answer) if isinstance(answer, list) else str(answer)
        return got == q["correct"]
    if t == "rhythm_echo":
        return grade_rhythm(q["correct"], answer)
    return None


def grade_rhythm(correct, taps):
    """Dokunma zamanlarını (ms) beklenen ritimle karşılaştırır; tempo farkını tolere eder."""
    try:
        beats = [float(x) for x in correct.split(",")]
        taps = sorted(float(x) for x in taps)
    except Exception:
        return False
    if len(taps) != len(beats):
        return False
    exp = beats[:-1]
    got = [b - a for a, b in zip(taps, taps[1:])]
    if not exp or sum(got) <= 0:
        return False
    scale = sum(got) / sum(exp)
    return all(abs(g / scale - e) <= RHYTHM_TOLERANCE for g, e in zip(got, exp))


def _review_interval_days(streak):
    return REVIEW_DAYS[min(max(streak, 1), len(REVIEW_DAYS)) - 1]


def update_question_stats(conn, qid, correct):
    q = conn.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone()
    t = datetime.now()
    midnight = lambda days: datetime.combine((t + timedelta(days=days)).date(), datetime.min.time())  # gün bazlı vade
    if correct:
        streak = (q["streak"] or 0) + 1
        due = midnight(_review_interval_days(streak))
        conn.execute("UPDATE questions SET times_correct=times_correct+1,streak=?,last_correct=1,next_due=? WHERE id=?",
                     (streak, due.isoformat(timespec="seconds"), qid))
    else:
        due = midnight(1)
        conn.execute("UPDATE questions SET times_wrong=times_wrong+1,streak=0,last_correct=0,next_due=? WHERE id=?",
                     (due.isoformat(timespec="seconds"), qid))


def answer_question(conn, sid, qid, answer=None, time_ms=0, parent=None):
    """Cevabı işler. parent: {"text":..., "verdict": "correct"|"wrong"|"pending"} (ebeveyn destekli)."""
    a = conn.execute("SELECT * FROM answers WHERE session_id=? AND question_id=?", (sid, qid)).fetchone()
    if a is None:
        raise KeyError("Bu soru bu testte yok")
    q = conn.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone()
    time_ms = max(0, min(int(time_ms or 0), 180000))
    t = now()
    if a["final"]:
        raise ValueError("Bu soru zaten cevaplandı")
    first = a["attempts"] == 0

    def reveal():
        return {"correct_answer": q["correct"], "explanation": q["explanation"]}

    # ---- ebeveyn destekli / ebeveyn değerlendirmeli cevap
    if parent is not None or q["qtype"] == "parent_task":
        parent = parent or {}
        verdict = parent.get("verdict", "pending")
        text = (parent.get("text") or "").strip()
        is_c = {"correct": 1, "wrong": 0}.get(verdict)
        status = "parent_graded" if is_c is not None else "pending_parent"
        conn.execute("""UPDATE answers SET status=?,given=?,parent_text=?,is_correct=?,attempts=attempts+1,final=1,
                        time_ms=time_ms+?,answered_at=? WHERE id=?""",
                     (status, "(ebeveyn)", text, is_c, time_ms, t, a["id"]))
        if first:
            conn.execute("UPDATE questions SET times_shown=times_shown+1,last_shown=? WHERE id=?", (t, qid))
        if is_c is not None:
            update_question_stats(conn, qid, bool(is_c))
        else:  # değerlendirme bekleyen görev günlerce tekrar seçilmesin
            conn.execute("UPDATE questions SET next_due=? WHERE id=?", ((datetime.now() + timedelta(days=7)).isoformat(timespec="seconds"), qid))
        conn.commit()
        refresh_session(conn, sid)
        return {"final": True, "status": status, "correct": None if is_c is None else bool(is_c), **reveal()}

    ok = grade(q, answer)
    given = json.dumps(answer, ensure_ascii=False) if isinstance(answer, (list, dict)) else str(answer)
    if first:
        conn.execute("UPDATE questions SET times_shown=times_shown+1,last_shown=? WHERE id=?", (t, qid))
        update_question_stats(conn, qid, ok)
        if ok is not None:
            update_level(conn, q["category"], ok, q["difficulty"])
        can_retry = (not ok) and q["qtype"] in RETRY_TYPES
        conn.execute("""UPDATE answers SET status='auto',given=?,is_correct=?,attempts=1,final=?,time_ms=time_ms+?,answered_at=? WHERE id=?""",
                     (given, 1 if ok else 0, 0 if can_retry else 1, time_ms, t, a["id"]))
        conn.commit()
        refresh_session(conn, sid)
        if can_retry:
            return {"final": False, "retry": True, "correct": False}
        return {"final": True, "correct": ok, "first_try": ok, **reveal()}
    # ikinci deneme
    conn.execute("""UPDATE answers SET attempts=attempts+1,final=1,solved_on_retry=?,time_ms=time_ms+?,answered_at=? WHERE id=?""",
                 (1 if ok else 0, time_ms, t, a["id"]))
    conn.commit()
    refresh_session(conn, sid)
    return {"final": True, "correct": ok, "first_try": False, "solved_on_retry": ok, **reveal()}


def grade_pending(conn, answer_id, verdict, text=None):
    """Ebeveyn paneli: bekleyen ses/yaratıcılık görevini sonradan değerlendirir."""
    a = conn.execute("SELECT * FROM answers WHERE id=?", (answer_id,)).fetchone()
    if a is None or a["status"] not in ("pending_parent", "parent_graded"):
        raise KeyError("Cevap bulunamadı")
    is_c = {"correct": 1, "wrong": 0}[verdict]
    was_graded = a["is_correct"] is not None
    if was_graded and a["is_correct"] != is_c:  # önceki değerlendirmeyi düzelt
        conn.execute("UPDATE questions SET times_correct=times_correct-?,times_wrong=times_wrong-? WHERE id=?",
                     (1 if a["is_correct"] == 1 else 0, 1 if a["is_correct"] == 0 else 0, a["question_id"]))
        update_question_stats(conn, a["question_id"], bool(is_c))
    elif not was_graded:
        update_question_stats(conn, a["question_id"], bool(is_c))
    conn.execute("UPDATE answers SET is_correct=?,status='parent_graded',parent_text=COALESCE(?,parent_text) WHERE id=?",
                 (is_c, (text or None), answer_id))
    conn.commit()
    refresh_session(conn, a["session_id"])
    return True


def abandon_session(conn, sid):
    """Hiç cevap verilmeden çıkılan oturumu siler (boş kayıt birikmesin). Cevaplı oturuma dokunmaz."""
    n = conn.execute("SELECT COUNT(*) n FROM answers WHERE session_id=? AND answered_at IS NOT NULL", (sid,)).fetchone()["n"]
    if n:
        return False
    conn.execute("DELETE FROM answers WHERE session_id=?", (sid,))
    conn.execute("DELETE FROM sessions WHERE id=?", (sid,))
    conn.commit()
    return True


# --------------------------------------------------------------- oturum özeti
def answer_stars(a):
    if a["solved_on_retry"]:  # ilk deneme yanlış, ikinci denemede bulundu
        return 1
    return 2 if a["is_correct"] == 1 else 0


def refresh_session(conn, sid, finish=False):
    rows = conn.execute("SELECT * FROM answers WHERE session_id=?", (sid,)).fetchall()
    total = len(rows)
    correct = sum(1 for r in rows if r["is_correct"] == 1)
    wrong = sum(1 for r in rows if r["is_correct"] == 0)
    pending = sum(1 for r in rows if r["status"] == "pending_parent")
    skipped = sum(1 for r in rows if r["status"] == "open")
    graded = correct + wrong
    pct = round(100.0 * correct / graded, 1) if graded else None
    stars = sum(answer_stars(r) for r in rows)
    s = conn.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
    dur = sum(r["time_ms"] or 0 for r in rows) // 1000
    fin = s["finished_at"] or (now() if finish else None)
    conn.execute("""UPDATE sessions SET total=?,correct=?,wrong=?,pending=?,skipped=?,pct=?,stars=?,duration_s=?,finished_at=? WHERE id=?""",
                 (total, correct, wrong, pending, skipped, pct, stars, dur, fin, sid))
    conn.commit()


def session_result(conn, sid):
    s = conn.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
    if s is None:
        raise KeyError("Test bulunamadı")
    rows = conn.execute("""SELECT a.*, q.text, q.visual, q.options, q.correct AS qcorrect, q.explanation, q.qtype, q.subskill, q.media
                           FROM answers a JOIN questions q ON q.id=a.question_id WHERE a.session_id=? ORDER BY a.position""", (sid,)).fetchall()
    cats = {}
    for r in rows:
        c = cats.setdefault(r["category"], {"category": r["category"], "name": CATEGORY_NAMES[r["category"]], "correct": 0, "total": 0, "pending": 0})
        if r["is_correct"] is not None:
            c["total"] += 1
            c["correct"] += r["is_correct"]
        elif r["status"] == "pending_parent":
            c["pending"] += 1
    for c in cats.values():
        c["pct"] = round(100.0 * c["correct"] / c["total"], 1) if c["total"] else None

    def item(r):
        hide = r["status"] == "open"  # cevaplanmamış sorunun cevabı sızmasın
        return {"answer_id": r["id"], "question_id": r["question_id"], "text": r["text"], "visual": r["visual"], "qtype": r["qtype"],
                "category_name": CATEGORY_NAMES[r["category"]], "given": r["given"], "parent_text": r["parent_text"],
                "correct_answer": None if hide else r["qcorrect"], "explanation": None if hide else r["explanation"], "time_s": round((r["time_ms"] or 0) / 1000, 1),
                "attempts": r["attempts"], "options": jload(r["options"], [])}

    prev = conn.execute("""SELECT pct, finished_at FROM sessions WHERE id<? AND finished_at IS NOT NULL AND pct IS NOT NULL
                           ORDER BY id DESC""", (sid,)).fetchall()
    last_prev = prev[0]["pct"] if prev else None
    avg_prev = round(sum(p["pct"] for p in prev) / len(prev), 1) if prev else None
    hist = conn.execute("""SELECT id, pct, started_at FROM sessions WHERE finished_at IS NOT NULL AND pct IS NOT NULL AND id<=?
                           ORDER BY id DESC LIMIT 10""", (sid,)).fetchall()[::-1]
    before = {b["id"] for b in compute_badges(conn, sid - 1)}
    new_badges = [b for b in compute_badges(conn, sid) if b["id"] not in before]
    return {
        "session": dict(s), "categories": list(cats.values()),
        "wrong": [item(r) for r in rows if r["is_correct"] == 0],
        "pending": [item(r) for r in rows if r["status"] == "pending_parent"],
        "skipped": [item(r) for r in rows if r["status"] == "open"],
        "comparison": {"last_pct": last_prev, "avg_pct": avg_prev,
                       "diff_last": None if (last_prev is None or s["pct"] is None) else round(s["pct"] - last_prev, 1),
                       "diff_avg": None if (avg_prev is None or s["pct"] is None) else round(s["pct"] - avg_prev, 1)},
        "history": [{"id": h["id"], "pct": h["pct"], "date": h["started_at"][:10]} for h in hist],
        "new_badges": new_badges,
    }


# ------------------------------------------------------------------ rozetler
def compute_badges(conn, max_sid=None):
    cond, args = ("AND a.session_id<=?", (max_sid,)) if max_sid is not None else ("", ())
    rows = conn.execute("SELECT a.category, a.is_correct, a.solved_on_retry FROM answers a WHERE 1=1 %s" % cond, args).fetchall()
    stars = sum(answer_stars(r) for r in rows)
    by_cat = {}
    for r in rows:
        if r["is_correct"] == 1:
            by_cat[r["category"]] = by_cat.get(r["category"], 0) + 1
    scond, sargs = ("AND id<=?", (max_sid,)) if max_sid is not None else ("", ())
    sess = conn.execute("SELECT * FROM sessions WHERE finished_at IS NOT NULL %s" % scond, sargs).fetchall()
    perfect = any((s["correct"] + s["wrong"]) >= 10 and s["wrong"] == 0 for s in sess)
    days = sorted({s["started_at"][:10] for s in sess})
    streak = best = 0
    prev = None
    for d in days:
        dd = date.fromisoformat(d)
        streak = streak + 1 if prev and (dd - prev).days == 1 else 1
        best = max(best, streak)
        prev = dd
    music = sum(by_cat.get(c, 0) for c in MUSIC_CATS)
    defs = [
        ("ilk_gorev", "🚀", "İlk Görev", "İlk testini tamamladın!", len(sess) >= 1),
        ("yildiz_10", "⭐", "Yıldız Avcısı", "10 yıldız topladın", stars >= 10),
        ("yildiz_50", "🌟", "Yıldız Ustası", "50 yıldız topladın", stars >= 50),
        ("yildiz_150", "💫", "Yıldız Kralı", "150 yıldız topladın", stars >= 150),
        ("mukemmel", "🏆", "Mükemmel Test", "Bir testte hiç yanlış yapmadın", perfect),
        ("muzik_kasifi", "🎵", "Müzik Kaşifi", "Müzikte 10 doğru cevap", music >= 10),
        ("mantik_dehasi", "🧩", "Mantık Dehası", "Mantık ve örüntüde 10 doğru", by_cat.get("mantik_oruntu", 0) >= 10),
        ("gorsel_kartal", "🦅", "Görsel Kartal", "Görsel algıda 10 doğru", by_cat.get("gorsel_algi", 0) >= 10),
        ("hafiza_ustasi", "🧠", "Hafıza Ustası", "Hafıza ve dikkatte 10 doğru", by_cat.get("hafiza_dikkat", 0) >= 10),
        ("kesif_kaptani", "🔭", "Keşif Kaptanı", "Problem çözmede 10 doğru", by_cat.get("problem_cozme", 0) >= 10),
        ("uc_gun", "🔥", "Ateşli Kaşif", "Üst üste 3 gün görev yaptın", best >= 3),
    ]
    return [{"id": i, "emoji": e, "name": n, "desc": d} for i, e, n, d, ok in defs if ok]


def all_badge_defs():
    return [
        ("ilk_gorev", "🚀", "İlk Görev"), ("yildiz_10", "⭐", "Yıldız Avcısı"), ("yildiz_50", "🌟", "Yıldız Ustası"),
        ("yildiz_150", "💫", "Yıldız Kralı"), ("mukemmel", "🏆", "Mükemmel Test"), ("muzik_kasifi", "🎵", "Müzik Kaşifi"),
        ("mantik_dehasi", "🧩", "Mantık Dehası"), ("gorsel_kartal", "🦅", "Görsel Kartal"), ("hafiza_ustasi", "🧠", "Hafıza Ustası"),
        ("kesif_kaptani", "🔭", "Keşif Kaptanı"), ("uc_gun", "🔥", "Ateşli Kaşif"),
    ]


# -------------------------------------------------------------- ana ekran
def daily_minutes(conn, days=7):
    out = []
    today = date.today()
    for i in range(days - 1, -1, -1):
        d = (today - timedelta(days=i)).isoformat()
        r = conn.execute("SELECT COALESCE(SUM(time_ms),0) AS ms, COUNT(*) AS n FROM answers WHERE substr(answered_at,1,10)=?", (d,)).fetchone()
        out.append({"date": d, "minutes": round(r["ms"] / 60000.0, 1), "answers": r["n"]})
    return out


def home_summary(conn):
    rows = conn.execute("SELECT is_correct, solved_on_retry FROM answers").fetchall()
    stars = sum(answer_stars(r) for r in rows)
    badges = compute_badges(conn)
    have = {b["id"] for b in badges}
    worlds = []
    for wid, w in WORLDS.items():
        r = conn.execute("""SELECT COUNT(*) n, COALESCE(SUM(is_correct),0) c FROM answers a WHERE is_correct IS NOT NULL
                            AND category IN (%s)""" % ",".join("?" * len(w["cats"])), w["cats"]).fetchone()
        worlds.append({"id": wid, "name": w["name"], "emoji": w["emoji"], "desc": w["desc"], "answered": r["n"],
                       "pct": round(100.0 * r["c"] / r["n"]) if r["n"] else None})
    today = daily_minutes(conn, 1)[0]
    last = conn.execute("SELECT pct FROM sessions WHERE finished_at IS NOT NULL AND pct IS NOT NULL ORDER BY id DESC LIMIT 1").fetchone()
    done = conn.execute("SELECT COUNT(*) n FROM sessions WHERE finished_at IS NOT NULL").fetchone()["n"]
    return {"stars": stars, "worlds": worlds, "today_minutes": today["minutes"], "goal_minutes": 30,
            "badges": [{"id": i, "emoji": e, "name": n, "earned": i in have} for i, e, n in all_badge_defs()],
            "last_pct": last["pct"] if last else None, "sessions_done": done}


# ----------------------------------------------------------- ebeveyn raporu
def parent_report(conn):
    fin = conn.execute("SELECT * FROM sessions WHERE finished_at IS NOT NULL ORDER BY id").fetchall()
    graded = [s for s in fin if s["pct"] is not None]
    daily_g = [s for s in graded if s["mode"] == "daily"]
    cat_rows = conn.execute("""SELECT category, COUNT(*) n, SUM(is_correct) c, AVG(time_ms) t,
        SUM(CASE WHEN attempts>1 THEN 1 ELSE 0 END) retried, SUM(CASE WHEN solved_on_retry=1 THEN 1 ELSE 0 END) fixed
        FROM answers WHERE is_correct IS NOT NULL GROUP BY category""").fetchall()
    cats = []
    for r in cat_rows:
        cats.append({"category": r["category"], "name": CATEGORY_NAMES[r["category"]], "answered": r["n"], "correct": r["c"] or 0,
                     "pct": round(100.0 * (r["c"] or 0) / r["n"], 1), "avg_time_s": round((r["t"] or 0) / 1000, 1),
                     "retried": r["retried"] or 0, "fixed_on_retry": r["fixed"] or 0})
    for c in cats:
        c["level"] = round(get_level(conn, c["category"]), 1)
    known = {c["category"] for c in cats}
    for c, n in CATEGORY_NAMES.items():
        if c not in known:
            cats.append({"category": c, "name": n, "answered": 0, "correct": 0, "pct": None, "avg_time_s": 0, "retried": 0, "fixed_on_retry": 0,
                         "level": round(get_level(conn, c), 1)})
    sub_rows = conn.execute("""SELECT q.subskill sk, a.category cat, COUNT(*) n, SUM(a.is_correct) c FROM answers a JOIN questions q ON q.id=a.question_id
        WHERE a.is_correct IS NOT NULL GROUP BY q.subskill, a.category""").fetchall()
    subs = [{"subskill": r["sk"], "name": CATEGORY_NAMES[r["cat"]], "answered": r["n"], "pct": round(100.0 * (r["c"] or 0) / r["n"], 1)} for r in sub_rows if r["n"] >= 3]
    type_rows = conn.execute("""SELECT q.qtype qt, COUNT(*) n, SUM(a.is_correct) c, AVG(a.time_ms) t FROM answers a JOIN questions q ON q.id=a.question_id
        WHERE a.is_correct IS NOT NULL GROUP BY q.qtype""").fetchall()
    types = [{"qtype": r["qt"], "answered": r["n"], "pct": round(100.0 * (r["c"] or 0) / r["n"], 1), "avg_time_s": round((r["t"] or 0) / 1000, 1)} for r in type_rows]
    ranked = [c for c in cats if c["answered"] >= 3]
    strong = sorted([c for c in ranked if c["pct"] >= 75], key=lambda c: -c["pct"])
    weak = sorted([c for c in ranked if c["pct"] < 60], key=lambda c: c["pct"])
    daily = daily_minutes(conn, 7)
    weeks = []
    today = date.today()
    for w in range(3, -1, -1):
        end, start = today - timedelta(days=7 * w), today - timedelta(days=7 * w + 6)
        r = conn.execute("SELECT COALESCE(SUM(time_ms),0) ms, COUNT(DISTINCT substr(answered_at,1,10)) days FROM answers WHERE substr(answered_at,1,10) BETWEEN ? AND ?",
                         (start.isoformat(), end.isoformat())).fetchone()
        weeks.append({"from": start.isoformat(), "to": end.isoformat(), "minutes": round(r["ms"] / 60000.0, 1), "active_days": r["days"]})
    pending = conn.execute("SELECT COUNT(*) n FROM answers WHERE status='pending_parent'").fetchone()["n"]
    tot = conn.execute("SELECT COUNT(*) n, COALESCE(SUM(time_ms),0) ms FROM answers WHERE answered_at IS NOT NULL").fetchone()
    return {
        # ortalama: tüm cevapların birleşik doğruluğu (5 soruluk görev 15 soruluk ile eşit ağırlıkta sayılmaz);
        # son/en iyi: yalnızca günlük 15 soruluk testler (gezegen görevi yüzdeleri 20'şer sıçrar)
        "overview": {"sessions": len(fin),
                     "avg_pct": round(100.0 * sum(s["correct"] for s in graded) / sum(s["correct"] + s["wrong"] for s in graded), 1) if graded else None,
                     "last_pct": (daily_g or graded)[-1]["pct"] if graded else None,
                     "best_pct": max((s["pct"] for s in (daily_g or graded)), default=None),
                     "answered": tot["n"], "total_minutes": round(tot["ms"] / 60000.0, 1), "pending": pending},
        "categories": cats, "subskills": sorted(subs, key=lambda s: s["pct"]), "types": types, "strong": strong, "weak": weak,
        "daily": daily, "weekly": weeks,
        "growth": [{"id": s["id"], "pct": s["pct"], "date": s["started_at"][:10], "mode": s["mode"]} for s in graded][-20:],
    }
