import os, re, secrets, logging, sqlite3
from flask import Flask, render_template, request, redirect, session, abort
from models import get_conn, init_db, hash_pw, verify_pw

# Logging to see registration / errors in the console
logging.basicConfig(level=logging.INFO)

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", secrets.token_hex(16))

# Initialize DB and seed questions if empty
init_db()

EMAIL_RE = re.compile(r"^[^@]+@[^@]+\.[^@]+$")


def current_user_id():
    return session.get("uid")


@app.errorhandler(401)
def handle_401(_e):
    # Friendly page instead of the browser's default "Unauthorized"
    return render_template("login.html", error="Please log in to continue."), 401


@app.get("/")
def index():
    if current_user_id():
        return redirect("/quiz")
    return redirect("/login")


# ---------- Registration ----------
@app.get("/register")
def register_form():
    return render_template("register.html", error=None)


@app.post("/register")
def register_post():
    email = request.form.get("email", "").strip().lower()
    pw = request.form.get("password", "")

    # 1) Basic validation
    if not EMAIL_RE.match(email) or len(pw) < 6:
        return render_template(
            "register.html",
            error="Invalid input (email format or password length < 6)",
        ), 400

    # 2) Hash + salt (for lab demo; use bcrypt/argon2 in production)
    salt = email[::-1]
    digest = hash_pw(pw, salt)

    try:
        c = get_conn().cursor()
        c.execute("INSERT INTO users(email, password_hash) VALUES(?,?)", (email, digest))
        get_conn().commit()
        app.logger.info("Registered %s", email)
        return redirect("/login")

    except sqlite3.IntegrityError as ie:
        # UNIQUE(email) violation
        app.logger.warning("IntegrityError on register %s: %s", email, ie)
        return render_template("register.html", error="Email already exists"), 400

    except Exception as e:
        app.logger.exception("Register failed for %s", email)
        return f"Registration failed: {type(e).__name__}: {e}", 500


# ---------- Login / Logout ----------
@app.get("/login")
def login_form():
    return render_template("login.html", error=None)


@app.post("/login")
def login_post():
    email = request.form.get("email", "").strip().lower()
    pw = request.form.get("password", "")

    c = get_conn().cursor()
    row = c.execute(
        "SELECT id, password_hash FROM users WHERE email=?", (email,)
    ).fetchone()

    ok = (row and verify_pw(pw, email[::-1], row["password_hash"]))
    if not ok:
        return render_template("login.html", error="Invalid email or password"), 401

    session.clear()
    session["uid"] = row["id"]
    return redirect("/quiz")


@app.get("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ---------- Quiz ----------
@app.get("/quiz")
def quiz_get():
    if not current_user_id():
        return abort(401)
    c = get_conn().cursor()
    qs = c.execute("SELECT id,q,a,b,c,d FROM questions").fetchall()
    return render_template("quiz.html", qs=qs)


@app.post("/quiz")
def quiz_post():
    if not current_user_id():
        return abort(401)

    c = get_conn().cursor()
    qs = c.execute("SELECT id,correct FROM questions").fetchall()

    score = 0
    for row in qs:
        ans = request.form.get(f"q{row['id']}")
        if ans and ans == row["correct"]:
            score += 1

    c.execute(
        "INSERT INTO submissions(user_id, score) VALUES(?,?)",
        (current_user_id(), score),
    )
    get_conn().commit()

    return render_template("result.html", score=score, total=len(qs))


# ---------- Debug helpers for lab (DON'T use in prod) ----------
@app.get("/dev-users")
def dev_users():
    c = get_conn().cursor()
    rows = c.execute(
        "SELECT id, email, length(password_hash) AS len FROM users ORDER BY id DESC"
    ).fetchall()
    if not rows:
        return "No users"
    return "<br>".join([f"{r['id']} - {r['email']} (hash_len={r['len']})" for r in rows])


@app.post("/dev-reset")
def dev_reset():
    c = get_conn().cursor()
    c.executescript("""
        DROP TABLE IF EXISTS users;
        DROP TABLE IF EXISTS submissions;
        DROP TABLE IF EXISTS questions;
    """)
    get_conn().commit()
    init_db()
    return "Database reset & reseeded."


# ---------- Run server ----------
if __name__ == "__main__":
    # Bind to all interfaces so Docker port mapping works
    app.run(host="0.0.0.0", port=5000)
