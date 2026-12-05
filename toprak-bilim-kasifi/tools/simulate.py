# -*- coding: utf-8 -*-
"""Simülasyon: N gün boyunca günlük test; zorluk eğrisi, tekrar ve çeşitlilik ölçer.
Kullanım: python tools/simulate.py [gün] [beceri(1-5)]"""
import os
import random
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import db  # noqa: E402
import engine  # noqa: E402


def main(days=30, skill=2.6, seed=7):
    rng = random.Random(seed)
    conn = db.connect(os.path.join(tempfile.mkdtemp(), "sim.db"))
    db.init_db(conn)
    prev, seen, rows = set(), set(), []
    worst_run = 0
    for d in range(days):
        sid, qs = engine.create_session(conn, "daily", rng=rng)
        ids = [q["id"] for q in qs]
        overlap = len(prev & set(ids))
        new = len(set(ids) - seen)
        seen |= set(ids)
        prev = set(ids)
        run = cor = 0
        diffs = [q["difficulty"] for q in qs]
        for q in qs:
            p = max(0.1, min(0.95, 0.5 + 0.3 * (skill - q["difficulty"]) + 0.05))
            ok = rng.random() < p
            cor += ok
            run = 0 if ok else run + 1
            worst_run = max(worst_run, run)
            ans = conn.execute("SELECT correct FROM questions WHERE id=?", (q["id"],)).fetchone()["correct"]
            if q["qtype"] == "parent_task":
                engine.answer_question(conn, sid, q["id"], parent={"verdict": "correct" if ok else "wrong"})
            elif q["qtype"] == "mcq":
                wrong = next((o for o in q["options"] if o != ans), "x")
                r = engine.answer_question(conn, sid, q["id"], ans if ok else wrong)
                if not r["final"]:
                    engine.answer_question(conn, sid, q["id"], wrong)
            else:
                r = engine.answer_question(conn, sid, q["id"], ans if ok else "?")
                if not r.get("final"):
                    engine.answer_question(conn, sid, q["id"], "?")
        engine.refresh_session(conn, sid, finish=True)
        lv = sum(engine.get_level(conn, c) for c in engine.CATEGORY_NAMES) / 6
        rows.append((d + 1, overlap, new, cor, sum(diffs) / 15, lv))
    print("gün  önceki-testle-ortak  yeni  doğru/15  ort.zorluk  ort.seviye")
    for r in rows[:: max(1, days // 15)]:
        print("%3d  %10d  %8d  %6d  %9.2f  %9.2f" % r)
    print("toplam farklı soru:", len(seen), "/ günlük ortalama ortak:", sum(r[1] for r in rows) / len(rows),
          "/ en uzun üst üste yanlış:", worst_run, "/ ort. doğru: %.1f" % (sum(r[3] for r in rows) / len(rows)))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 30, float(sys.argv[2]) if len(sys.argv) > 2 else 2.6)
