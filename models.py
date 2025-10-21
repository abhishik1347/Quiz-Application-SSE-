import sqlite3, os, hashlib, hmac

DB_PATH = os.getenv("DB_PATH", "quiz.db")

_conn = None
def get_conn():
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
    return _conn


def init_db():
    c = get_conn().cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS submissions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        score INTEGER NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        q TEXT NOT NULL,
        a TEXT NOT NULL, b TEXT NOT NULL, c TEXT NOT NULL, d TEXT NOT NULL,
        correct TEXT NOT NULL
    )""")

    # Seed 5 questions if empty
    n = c.execute("SELECT COUNT(*) AS n FROM questions").fetchone()["n"]
    if n == 0:
        data = [
            ("Capital of India?", "Mumbai","Delhi","Chennai","Kolkata","b"),
            ("2+2=?", "3","4","5","6","b"),
            ("HTTP status for Unauthorized?", "200","401","403","500","b"),
            ("SQL to read data?", "SELECT","INSERT","UPDATE","DELETE","a"),
            ("Flask is a ____", "Framework","Language","DB","OS","a"),
        ]
        c.executemany(
            "INSERT INTO questions(q,a,b,c,d,correct) VALUES(?,?,?,?,?,?)", data
        )
    get_conn().commit()


# Simple salted SHA-256 for lab purposes (use bcrypt/argon2 in real apps)
def hash_pw(password: str, salt: str) -> str:
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()


def verify_pw(password: str, salt: str, digest: str) -> bool:
    return hmac.compare_digest(hash_pw(password, salt), digest)
