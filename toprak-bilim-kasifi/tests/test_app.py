# -*- coding: utf-8 -*-
"""Toprak Bilim Kaşifi V1 otomatik testleri.  Çalıştırma:  python -m unittest discover -s tests -v"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import db  # noqa: E402
import engine  # noqa: E402
from app import create_app  # noqa: E402
from questions_seed import QUESTIONS  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "t.db")
        self.app = create_app(self.path)
        self.c = self.app.test_client()

    def correct_answer(self, qid):
        conn = db.connect(self.path)
        q = conn.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone()
        conn.close()
        return q

    def play(self, mode="daily", world=None, right=True):
        r = self.c.post("/api/sessions", json={"mode": mode, "world": world}).get_json()
        sid, out = r["session_id"], []
        for q in r["questions"]:
            row = self.correct_answer(q["id"])
            if row["qtype"] == "parent_task":
                continue
            if row["qtype"] == "melody_repeat":
                ans = row["correct"].split(",") if right else ["C4"] * len(row["correct"].split(","))
            elif row["qtype"] == "rhythm_echo":
                beats = [float(b) for b in row["correct"].split(",")]
                t, taps = 0, []
                for b in beats:
                    taps.append(t * 600)
                    t += b
                ans = taps if right else [0, 100, 200]
            else:
                ans = row["correct"] if right else "yanlış-cevap"
            res = self.c.post("/api/sessions/%d/answer" % sid, json={"question_id": q["id"], "answer": ans, "time_ms": 4000}).get_json()
            if not res["final"]:  # ikinci deneme
                res = self.c.post("/api/sessions/%d/answer" % sid, json={"question_id": q["id"], "answer": "yanlış-cevap", "time_ms": 1000}).get_json()
            out.append((q["id"], res))
        return sid, r["questions"], out


class QuestionBank(Base):
    def test_minimum_100_questions_seeded(self):
        conn = db.connect(self.path)
        self.assertGreaterEqual(conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0], 100)

    def test_ids_unique_and_fields_present(self):
        ids = [q["id"] for q in QUESTIONS]
        self.assertEqual(len(ids), len(set(ids)))
        for q in QUESTIONS:
            for f in ("category", "subskill", "grade", "difficulty", "text", "explanation", "qtype"):
                self.assertTrue(q[f] not in (None, ""), (q["id"], f))
            self.assertIn(q["difficulty"], (1, 2, 3, 4, 5))
            if q["qtype"] == "mcq":
                self.assertIn(q["correct"], q["options"], q["id"])
                self.assertEqual(len(set(q["options"])), len(q["options"]), q["id"])
                self.assertGreaterEqual(len(q["options"]), 2)

    def test_every_category_has_questions(self):
        cats = {q["category"] for q in QUESTIONS}
        self.assertEqual(cats, set(engine.CATEGORY_NAMES))

    def test_reseed_keeps_history(self):
        sid, _, _ = self.play()
        conn = db.connect(self.path)
        shown = conn.execute("SELECT SUM(times_shown) FROM questions").fetchone()[0]
        db.init_db(conn)
        self.assertEqual(shown, conn.execute("SELECT SUM(times_shown) FROM questions").fetchone()[0])
        self.assertGreaterEqual(shown, 1)


class Selection(Base):
    def test_daily_has_15_unique_with_balance(self):
        r = self.c.post("/api/sessions", json={"mode": "daily"}).get_json()
        qs = r["questions"]
        self.assertEqual(len(qs), 15)
        self.assertEqual(len({q["id"] for q in qs}), 15)
        cats = [q["category"] for q in qs]
        self.assertEqual(sum(c == "mantik_oruntu" for c in cats), 5)
        self.assertEqual(sum(c in ("gorsel_algi", "problem_cozme") for c in cats), 5)
        self.assertEqual(sum(c in ("muzik_ritim", "isitsel_hafiza", "hafiza_dikkat") for c in cats), 5)
        for q in qs:
            self.assertNotIn("correct", q)
            self.assertNotIn("explanation", q)

    def test_no_repeats_across_consecutive_tests(self):
        seen = set()
        for _ in range(6):  # 6 x 15 = 90 soru, havuz 100'den büyük
            sid, qs, _ = self.play()
            # cevaplanmayan ebeveyn görevleri hariç (test onları cevaplamıyor)
            ids = {q["id"] for q in qs if q["qtype"] != "parent_task"}
            self.assertFalse(ids & seen, "Aynı soru tekrar çıktı")
            seen |= ids

    def test_world_mission_5_questions_in_world(self):
        for w, info in engine.WORLDS.items():
            r = self.c.post("/api/sessions", json={"mode": "world", "world": w}).get_json()
            self.assertEqual(len(r["questions"]), 5)
            for q in r["questions"]:
                self.assertIn(q["category"], info["cats"])

    def test_parent_tasks_capped(self):
        for _ in range(8):
            r = self.c.post("/api/sessions", json={"mode": "daily"}).get_json()
            self.assertLessEqual(sum(q["qtype"] == "parent_task" for q in r["questions"]), engine.MAX_PARENT_TASKS)

    def test_wrong_questions_return_after_due(self):
        sid, qs, out = self.play(right=False)
        conn = db.connect(self.path)
        wrong_id = out[0][0]
        conn.execute("UPDATE questions SET next_due='2000-01-01T00:00:00' WHERE id=?", (wrong_id,))
        conn.commit()
        tier = engine._tier(conn.execute("SELECT * FROM questions WHERE id=?", (wrong_id,)).fetchone(), db.now())
        self.assertEqual(tier, 0)  # yanlış yapılan ve tekrar zamanı gelen: öncelikli

    def test_invalid_session_request(self):
        self.assertEqual(self.c.post("/api/sessions", json={"mode": "x"}).status_code, 400)
        self.assertEqual(self.c.post("/api/sessions", json={"mode": "world", "world": "yok"}).status_code, 400)


class Scoring(Base):
    def test_all_right_is_100(self):
        sid, qs, out = self.play(right=True)
        res = self.c.post("/api/sessions/%d/finish" % sid, json={}).get_json()
        s = res["session"]
        graded = s["correct"] + s["wrong"]
        self.assertEqual(s["wrong"], 0)
        self.assertEqual(s["correct"], len(out))
        self.assertEqual(s["pct"], 100.0)
        self.assertEqual(s["total"], 15)
        self.assertEqual(s["pending"] + s["skipped"] + graded, 15)
        self.assertGreater(s["stars"], 0)
        self.assertEqual(res["wrong"], [])

    def test_all_wrong_is_0_and_explained(self):
        sid, qs, out = self.play(right=False)
        res = self.c.post("/api/sessions/%d/finish" % sid, json={}).get_json()
        self.assertEqual(res["session"]["pct"], 0.0)
        self.assertEqual(res["session"]["correct"], 0)
        self.assertEqual(len(res["wrong"]), len(out))
        for w in res["wrong"]:
            self.assertTrue(w["explanation"])

    def test_retry_flow_and_first_attempt_counts(self):
        r = self.c.post("/api/sessions", json={"mode": "daily"}).get_json()
        sid = r["session_id"]
        q = next(x for x in r["questions"] if x["qtype"] == "mcq")
        row = self.correct_answer(q["id"])
        wrong = next(o for o in q["options"] if o != row["correct"])
        a1 = self.c.post("/api/sessions/%d/answer" % sid, json={"question_id": q["id"], "answer": wrong, "time_ms": 3000}).get_json()
        self.assertTrue(a1["retry"] and not a1["final"])
        self.assertNotIn("correct_answer", a1)  # ilk yanlışta cevap açıklanmaz
        a2 = self.c.post("/api/sessions/%d/answer" % sid, json={"question_id": q["id"], "answer": row["correct"], "time_ms": 2000}).get_json()
        self.assertTrue(a2["final"] and a2["correct"] and a2["solved_on_retry"])
        res = self.c.post("/api/sessions/%d/finish" % sid, json={}).get_json()
        self.assertEqual(res["session"]["wrong"], 1)  # ilk deneme sayılır
        self.assertEqual(res["session"]["stars"], 0 + 1)  # ikinci denemede bulma: 1 yıldız
        again = self.c.post("/api/sessions/%d/answer" % sid, json={"question_id": q["id"], "answer": "x"})
        self.assertEqual(again.status_code, 409)

    def test_rhythm_grading(self):
        self.assertTrue(engine.grade_rhythm("1,1,1,1", [0, 600, 1200, 1800]))
        self.assertTrue(engine.grade_rhythm("1,1,1,1", [0, 900, 1800, 2700]))  # farklı tempo
        self.assertFalse(engine.grade_rhythm("1,1,1,1", [0, 300, 1200, 1500]))  # belirgin biçimde farklı ritim
        self.assertFalse(engine.grade_rhythm("1,1,1,1", [0, 600, 1200]))  # vuruş sayısı tutmuyor
        # çocuk sapması: 600 ms aralık, ±100 ms sapma kabul edilmeli
        self.assertTrue(engine.grade_rhythm("1,0.5,0.5,1,1", [0, 700, 950, 1300, 1950]))

    def test_rhythm_gets_second_chance(self):
        conn = db.connect(self.path)
        sid = engine.create_session(conn, "world", "muzik")[0]
        qid = None
        for r in conn.execute("SELECT question_id FROM answers WHERE session_id=?", (sid,)):
            if conn.execute("SELECT qtype FROM questions WHERE id=?", (r["question_id"],)).fetchone()["qtype"] == "rhythm_echo":
                qid = r["question_id"]
        if qid is None:  # bu çekilişte ritim yok: doğrudan motorla dene
            sid = engine.create_session(conn, "daily")[0]
            conn.execute("UPDATE answers SET question_id='MR-017' WHERE session_id=? AND position=0", (sid,))
            conn.commit()
            qid = "MR-017"
        r1 = engine.answer_question(conn, sid, qid, [0, 50], 1000)
        self.assertTrue(r1["retry"] and not r1["final"])

    def test_abandon_empty_session_only(self):
        conn = db.connect(self.path)
        sid = engine.create_session(conn, "daily")[0]
        self.assertTrue(self.c.post("/api/sessions/%d/abandon" % sid, json={}).get_json()["deleted"])
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 0)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM answers").fetchone()[0], 0)
        sid2, qs, out = self.play()
        self.assertFalse(self.c.post("/api/sessions/%d/abandon" % sid2, json={}).get_json()["deleted"])  # cevaplı oturum silinmez

    def test_parent_task_can_be_deferred_without_password(self):
        conn = db.connect(self.path)
        sid = engine.create_session(conn, "daily")[0]
        conn.execute("UPDATE answers SET question_id='PC-026' WHERE session_id=? AND position=0", (sid,))
        conn.commit()
        res = self.c.post("/api/sessions/%d/answer" % sid, json={"question_id": "PC-026", "time_ms": 2000}).get_json()
        self.assertEqual(res["status"], "pending_parent")

    def test_unknown_question_404(self):
        sid = self.c.post("/api/sessions", json={"mode": "daily"}).get_json()["session_id"]
        self.assertEqual(self.c.post("/api/sessions/%d/answer" % sid, json={"question_id": "XX-999", "answer": "a"}).status_code, 404)

    def test_comparison_with_previous(self):
        s1, _, _ = self.play(right=False)
        self.c.post("/api/sessions/%d/finish" % s1, json={})
        s2, _, _ = self.play(right=True)
        res = self.c.post("/api/sessions/%d/finish" % s2, json={}).get_json()
        self.assertEqual(res["comparison"]["last_pct"], 0.0)
        self.assertEqual(res["comparison"]["diff_last"], 100.0)
        self.assertEqual(len(res["history"]), 2)
        self.assertTrue(any(c["pct"] == 100.0 for c in res["categories"]))


class ParentFlow(Base):
    def login(self):
        r = self.c.post("/api/parent/setup", json={"password": "abcd"})
        self.assertEqual(r.status_code, 200)
        return {"X-Parent-Token": r.get_json()["token"]}

    def test_password_protection(self):
        self.assertEqual(self.c.get("/api/parent/report").status_code, 401)
        self.assertEqual(self.c.post("/api/parent/setup", json={"password": "ab"}).status_code, 400)
        h = self.login()
        self.assertEqual(self.c.post("/api/parent/setup", json={"password": "zzzz"}).status_code, 409)
        self.assertEqual(self.c.post("/api/parent/login", json={"password": "yanlis"}).status_code, 401)
        tok = self.c.post("/api/parent/login", json={"password": "abcd"}).get_json()["token"]
        self.assertEqual(self.c.get("/api/parent/report", headers={"X-Parent-Token": tok}).status_code, 200)
        self.assertEqual(self.c.get("/api/parent/report", headers={"X-Parent-Token": "sahte"}).status_code, 401)
        ch = self.c.post("/api/parent/password", json={"old": "abcd", "new": "yeni1"}, headers=h)
        self.assertEqual(ch.status_code, 200)
        self.assertEqual(self.c.post("/api/parent/login", json={"password": "yeni1"}).status_code, 200)

    def test_child_cannot_self_grade(self):
        r = self.c.post("/api/sessions", json={"mode": "daily"}).get_json()
        q = r["questions"][0]
        res = self.c.post("/api/sessions/%d/answer" % r["session_id"], json={"question_id": q["id"], "parent": {"verdict": "correct"}})
        self.assertEqual(res.status_code, 401)

    def test_parent_assisted_answer_and_pending_report(self):
        h = self.login()
        conn = db.connect(self.path)
        pt = conn.execute("SELECT id FROM questions WHERE qtype='parent_task' LIMIT 2").fetchall()
        sid = engine.create_session(conn, "daily")[0]
        qid = conn.execute("SELECT question_id FROM answers WHERE session_id=? LIMIT 2", (sid,)).fetchall()
        q1, q2 = qid[0]["question_id"], qid[1]["question_id"]
        r1 = self.c.post("/api/sessions/%d/answer" % sid, headers=h, json={"question_id": q1, "parent": {"text": "Sol", "verdict": "correct"}}).get_json()
        self.assertTrue(r1["correct"] and r1["status"] == "parent_graded")
        r2 = self.c.post("/api/sessions/%d/answer" % sid, headers=h, json={"question_id": q2, "parent": {"text": "bilmiyorum", "verdict": "pending"}}).get_json()
        self.assertEqual(r2["status"], "pending_parent")
        fin = self.c.post("/api/sessions/%d/finish" % sid, json={}).get_json()
        self.assertEqual(fin["session"]["pending"], 1)
        self.assertEqual(len(fin["pending"]), 1)
        self.assertEqual(fin["session"]["correct"], 1)
        pend = self.c.get("/api/parent/pending", headers=h).get_json()
        self.assertEqual(len(pend), 1)
        self.c.post("/api/parent/grade", headers=h, json={"answer_id": pend[0]["id"], "verdict": "wrong", "text": "yanlış söyledi"})
        self.assertEqual(self.c.get("/api/parent/pending", headers=h).get_json(), [])
        s = self.c.get("/api/parent/sessions/%d" % sid, headers=h).get_json()["session"]
        self.assertEqual((s["correct"], s["wrong"], s["pending"]), (1, 1, 0))
        self.assertEqual(s["pct"], 50.0)

    def test_report_contents(self):
        h = self.login()
        for _ in range(3):
            sid, _, _ = self.play(right=True)
            self.c.post("/api/sessions/%d/finish" % sid, json={})
        rep = self.c.get("/api/parent/report", headers=h).get_json()
        self.assertEqual(rep["overview"]["sessions"], 3)
        self.assertEqual(rep["overview"]["avg_pct"], 100.0)
        self.assertEqual(len(rep["growth"]), 3)
        self.assertEqual(len(rep["daily"]), 7)
        self.assertTrue(rep["strong"])
        self.assertEqual(rep["weak"], [])
        self.assertGreater(rep["overview"]["total_minutes"], 0)
        qs = self.c.get("/api/parent/questions?category=muzik_ritim", headers=h).get_json()
        self.assertTrue(all(i["category"] == "muzik_ritim" for i in qs["items"]))
        detail = self.c.get("/api/parent/questions/" + qs["items"][0]["id"], headers=h)
        self.assertEqual(detail.status_code, 200)

    def test_home_summary_and_badges(self):
        sid, _, _ = self.play(right=True)
        self.c.post("/api/sessions/%d/finish" % sid, json={})
        home = self.c.get("/api/home").get_json()
        self.assertGreater(home["stars"], 0)
        earned = {b["id"] for b in home["badges"] if b["earned"]}
        self.assertIn("ilk_gorev", earned)
        self.assertGreater(home["today_minutes"], 0)


class Persistence(Base):
    def test_data_survives_restart(self):
        sid, _, _ = self.play(right=True)
        self.c.post("/api/sessions/%d/finish" % sid, json={})
        app2 = create_app(self.path)  # uygulama kapatılıp yeniden açıldı
        c2 = app2.test_client()
        home = c2.get("/api/home").get_json()
        self.assertEqual(home["sessions_done"], 1)
        self.assertGreater(home["stars"], 0)

    def test_backup_and_restore_roundtrip(self):
        h = {"X-Parent-Token": self.c.post("/api/parent/setup", json={"password": "abcd"}).get_json()["token"]}
        for _ in range(2):
            sid, _, _ = self.play(right=True)
            self.c.post("/api/sessions/%d/finish" % sid, json={})
        backup = self.c.get("/api/parent/backup", headers=h)
        self.assertEqual(backup.status_code, 200)
        data = json.loads(backup.data.decode("utf-8"))
        self.assertEqual(len(data["sessions"]), 2)
        # yeni, boş bir kuruluma geri yükle
        other = create_app(os.path.join(self.tmp, "other.db"))
        c2 = other.test_client()
        tok = c2.post("/api/parent/setup", json={"password": "zzzz"}).get_json()["token"]
        r = c2.post("/api/parent/restore", json=data, headers={"X-Parent-Token": tok})
        self.assertEqual(r.get_json()["sessions"], 2)
        self.assertEqual(c2.get("/api/home").get_json()["stars"], self.c.get("/api/home").get_json()["stars"])
        rep = c2.get("/api/parent/report", headers={"X-Parent-Token": tok}).get_json()
        self.assertEqual(rep["overview"]["sessions"], 2)
        # geri yükleme sonrası yeni test geçmişi dikkate almalı: aynı sorular çıkmamalı
        used = {a["question_id"] for a in data["answers"] if a["answered_at"]}
        r2 = c2.post("/api/sessions", json={"mode": "daily"}).get_json()
        self.assertFalse({q["id"] for q in r2["questions"]} & used)

    def test_restore_rejects_garbage(self):
        h = {"X-Parent-Token": self.c.post("/api/parent/setup", json={"password": "abcd"}).get_json()["token"]}
        self.assertEqual(self.c.post("/api/parent/restore", json={"foo": 1}, headers=h).status_code, 400)

    def test_auto_backup_written(self):
        sid, _, _ = self.play()
        self.c.post("/api/sessions/%d/finish" % sid, json={})
        d = os.path.join(self.tmp, "backups")  # veritabanının yanındaki backups klasörü
        files = os.listdir(d)
        self.assertEqual(len(files), 1)
        with open(os.path.join(d, files[0]), encoding="utf-8") as f:
            self.assertEqual(len(json.load(f)["sessions"]), 1)


class Hardening(Base):
    """Alt ajan denetiminden çıkan düzeltmelerin regresyon testleri."""

    def test_always_15_even_if_all_due_wrong(self):
        conn = db.connect(self.path)
        conn.execute("UPDATE questions SET times_shown=1,last_correct=0,next_due='2000-01-01T00:00:00',times_wrong=1")
        conn.commit()
        for _ in range(3):
            r = self.c.post("/api/sessions", json={"mode": "daily"}).get_json()
            self.assertEqual(len(r["questions"]), 15)
        r = self.c.post("/api/sessions", json={"mode": "world", "world": "kesif"}).get_json()
        self.assertEqual(len(r["questions"]), 5)

    def test_pending_task_not_reselected_immediately(self):
        conn = db.connect(self.path)
        sid = engine.create_session(conn, "daily")[0]
        conn.execute("UPDATE answers SET question_id='PC-026' WHERE session_id=? AND position=0", (sid,))
        conn.commit()
        self.c.post("/api/sessions/%d/answer" % sid, json={"question_id": "PC-026", "time_ms": 1000})
        due = conn.execute("SELECT next_due FROM questions WHERE id='PC-026'").fetchone()[0]
        self.assertGreater(due, db.now())

    def test_wrong_due_is_day_based(self):
        conn = db.connect(self.path)
        engine.update_question_stats(conn, "MO-001", False)
        due = conn.execute("SELECT next_due FROM questions WHERE id='MO-001'").fetchone()[0]
        self.assertTrue(due.endswith("T00:00:00"))

    def test_open_question_answer_not_leaked(self):
        r = self.c.post("/api/sessions", json={"mode": "daily"}).get_json()
        res = self.c.post("/api/sessions/%d/finish" % r["session_id"], json={}).get_json()
        self.assertEqual(len(res["skipped"]), 15)
        for it in res["skipped"]:
            self.assertIsNone(it["correct_answer"])
            self.assertIsNone(it["explanation"])

    def test_restore_validation(self):
        h = {"X-Parent-Token": self.c.post("/api/parent/setup", json={"password": "abcd"}).get_json()["token"]}
        bad = {"format": "toprak-bilim-kasifi-yedek", "version": 1, "sessions": [{"id": 1, "started_at": "2026-01-01T10:00:00", "mode": "daily", "pct": "abc"}], "answers": []}
        self.assertEqual(self.c.post("/api/parent/restore", json=bad, headers=h).status_code, 400)
        self.assertEqual(self.c.get("/api/home").status_code, 200)  # uygulama bozulmadı
        ok = {"format": "toprak-bilim-kasifi-yedek", "version": 1, "sessions": [], "answers": [], "question_stats": [{"id": "MO-001"}]}
        self.assertEqual(self.c.post("/api/parent/restore", json=ok, headers=h).status_code, 200)
        self.assertEqual(self.c.get("/api/home").status_code, 200)

    def test_login_throttle_and_bad_types(self):
        self.c.post("/api/parent/setup", json={"password": "abcd"})
        self.assertEqual(self.c.post("/api/parent/login", json={"password": 1234}).status_code, 401)
        codes = [self.c.post("/api/parent/login", json={"password": "x"}).status_code for _ in range(6)]
        self.assertIn(429, codes)
        self.assertEqual(self.c.post("/api/parent/login", json={"password": "abcd"}).status_code, 429)  # kilit sürüyor

    def test_session_detail_unknown_is_404(self):
        h = {"X-Parent-Token": self.c.post("/api/parent/setup", json={"password": "abcd"}).get_json()["token"]}
        self.assertEqual(self.c.get("/api/parent/sessions/999", headers=h).status_code, 404)

    def test_partial_session_stats_stay_consistent(self):
        sid, qs, out = self.play()
        s = self.c.get("/api/sessions/%d/result" % sid).get_json()["session"]
        self.assertEqual(s["correct"], len(out))  # cevap sonrası oturum özeti güncel

    def test_overview_avg_is_pooled(self):
        h = {"X-Parent-Token": self.c.post("/api/parent/setup", json={"password": "abcd"}).get_json()["token"]}
        conn = db.connect(self.path)
        for mode, c, w in (("daily", 15, 0), ("world", 0, 5)):
            conn.execute("INSERT INTO sessions(started_at,finished_at,mode,total,correct,wrong,pct) VALUES(?,?,?,?,?,?,?)",
                         (db.now(), db.now(), mode, c + w, c, w, 100.0 * c / (c + w)))
        conn.commit()
        o = self.c.get("/api/parent/report", headers=h).get_json()["overview"]
        self.assertEqual(o["avg_pct"], 75.0)  # 15/20 birleşik (oturum ortalaması 50 olurdu)
        self.assertEqual(o["last_pct"], 100.0)  # yalnızca günlük test


class Static(Base):
    def test_pages_and_pwa_files(self):
        for p in ("/", "/app.js", "/style.css", "/manifest.webmanifest", "/sw.js", "/icons/icon-192.png"):
            self.assertEqual(self.c.get(p).status_code, 200, p)


if __name__ == "__main__":
    unittest.main()


class Progression(Base):
    """V1.2: kademeli seviye, çeşitlilik, seçenek karıştırma."""

    def test_bank_size_and_levels(self):
        self.assertGreaterEqual(len(QUESTIONS), 1300)
        ds = {q["difficulty"] for q in QUESTIONS}
        self.assertTrue({1, 2, 3, 4, 5} <= ds)
        for q in QUESTIONS:
            if q["qtype"] == "mcq":
                self.assertIn(q["correct"], q["options"], q["id"])
                self.assertEqual(len(set(q["options"])), len(q["options"]), q["id"])

    def test_level_rises_and_falls_gently(self):
        conn = db.connect(self.path)
        self.assertEqual(engine.get_level(conn, "mantik_oruntu"), 1.5)
        for _ in range(4):
            engine.update_level(conn, "mantik_oruntu", True, 2)
        up = engine.get_level(conn, "mantik_oruntu")
        self.assertGreater(up, 2.2)
        engine.update_level(conn, "mantik_oruntu", False, 2)
        self.assertLess(engine.get_level(conn, "mantik_oruntu"), up)
        for _ in range(30):
            engine.update_level(conn, "mantik_oruntu", True, 5)
        self.assertLessEqual(engine.get_level(conn, "mantik_oruntu"), 5.0)

    def test_new_sessions_differ(self):
        import random
        conn = db.connect(self.path)
        sets = []
        for i in range(5):
            sid, qs = engine.create_session(conn, "daily", rng=random.Random(i))
            sets.append({q["id"] for q in qs})
            for q in qs:  # cevaplanmış say: tekrar seçilmesin
                conn.execute("UPDATE questions SET times_shown=1,last_shown=?,next_due='2999-01-01T00:00:00',last_correct=1 WHERE id=?", (engine.now(), q["id"]))
            conn.commit()
        for i in range(5):
            for j in range(i + 1, 5):
                self.assertEqual(len(sets[i] & sets[j]), 0)

    def test_first_questions_are_easier_than_last(self):
        import random
        conn = db.connect(self.path)
        gaps = []
        for i in range(10):
            _, qs = engine.create_session(conn, "daily", rng=random.Random(100 + i))
            d = [q["difficulty"] for q in qs]
            gaps.append(sum(d[-5:]) / 5 - sum(d[:5]) / 5)
        self.assertGreater(sum(gaps) / len(gaps), 0)

    def test_options_shuffled_but_fixed_sets_kept(self):
        row = next(q for q in QUESTIONS if q["qtype"] == "mcq" and len(q["options"]) == 4
                   and not any(o.lower() in engine.FIXED_ORDER_WORDS for o in q["options"]))
        orders = {tuple(engine._serve_options({"options": __import__("json").dumps(row["options"]), "qtype": "mcq"})) for _ in range(40)}
        self.assertGreater(len(orders), 3)
        fixed = ["Aynı", "Farklı", "Bilinemez"]
        self.assertEqual(engine._serve_options({"options": __import__("json").dumps(fixed), "qtype": "mcq"}), fixed)

    def test_level_in_report_and_backup(self):
        conn = db.connect(self.path)
        engine.update_level(conn, "gorsel_algi", True, 3)
        conn.close()
        rep = self.c.get("/api/parent/report")
        self.play()
        self.assertIn("level", engine.parent_report(db.connect(self.path))["categories"][0])
