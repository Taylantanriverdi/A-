# -*- coding: utf-8 -*-
"""Toprak Bilim Kaşifi - Flask sunucusu."""
import glob
import json
import os
import secrets
import socket
import sys
import time
from functools import wraps

from flask import Flask, g, jsonify, request, send_from_directory, Response
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

import db
import engine
from version import APP_NAME, VERSION

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TOKEN_MAX_AGE = 2 * 3600


def create_app(db_path=None):
    app = Flask(__name__, static_folder=os.path.join(BASE_DIR, "static"), static_url_path="")
    app.config["DB_PATH"] = db_path or db.DB_PATH
    app.config["JSON_AS_ASCII"] = False
    boot = db.connect(app.config["DB_PATH"])
    db.init_db(boot)
    if not db.get_setting(boot, "secret_key"):
        db.set_setting(boot, "secret_key", secrets.token_hex(32))
        boot.commit()
    app.config["SECRET"] = db.get_setting(boot, "secret_key")
    boot.close()
    ser = URLSafeTimedSerializer(app.config["SECRET"])
    fails = {"n": 0, "until": 0.0}

    @app.errorhandler(Exception)
    def on_error(e):
        from werkzeug.exceptions import HTTPException
        if isinstance(e, HTTPException):
            return jsonify({"error": e.description}), e.code
        app.logger.exception(e)
        return jsonify({"error": "Beklenmeyen bir hata oluştu"}), 500

    def conn():
        if "conn" not in g:
            g.conn = db.connect(app.config["DB_PATH"])
        return g.conn

    @app.teardown_appcontext
    def close(_):
        c = g.pop("conn", None)
        if c is not None:
            c.close()

    def err(msg, code=400):
        return jsonify({"error": msg}), code

    def parent_ok():
        tok = request.headers.get("X-Parent-Token", "")
        try:
            return ser.loads(tok, max_age=TOKEN_MAX_AGE) == "parent"
        except (BadSignature, SignatureExpired):
            return False

    def parent_required(f):
        @wraps(f)
        def w(*a, **k):
            if not parent_ok():
                return err("Ebeveyn girişi gerekli", 401)
            return f(*a, **k)
        return w

    # ------------------------------------------------------------ sayfalar
    @app.after_request
    def nocache(resp):
        if request.path.startswith("/api") or request.path in ("/", "/sw.js", "/index.html"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.route("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.route("/sw.js")
    def sw():
        return send_from_directory(app.static_folder, "sw.js", mimetype="application/javascript")

    # ----------------------------------------------------------- çocuk API
    @app.get("/api/home")
    def api_home():
        d = engine.home_summary(conn())
        d["version"] = VERSION
        return jsonify(d)

    @app.post("/api/sessions")
    def api_session_create():
        data = request.get_json(silent=True) or {}
        mode = data.get("mode", "daily")
        world = data.get("world")
        if mode not in ("daily", "world") or (mode == "world" and world not in engine.WORLDS):
            return err("Geçersiz görev")
        sid, qs = engine.create_session(conn(), mode, world)
        if not qs:
            return err("Soru bulunamadı", 500)
        return jsonify({"session_id": sid, "questions": qs})

    @app.post("/api/sessions/<int:sid>/answer")
    def api_answer(sid):
        data = request.get_json(silent=True) or {}
        parent = data.get("parent")
        if parent is not None and not parent_ok():
            return err("Ebeveyn girişi gerekli", 401)
        try:
            res = engine.answer_question(conn(), sid, data.get("question_id"), data.get("answer"), data.get("time_ms", 0), parent)
        except KeyError as e:
            return err(str(e), 404)
        except ValueError as e:
            return err(str(e), 409)
        return jsonify(res)

    @app.post("/api/sessions/<int:sid>/finish")
    def api_finish(sid):
        c = conn()
        if c.execute("SELECT id FROM sessions WHERE id=?", (sid,)).fetchone() is None:
            return err("Test bulunamadı", 404)
        engine.refresh_session(c, sid, finish=True)
        auto_backup(c)
        return jsonify(engine.session_result(c, sid))

    @app.post("/api/sessions/<int:sid>/abandon")
    def api_abandon(sid):
        return jsonify({"deleted": engine.abandon_session(conn(), sid)})

    @app.get("/api/sessions/<int:sid>/result")
    def api_result(sid):
        try:
            return jsonify(engine.session_result(conn(), sid))
        except KeyError as e:
            return err(str(e), 404)

    # ---------------------------------------------------------- ebeveyn API
    @app.get("/api/parent/status")
    def p_status():
        return jsonify({"password_set": bool(db.get_setting(conn(), "parent_hash")), "logged_in": parent_ok()})

    @app.post("/api/parent/setup")
    def p_setup():
        c = conn()
        if db.get_setting(c, "parent_hash"):
            return err("Parola zaten belirlenmiş", 409)
        pw = (request.get_json(silent=True) or {}).get("password", "")
        if not isinstance(pw, str) or len(pw) < 4:
            return err("Parola en az 4 karakter olmalı")
        db.set_setting(c, "parent_hash", generate_password_hash(pw))
        c.commit()
        return jsonify({"token": ser.dumps("parent")})

    @app.post("/api/parent/login")
    def p_login():
        pw = (request.get_json(silent=True) or {}).get("password", "")
        t = time.time()
        if t < fails["until"]:  # kaba kuvvet denemelerini yavaşlat: 5 hatadan sonra 30 sn kilit
            return err("Çok fazla hatalı deneme. %d saniye sonra tekrar deneyin." % int(fails["until"] - t + 1), 429)
        h = db.get_setting(conn(), "parent_hash")
        if not isinstance(pw, str) or not h or not check_password_hash(h, pw):
            fails["n"] += 1
            if fails["n"] >= 5:
                fails["until"] = t + 30
                fails["n"] = 0
            return err("Parola yanlış", 401)
        fails["n"] = 0
        return jsonify({"token": ser.dumps("parent")})

    @app.post("/api/parent/password")
    @parent_required
    def p_password():
        d = request.get_json(silent=True) or {}
        c = conn()
        if not check_password_hash(db.get_setting(c, "parent_hash"), d.get("old", "")):
            return err("Eski parola yanlış", 401)
        if len(d.get("new", "")) < 4:
            return err("Yeni parola en az 4 karakter olmalı")
        db.set_setting(c, "parent_hash", generate_password_hash(d["new"]))
        c.commit()
        return jsonify({"ok": True})

    @app.get("/api/parent/report")
    @parent_required
    def p_report():
        return jsonify(engine.parent_report(conn()))

    @app.get("/api/parent/sessions")
    @parent_required
    def p_sessions():
        rows = conn().execute("SELECT * FROM sessions ORDER BY id DESC LIMIT 200").fetchall()
        return jsonify([dict(r) for r in rows])

    @app.get("/api/parent/sessions/<int:sid>")
    @parent_required
    def p_session_detail(sid):
        c = conn()
        try:
            res = engine.session_result(c, sid)
        except KeyError as e:
            return err(str(e), 404)
        rows = c.execute("""SELECT a.id, a.question_id, a.category, a.status, a.given, a.is_correct, a.attempts, a.solved_on_retry,
                            a.time_ms, a.parent_text, q.text, q.visual, q.correct FROM answers a JOIN questions q ON q.id=a.question_id
                            WHERE a.session_id=? ORDER BY a.position""", (sid,)).fetchall()
        res["answers"] = [dict(r) for r in rows]
        return jsonify(res)

    @app.get("/api/parent/questions")
    @parent_required
    def p_questions():
        cat = request.args.get("category")
        q = (request.args.get("q") or "").strip()
        sql = "SELECT id,category,subskill,difficulty,qtype,text,times_shown,times_correct,times_wrong,last_shown,next_due FROM questions WHERE 1=1"
        args = []
        if cat:
            sql += " AND category=?"
            args.append(cat)
        if q:
            sql += " AND (text LIKE ? OR id LIKE ?)"
            args += ["%" + q + "%"] * 2
        rows = conn().execute(sql + " ORDER BY id LIMIT 600", args).fetchall()
        total = conn().execute("SELECT COUNT(*) n FROM questions").fetchone()["n"]
        return jsonify({"total": total, "items": [dict(r) for r in rows]})

    @app.get("/api/parent/questions/<qid>")
    @parent_required
    def p_question(qid):
        c = conn()
        q = c.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone()
        if q is None:
            return err("Soru bulunamadı", 404)
        hist = c.execute("""SELECT a.session_id, a.answered_at, a.given, a.is_correct, a.attempts, a.time_ms, a.parent_text, a.status
                            FROM answers a WHERE a.question_id=? AND a.answered_at IS NOT NULL ORDER BY a.id DESC LIMIT 50""", (qid,)).fetchall()
        d = dict(q)
        d["options"] = engine.jload(d["options"], [])
        d["media"] = engine.jload(d["media"], {})
        return jsonify({"question": d, "history": [dict(h) for h in hist]})

    @app.get("/api/parent/pending")
    @parent_required
    def p_pending():
        rows = conn().execute("""SELECT a.id, a.session_id, a.answered_at, a.parent_text, q.text, q.explanation, q.category
                                 FROM answers a JOIN questions q ON q.id=a.question_id WHERE a.status='pending_parent' ORDER BY a.id DESC""").fetchall()
        return jsonify([dict(r, category_name=engine.CATEGORY_NAMES[r["category"]]) for r in rows])

    @app.post("/api/parent/grade")
    @parent_required
    def p_grade():
        d = request.get_json(silent=True) or {}
        if d.get("verdict") not in ("correct", "wrong"):
            return err("Geçersiz değerlendirme")
        try:
            engine.grade_pending(conn(), d.get("answer_id"), d["verdict"], d.get("text"))
        except KeyError as e:
            return err(str(e), 404)
        return jsonify({"ok": True})

    @app.get("/api/parent/info")
    @parent_required
    def p_info():
        port = int(os.environ.get("TOPRAK_PORT", 8765))
        return jsonify({"version": VERSION, "urls": ["http://%s:%d" % (ip, port) for ip in lan_ips()], "db_path": app.config["DB_PATH"]})

    # ------------------------------------------------------------- yedekleme
    @app.get("/api/parent/backup")
    @parent_required
    def p_backup():
        data = make_backup(conn())
        name = "toprak_yedek_%s.json" % db.now().replace(":", "-")
        return Response(json.dumps(data, ensure_ascii=False, indent=1), mimetype="application/json",
                        headers={"Content-Disposition": 'attachment; filename="%s"' % name})

    @app.post("/api/parent/restore")
    @parent_required
    def p_restore():
        data = request.get_json(silent=True)
        try:
            n = restore_backup(conn(), data)
        except ValueError as e:
            return err(str(e))
        return jsonify({"ok": True, "sessions": n})

    def auto_backup(c):
        bdir = os.path.join(os.path.dirname(os.path.abspath(app.config["DB_PATH"])), "backups")
        try:
            os.makedirs(bdir, exist_ok=True)
            path = os.path.join(bdir, "otomatik_%s.json" % db.now()[:10])
            with open(path, "w", encoding="utf-8") as f:
                json.dump(make_backup(c), f, ensure_ascii=False)
            for old in sorted(glob.glob(os.path.join(bdir, "otomatik_*.json")))[:-14]:
                os.remove(old)
        except OSError:
            pass

    return app


# ----------------------------------------------------------------- yedek
BACKUP_FORMAT = "toprak-bilim-kasifi-yedek"
SETTINGS_IN_BACKUP = ("parent_hash",) + tuple("level:" + c for c in ("mantik_oruntu", "gorsel_algi", "hafiza_dikkat", "problem_cozme", "muzik_ritim", "isitsel_hafiza"))
QSTAT_COLS = ("times_shown", "times_correct", "times_wrong", "last_shown", "next_due", "last_correct", "streak")


def make_backup(c):
    return {
        "format": BACKUP_FORMAT, "version": 1, "app_version": VERSION, "created_at": db.now(),
        "sessions": [dict(r) for r in c.execute("SELECT * FROM sessions ORDER BY id")],
        "answers": [dict(r) for r in c.execute("SELECT * FROM answers ORDER BY id")],
        "question_stats": [dict(r) for r in c.execute("SELECT id,%s FROM questions" % ",".join(QSTAT_COLS))],
        "settings": {k: db.get_setting(c, k) for k in SETTINGS_IN_BACKUP if db.get_setting(c, k)},
    }


def restore_backup(c, data):
    if not isinstance(data, dict) or data.get("format") != BACKUP_FORMAT:
        raise ValueError("Bu dosya geçerli bir Toprak Bilim Kaşifi yedeği değil")
    sessions, answers = data.get("sessions", []), data.get("answers", [])
    scols = [r["name"] for r in c.execute("PRAGMA table_info(sessions)")]
    acols = [r["name"] for r in c.execute("PRAGMA table_info(answers)")]
    qids = {r["id"] for r in c.execute("SELECT id FROM questions")}
    try:
        c.execute("BEGIN")
        c.execute("DELETE FROM answers")
        c.execute("DELETE FROM sessions")
        c.execute("UPDATE questions SET %s" % ",".join("%s=%s" % (k, "0" if k in ("times_shown", "times_correct", "times_wrong", "streak") else "NULL") for k in QSTAT_COLS))
        num_s = ("id", "total", "correct", "wrong", "pending", "skipped", "stars", "duration_s")
        for s in sessions:
            s = dict(s)
            for k in num_s:
                if k in s:
                    s[k] = int(s[k] or 0)
            if s.get("pct") is not None:
                s["pct"] = float(s["pct"])
            cols = [k for k in s if k in scols]
            c.execute("INSERT INTO sessions(%s) VALUES(%s)" % (",".join(cols), ",".join("?" * len(cols))), [s[k] for k in cols])
        num_a = ("id", "session_id", "position", "attempts", "solved_on_retry", "final", "time_ms")
        for a in answers:
            if a.get("question_id") not in qids:
                continue
            a = dict(a)
            for k in num_a:
                if k in a:
                    a[k] = int(a[k] or 0)
            if a.get("is_correct") is not None:
                a["is_correct"] = int(a["is_correct"])
            cols = [k for k in a if k in acols]
            c.execute("INSERT INTO answers(%s) VALUES(%s)" % (",".join(cols), ",".join("?" * len(cols))), [a[k] for k in cols])
        defaults = {"times_shown": 0, "times_correct": 0, "times_wrong": 0, "streak": 0, "last_shown": None, "next_due": None, "last_correct": None}
        for qs in data.get("question_stats", []):
            if qs.get("id") in qids:
                vals = [qs.get(k, defaults[k]) for k in QSTAT_COLS]
                for i, k in enumerate(QSTAT_COLS):
                    if k in ("times_shown", "times_correct", "times_wrong", "streak"):
                        vals[i] = int(vals[i] or 0)
                c.execute("UPDATE questions SET %s WHERE id=?" % ",".join("%s=?" % k for k in QSTAT_COLS), vals + [qs["id"]])
        for k, v in (data.get("settings") or {}).items():
            if k in SETTINGS_IN_BACKUP:
                db.set_setting(c, k, v)
        c.commit()
    except Exception as e:
        c.rollback()
        raise ValueError("Yedek geri yüklenemedi: %s" % e)
    return len(sessions)


def lan_ips():
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    return [i for i in ips if not i.startswith("127.")] or ["127.0.0.1"]


if __name__ == "__main__":
    port = int(os.environ.get("TOPRAK_PORT", 8765))
    app = create_app()
    print("=" * 60)
    print("  %s v%s çalışıyor" % (APP_NAME, VERSION))
    print("  Bu bilgisayarda  :  http://localhost:%d" % port)
    for ip in lan_ips():
        print("  iPad / telefon   :  http://%s:%d   (aynı Wi-Fi)" % (ip, port))
    print("  Kapatmak için bu pencerede Ctrl+C tuşlarına basın.")
    print("=" * 60)
    sys.stdout.flush()
    app.run(host="0.0.0.0", port=port, threaded=True, debug=False)
