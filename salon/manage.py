from urllib.parse import unquote, urlsplit

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from psycopg2.extras import RealDictCursor

from .auth import email_value, hash_password, roles
from .db import transaction
from .forms import clock, day, money, now, number, required


bp = Blueprint("manage", __name__, url_prefix="/manage")


def fetch_all(cursor, statement, params=()):
    cursor.execute(statement, params)
    return cursor.fetchall()


def lock_master(cursor):
    mid = number(request.form.get("master", g.user["id"]))
    if g.user["role"] == "master" and mid != g.user["id"]:
        abort(403)
    # Booking and schedule changes use the same lock, held until commit.
    cursor.execute("SELECT id FROM masters WHERE id=%s FOR UPDATE", (mid,))
    if cursor.fetchone() is None:
        abort(404, "Мастер не найден.")
    return mid


def saved(mid=None):
    flash("Изменения сохранены.")
    return redirect(url_for("manage.panel", master=mid), code=303)


def picture(value):
    try:
        parsed = urlsplit(value)
        path = unquote(parsed.path)
        if "\\" not in value and "\\" not in path:
            if parsed.scheme in ("https", "http") and parsed.hostname:
                # Reading port also rejects malformed URL authorities.
                parsed.port
                return value
            if not parsed.scheme and not parsed.netloc and path.startswith("/static/"):
                if all(part not in (".", "..") for part in path.split("/")):
                    return value
    except ValueError:
        pass
    abort(400, "Укажите ссылку http(s) на изображение или путь /static/.")


@bp.get("")
@roles("master", "admin")
def panel():
    admin = g.user["role"] == "admin"
    selected = request.args.get("master", "").strip()
    master_form_open = admin and request.args.get("add_master") == "1"
    with transaction() as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
        staff = []
        users = []
        trends = []
        mid = g.user["id"]
        if admin:
            staff = fetch_all(
                cursor,
                """
                SELECT u.id, u.name, u.active
                FROM users AS u JOIN masters AS m USING (id)
                ORDER BY u.active DESC, u.name, u.id
                """,
            )
            mid = number(selected) if selected else (staff[0]["id"] if staff else None)
            users = fetch_all(cursor, "SELECT id, name, email, role, active FROM users ORDER BY id")
            trends = fetch_all(cursor, "SELECT * FROM trends ORDER BY month DESC, id")
        elif selected and number(selected) != mid:
            abort(403)

        cursor.execute("SELECT * FROM masters WHERE id=%s", (mid,))
        profile = cursor.fetchone()
        if admin and mid is not None and profile is None:
            abort(404, "Мастер не найден.")

        services = fetch_all(cursor, "SELECT * FROM services ORDER BY name, id")
        tariffs = fetch_all(
            cursor,
            """
            SELECT s.id AS service_id, s.name, COALESCE(t.price, s.price) AS original,
                   COALESCE(o.price, t.price, s.price) AS price, COALESCE(o.discount, 0) AS discount
            FROM tariffs AS t
            JOIN services AS s ON s.id=t.service_id
            LEFT JOIN offers(%s) AS o ON o.master_id=t.master_id AND o.service_id=t.service_id
            WHERE t.master_id=%s
            ORDER BY s.name, s.id
            """,
            (now().date(), mid),
        )
        shifts = fetch_all(cursor, "SELECT * FROM shifts WHERE master_id=%s ORDER BY weekday", (mid,))
        promos = fetch_all(
            cursor,
            """
            SELECT * FROM promotions
            WHERE master_id=%s OR (%s AND master_id IS NULL)
            ORDER BY id
            """,
            (mid, admin),
        )
        works = fetch_all(cursor, "SELECT * FROM works WHERE master_id=%s ORDER BY id", (mid,))
        brands = fetch_all(cursor, "SELECT * FROM brands ORDER BY name, id")

    return render_template(
        "manage.html", admin=admin, staff=staff, mid=mid, profile=profile, users=users,
        services=services, tariffs=tariffs, shifts=shifts, promos=promos, works=works,
        brands=brands, trends=trends, master_form_open=master_form_open,
        master_settings_open=admin and bool(selected) and not master_form_open,
    )


@bp.post("/users")
@roles("admin")
def user_update():
    uid = number(request.form.get("id"))
    if uid == g.user["id"]:
        abort(400, "Текущий аккаунт нельзя отключить из списка пользователей.")
    active = request.form.get("active")
    if active not in ("yes", "no"):
        abort(400, "Выберите состояние аккаунта.")
    with transaction() as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
        if active == "no":
            cursor.execute(
                """
                SELECT u.name FROM masters AS m
                JOIN users AS u USING (id)
                WHERE m.id=%s
                FOR UPDATE OF m
                """,
                (uid,),
            )
            master = cursor.fetchone()
            if master:
                visits = fetch_all(
                    cursor,
                    """
                    SELECT v.id, v.starts, v.ends, c.name AS client, s.name AS service
                    FROM visits AS v
                    JOIN users AS c ON c.id=v.client_id
                    JOIN services AS s ON s.id=v.service_id
                    WHERE v.master_id=%s AND v.status='booked' AND v.ends > %s
                    ORDER BY v.starts, v.id
                    """,
                    (uid, now()),
                )
                if visits:
                    return render_template(
                        "master_disable_conflict.html", master=master, visits=visits
                    ), 409

        cursor.execute("UPDATE users SET active=%s WHERE id=%s", (active == "yes", uid))
        if not cursor.rowcount:
            abort(404)
        if active == "no":
            cursor.execute("DELETE FROM login_sessions WHERE user_id=%s", (uid,))
    return saved()


@bp.post("/masters")
@roles("admin")
def master_create():
    name = required("name", 120)
    email = email_value()
    password_hash = hash_password(request.form.get("password", ""))
    specialty = required("specialty", 120)
    with transaction() as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO users (name, email, password_hash, role)
            VALUES (%s, %s, %s, 'master') RETURNING id
            """,
            (name, email, password_hash),
        )
        mid = cursor.fetchone()[0]
        cursor.execute("INSERT INTO masters (id, specialty) VALUES (%s, %s)", (mid, specialty))
    return saved(mid)


@bp.post("/profile")
@roles("master", "admin")
def profile():
    specialty = required("specialty", 120)
    experience = number(request.form.get("experience"), 0, 80)
    bio = request.form.get("bio", "")
    photo = request.form.get("photo", "").strip()
    if len(bio) > 2000 or len(photo) > 1500:
        abort(400, "Проверьте длину описания или ссылки на фото.")
    if photo:
        picture(photo)
    with transaction() as connection, connection.cursor() as cursor:
        mid = lock_master(cursor)
        cursor.execute(
            "UPDATE masters SET specialty=%s, bio=%s, experience=%s, photo=%s WHERE id=%s",
            (specialty, bio, experience, photo, mid),
        )
    return saved(mid)


@bp.post("/services")
@roles("admin")
def service():
    fields = (
        required("name"), required("category"),
        number(request.form.get("duration"), 5, 720), money(request.form.get("price")),
        request.form.get("active") == "yes",
    )
    sid = request.form.get("id")
    with transaction() as connection, connection.cursor() as cursor:
        if sid:
            cursor.execute(
                """
                UPDATE services SET name=%s, category=%s, duration=%s, price=%s, active=%s
                WHERE id=%s
                """,
                (*fields, number(sid)),
            )
            if not cursor.rowcount:
                abort(404)
        else:
            cursor.execute(
                "INSERT INTO services (name, category, duration, price, active) VALUES (%s, %s, %s, %s, %s)",
                fields,
            )
    return saved()


@bp.post("/tariffs")
@roles("master", "admin")
def tariff():
    sid = number(request.form.get("service"))
    price = request.form.get("price", "").strip()
    price = money(price) if price else None
    with transaction() as connection, connection.cursor() as cursor:
        mid = lock_master(cursor)
        cursor.execute("SELECT id FROM services WHERE id=%s", (sid,))
        if cursor.fetchone() is None:
            abort(404, "Услуга не найдена.")
        cursor.execute(
            """
            INSERT INTO tariffs (master_id, service_id, price) VALUES (%s, %s, %s)
            ON CONFLICT (master_id, service_id) DO UPDATE SET price=EXCLUDED.price
            """,
            (mid, sid, price),
        )
    return saved(mid)


@bp.post("/shift")
@roles("master", "admin")
def shift():
    weekday = number(request.form.get("weekday"), 0, 6)
    off = request.form.get("off") == "yes"
    opens = closes = None
    if not off:
        opens = clock(request.form.get("opens"))
        closes = clock(request.form.get("closes"))
        if opens >= closes:
            abort(400, "Конец смены должен быть позже начала.")

    with transaction() as connection, connection.cursor() as cursor:
        mid = lock_master(cursor)
        cursor.execute(
            """
            SELECT 1 FROM visits
            WHERE master_id=%s AND status='booked' AND ends>%s
              AND EXTRACT(ISODOW FROM starts)=%s
              AND (%s OR starts < starts::date + %s::time OR ends > starts::date + %s::time)
            LIMIT 1
            """,
            (mid, now(), weekday + 1, off, opens, closes),
        )
        if cursor.fetchone():
            abort(409, "В новый график не помещается существующая запись.")
        if off:
            cursor.execute("DELETE FROM shifts WHERE master_id=%s AND weekday=%s", (mid, weekday))
        else:
            cursor.execute(
                """
                INSERT INTO shifts (master_id, weekday, opens, closes) VALUES (%s, %s, %s, %s)
                ON CONFLICT (master_id, weekday) DO UPDATE
                SET opens=EXCLUDED.opens, closes=EXCLUDED.closes
                """,
                (mid, weekday, opens, closes),
            )
    return saved(mid)


@bp.post("/works")
@roles("master", "admin")
def work():
    title = required("title")
    image = picture(required("image", 1500))
    with transaction() as connection, connection.cursor() as cursor:
        mid = lock_master(cursor)
        cursor.execute("INSERT INTO works (master_id, title, image) VALUES (%s, %s, %s)", (mid, title, image))
    return saved(mid)


@bp.post("/promos")
@roles("master", "admin")
def promo():
    scope = request.form.get("scope", "master")
    if scope not in ("master", "salon"):
        abort(400, "Выберите область действия акции.")
    admin = g.user["role"] == "admin"
    if scope == "salon" and not admin:
        abort(403)
    sid = number(request.form.get("service"))
    title = required("title")
    discount = number(request.form.get("discount"), 1, 90)
    begins = day(request.form.get("begins"))
    ends = day(request.form.get("ends"))
    if ends < begins:
        abort(400, "Дата окончания акции должна быть не раньше даты начала.")
    pid = request.form.get("id")
    with transaction() as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
        mid = lock_master(cursor) if scope == "master" else None
        cursor.execute("SELECT id FROM services WHERE id=%s", (sid,))
        if cursor.fetchone() is None:
            abort(404, "Услуга не найдена.")
        if mid is not None:
            cursor.execute("SELECT 1 FROM tariffs WHERE master_id=%s AND service_id=%s", (mid, sid))
            if cursor.fetchone() is None:
                abort(400, "Сначала добавьте услугу в тарифы мастера.")
        fields = (title, sid, mid, discount, begins, ends)
        if pid:
            pid = number(pid)
            cursor.execute("SELECT master_id FROM promotions WHERE id=%s FOR UPDATE", (pid,))
            previous = cursor.fetchone()
            if previous is None:
                abort(404)
            if not admin and previous["master_id"] != mid:
                abort(403)
            cursor.execute(
                """
                UPDATE promotions SET title=%s, service_id=%s, master_id=%s, discount=%s, begins=%s, ends=%s
                WHERE id=%s
                """,
                (*fields, pid),
            )
        else:
            cursor.execute(
                """
                INSERT INTO promotions (title, service_id, master_id, discount, begins, ends)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                fields,
            )
    return saved(mid)


@bp.post("/trends")
@roles("admin")
def trend():
    fields = (day(required("month", 7) + "-01"), required("title"), required("body", 4000))
    tid = request.form.get("id")
    with transaction() as connection, connection.cursor() as cursor:
        if tid:
            cursor.execute(
                "UPDATE trends SET month=%s, title=%s, body=%s WHERE id=%s", (*fields, number(tid))
            )
            if not cursor.rowcount:
                abort(404)
        else:
            cursor.execute("INSERT INTO trends (month, title, body) VALUES (%s, %s, %s)", fields)
    return saved()


@bp.post("/brands")
@roles("admin")
def brand():
    fields = (required("name"), required("body", 4000))
    bid = request.form.get("id")
    with transaction() as connection, connection.cursor() as cursor:
        if bid:
            cursor.execute("UPDATE brands SET name=%s, body=%s WHERE id=%s", (*fields, number(bid)))
            if not cursor.rowcount:
                abort(404)
        else:
            cursor.execute("INSERT INTO brands (name, body) VALUES (%s, %s)", fields)
    return saved()


@bp.post("/articles")
@roles("master", "admin")
def article():
    bid = number(request.form.get("brand"))
    kind = required("kind")
    if kind not in ("Совет", "Факт", "История"):
        abort(400, "Выберите тип материала.")
    title = required("title")
    body = required("body", 4000)
    with transaction() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT id FROM brands WHERE id=%s", (bid,))
        if cursor.fetchone() is None:
            abort(404, "Бренд не найден.")
        cursor.execute(
            "INSERT INTO articles (brand_id, author_id, kind, title, body) VALUES (%s, %s, %s, %s, %s)",
            (bid, g.user["id"], kind, title, body),
        )
    return saved()


@bp.get("/stats")
@roles("master", "admin")
def stats():
    today = now().date()
    since = day(request.args.get("from", today.replace(day=1).isoformat()))
    until = day(request.args.get("to", today.isoformat()))
    if until < since:
        abort(400, "Дата окончания периода должна быть не раньше даты начала.")
    mid = g.user["id"] if g.user["role"] == "master" else None
    with transaction() as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
        data = fetch_all(
            cursor,
            """
            SELECT s.name, COUNT(*) AS total,
                   COUNT(*) FILTER (WHERE v.status='completed') AS completed,
                   COALESCE(SUM(v.price) FILTER (WHERE v.status='completed'), 0) AS revenue
            FROM visits AS v
            JOIN services AS s ON s.id=v.service_id
            WHERE v.starts >= %s::date AND v.starts < %s::date + 1
              AND (%s::int IS NULL OR v.master_id=%s)
            GROUP BY s.id, s.name
            ORDER BY total DESC, s.name, s.id
            """,
            (since, until, mid, mid),
        )
    return render_template("stats.html", data=data, since=since, until=until)
