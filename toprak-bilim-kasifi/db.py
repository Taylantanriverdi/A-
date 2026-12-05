# -*- coding: utf-8 -*-
"""SQLite veritabanı katmanı. Her yazma işlemi anında kalıcı olarak diske işlenir."""
import json
import os
import sqlite3
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("TOPRAK_DB") or os.path.join(BASE_DIR, "data", "toprak.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS questions (
    id TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    subskill TEXT,
    grade INTEGER DEFAULT 2,
    difficulty INTEGER DEFAULT 1,
    text TEXT NOT NULL,
    visual TEXT,
    media TEXT DEFAULT '{}',
    options TEXT DEFAULT '[]',
    correct TEXT,
    explanation TEXT,
    qtype TEXT DEFAULT 'mcq',
    world TEXT,
    times_shown INTEGER DEFAULT 0,
    times_correct INTEGER DEFAULT 0,
    times_wrong INTEGER DEFAULT 0,
    last_shown TEXT,
    next_due TEXT,
    last_correct INTEGER,
    streak INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_q_cat ON questions(category);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    mode TEXT NOT NULL,
    world TEXT,
    total INTEGER DEFAULT 0,
    correct INTEGER DEFAULT 0,
    wrong INTEGER DEFAULT 0,
    pending INTEGER DEFAULT 0,
    skipped INTEGER DEFAULT 0,
    pct REAL,
    stars INTEGER DEFAULT 0,
    duration_s INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    question_id TEXT NOT NULL REFERENCES questions(id),
    position INTEGER,
    category TEXT,
    status TEXT DEFAULT 'open',          -- open | auto | parent_graded | pending_parent
    given TEXT,
    is_correct INTEGER,                  -- 1 / 0 / NULL (değerlendirilmedi)
    attempts INTEGER DEFAULT 0,
    solved_on_retry INTEGER DEFAULT 0,
    final INTEGER DEFAULT 0,
    time_ms INTEGER DEFAULT 0,
    parent_text TEXT,
    answered_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_a_session ON answers(session_id);
CREATE INDEX IF NOT EXISTS idx_a_question ON answers(question_id);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""


def now():
    return datetime.now().isoformat(timespec="seconds")


def connect(path=None):
    path = path or DB_PATH
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA synchronous=FULL")
    return conn


def init_db(conn):
    conn.executescript(SCHEMA)
    seed_questions(conn)
    conn.commit()


def seed_questions(conn):
    """Soru havuzunu yükler. Mevcut sorulara dokunmaz (geçmiş korunur); yeni soruları ekler,
    soru metni/çözüm güncellemelerini uygular ama kullanım geçmişini silmez."""
    from questions_seed import QUESTIONS
    for q in QUESTIONS:
        row = conn.execute("SELECT id FROM questions WHERE id=?", (q["id"],)).fetchone()
        vals = (q["category"], q["subskill"], q["grade"], q["difficulty"], q["text"], q["visual"],
                json.dumps(q["media"], ensure_ascii=False), json.dumps(q["options"], ensure_ascii=False),
                q["correct"], q["explanation"], q["qtype"], q["world"])
        if row is None:
            conn.execute("""INSERT INTO questions(category,subskill,grade,difficulty,text,visual,media,options,
                            correct,explanation,qtype,world,id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", vals + (q["id"],))
        else:
            conn.execute("""UPDATE questions SET category=?,subskill=?,grade=?,difficulty=?,text=?,visual=?,media=?,
                            options=?,correct=?,explanation=?,qtype=?,world=? WHERE id=?""", vals + (q["id"],))


def get_setting(conn, key, default=None):
    r = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return r["value"] if r else default


def set_setting(conn, key, value):
    conn.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
