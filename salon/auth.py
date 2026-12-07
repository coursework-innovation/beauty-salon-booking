from datetime import datetime, timedelta, timezone
from functools import wraps
from secrets import compare_digest, token_urlsafe
from uuid import uuid4
import re
import bcrypt
import jwt
from flask import (
    Blueprint,
    abort,
    current_app,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from psycopg2.extras import RealDictCursor
from .db import transaction
from .forms import required

bp = Blueprint("auth", __name__)
COOKIE = "beauty_auth"


def email_value():
    email = required("email", 254).lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        abort(400, "Введите адрес электронной почты.")
    return email


def hash_password(password):
    raw = password.encode()
    if len(password) < 8 or len(raw) > 72:
        abort(400, "Пароль должен содержать от 8 символов и не более 72 байт.")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode()


def csrf():
    if "csrf" not in session:
        session["csrf"] = token_urlsafe(32)
    return session["csrf"]


def load_identity():
    g.user = None
    if request.endpoint == "static":
        return
    if request.method == "POST" and not compare_digest(
        request.form.get("csrf", "").encode(), csrf().encode()
    ):
        abort(400, "Форма устарела. Обновите страницу.")
    token = request.cookies.get(COOKIE)
    if token:
        try:
            data = jwt.decode(
                token,
                current_app.secret_key,
                algorithms=["HS256"],
                options={"require": ["sub", "exp", "jti"]},
            )
        except jwt.InvalidTokenError:
            return
        with transaction() as connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    """
                    SELECT u.*, s.jti
                    FROM users u
                    JOIN login_sessions s ON s.user_id = u.id
                    WHERE u.id = %s AND s.jti = %s
                      AND s.expires_at > now() AND u.active
                    """,
                    (data["sub"], data["jti"]),
                )
                g.user = cursor.fetchone()


def roles(*allowed):
    def decorate(view):
        @wraps(view)
        def guarded(*args, **kwargs):
            if not g.user:
                if request.method == "GET":
                    return redirect(url_for("auth.login", next=request.full_path))
                abort(401)
            if g.user["role"] not in allowed:
                abort(403)
            return view(*args, **kwargs)

        return guarded

    return decorate


def local_next():
    path = request.values.get("next", "")
    return path if path.split("?")[0] == "/book" else "/cabinet"


def signed_in(user, cursor):
    current_app.logger.info("Вход в аккаунт id=%s", user["id"])
    session.clear()
    expires = datetime.now(timezone.utc) + timedelta(hours=8)
    jti = str(uuid4())
    cursor.execute(
        "INSERT INTO login_sessions(jti,user_id,expires_at) VALUES(%s,%s,%s)",
        (jti, user["id"], expires),
    )
    token = jwt.encode(
        {"sub": str(user["id"]), "exp": expires, "jti": jti},
        current_app.secret_key,
        algorithm="HS256",
    )
    res = redirect(local_next(), code=303)
    res.set_cookie(
        COOKIE,
        token,
        httponly=True,
        samesite="Lax",
        max_age=28800,
        secure=current_app.config["SESSION_COOKIE_SECURE"],
    )
    return res


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("auth.html", mode="register", csrf=csrf())

    name = required("name", 120)
    email = email_value()
    password_hash = hash_password(request.form.get("password", ""))

    with transaction() as connection:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                """
                INSERT INTO users (name, email, password_hash, role)
                VALUES (%s, %s, %s, 'client')
                ON CONFLICT (email) DO NOTHING
                RETURNING id
                """,
                (name, email, password_hash),
            )
            user = cursor.fetchone()
            if user is None:
                abort(409, "Этот email уже занят.")

            return signed_in(user, cursor)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("auth.html", mode="login", csrf=csrf())

    email = email_value()
    password = request.form.get("password", "").encode("utf-8")

    with transaction() as connection:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                "SELECT id, password_hash FROM users WHERE email = %s AND active FOR SHARE",
                (email,),
            )
            user = cursor.fetchone()

            if (
                user is None
                or len(password) > 72
                or not bcrypt.checkpw(password, user["password_hash"].encode("utf-8"))
            ):
                abort(401, "Проверьте email и пароль.")

            return signed_in(user, cursor)


@bp.post("/logout")
def logout():
    if g.user:
        with transaction() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "DELETE FROM login_sessions WHERE jti = %s",
                    (g.user["jti"],),
                )

    session.clear()
    response = redirect("/", code=303)
    response.delete_cookie(COOKIE)
    return response