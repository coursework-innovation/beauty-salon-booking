from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from psycopg2 import IntegrityError
from psycopg2.extras import RealDictCursor

from .auth import roles
from .db import transaction
from .forms import clock, day, now, number, required
from .public import services


bp = Blueprint("visits", __name__)
CLIENT_OVERLAP_MESSAGE = "У клиента уже есть запись на это время. Выберите другое время."
FIRST_VISIT_DISCOUNT = 20


def is_first_visit(cursor, client_id):
    cursor.execute(
        """
        SELECT NOT EXISTS (
            SELECT 1 FROM visits WHERE client_id=%s AND status <> 'cancelled'
        ) AS is_first
        """,
        (client_id,),
    )
    return cursor.fetchone()["is_first"]


def first_visit_offer(offer, eligible):
    if not eligible or offer["discount"] >= FIRST_VISIT_DISCOUNT:
        return offer
    price = (offer["original"] * (100 - FIRST_VISIT_DISCOUNT) / 100).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return dict(offer, discount=FIRST_VISIT_DISCOUNT, price=price)


def available_starts(cursor, master_id, date, minutes, current, client_id=None):
    cursor.execute(
        "SELECT opens, closes FROM shifts WHERE master_id=%s AND weekday=%s",
        (master_id, date.weekday()),
    )
    shift = cursor.fetchone()
    if not shift:
        return []

    start = datetime.combine(date, shift["opens"])
    close = datetime.combine(date, shift["closes"])
    duration = timedelta(minutes=minutes)
    if close - start < duration:
        return []

    # Booking forms submit minutes, even if an older shift includes seconds.
    minute = start.replace(second=0, microsecond=0)
    if minute < start:
        start = minute + timedelta(minutes=1)

    cursor.execute(
        """
        SELECT starts, ends
        FROM visits
        WHERE (master_id=%s OR client_id=%s)
          AND status <> 'cancelled' AND starts < %s AND ends > %s
        """,
        (master_id, client_id, close, start),
    )
    occupied = cursor.fetchall()
    step = timedelta(minutes=30)
    last_step = (close - start - duration) // step
    result = []
    for offset in range(last_step + 1):
        slot = start + offset * step
        if slot > current and all(
            slot + duration <= visit["starts"] or slot >= visit["ends"]
            for visit in occupied
        ):
            result.append(slot)
    return result


@bp.get("/book")
@roles("client", "admin")
def book():
    current = now()
    date = day(request.args.get("day", current.date().isoformat()))
    service = request.args.get("service", "").strip()
    sid = number(service) if service else None
    mid = request.args.get("master", type=int)
    client_id = g.user["id"]
    if g.user["role"] == "admin":
        client = request.args.get("client", "").strip()
        client_id = number(client) if client else None
    return booking_page(current, date, sid, mid, client_id)


def booking_page(current, date, sid, mid, client_id, *, conflict=False):
    with transaction() as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
        clients = []
        if g.user["role"] == "admin":
            cursor.execute(
                "SELECT id, name, email FROM users WHERE role='client' AND active ORDER BY name, id"
            )
            clients = cursor.fetchall()
            if client_id is not None and not any(client["id"] == client_id for client in clients):
                abort(400, "Выберите активного клиента.")

        cursor.execute(
            """
            SELECT o.*, u.name AS master, m.photo
            FROM offers(%s) AS o
            JOIN masters AS m ON m.id = o.master_id
            JOIN users AS u ON u.id = m.id
            WHERE o.service_id = COALESCE(%s, o.service_id)
            ORDER BY u.name, m.id, o.service_id
            """,
            (date, sid),
        )
        offers = cursor.fetchall()
        first_visit = client_id is not None and is_first_visit(cursor, client_id)
        staff = {
            offer["master_id"]: {
                "id": offer["master_id"],
                "name": offer["master"],
                "photo": offer["photo"],
            }
            for offer in offers
        }
        # A master from a previous service must not filter this service's slots.
        if mid not in staff:
            mid = None

        groups = []
        if sid is not None and client_id is not None:
            for offer in offers:
                if mid is not None and offer["master_id"] != mid:
                    continue
                starts = available_starts(
                    cursor, offer["master_id"], date, offer["duration"], current, client_id
                )
                if starts:
                    times = [slot.strftime("%H:%M") for slot in starts]
                    groups.append(dict(first_visit_offer(offer, first_visit), times=times))

    return render_template(
        "book.html",
        services=services(),
        staff=list(staff.values()),
        groups=groups,
        sid=sid,
        mid=mid,
        date=date,
        clients=clients,
        client_id=client_id,
        conflict=conflict,
    )


@bp.post("/visits")
@roles("client", "admin")
def create():
    master_id = number(request.form.get("master"))
    service_id = number(request.form.get("service"))
    date = day(request.form.get("day"))
    starts = datetime.combine(date, clock(request.form.get("time")))
    is_admin = g.user["role"] == "admin"
    client_id = g.user["id"]
    if is_admin:
        client_id = number(request.form.get("client"))
    elif request.form.get("client") and number(request.form["client"]) != client_id:
        abort(403)

    try:
        visit_id = reserve_visit(master_id, service_id, starts, client_id, is_admin)
    except IntegrityError as error:
        if error.diag.constraint_name != "no_client_overlap":
            raise
        visit_id = None

    if visit_id is None:
        if is_admin:
            return booking_page(now(), date, service_id, master_id, client_id, conflict=True), 409
        abort(409, CLIENT_OVERLAP_MESSAGE)

    current_app.logger.info("Создана запись id=%s", visit_id)
    flash(f"Запись №{visit_id} создана.")
    if is_admin:
        return redirect(url_for("visits.cabinet", day=date.isoformat()), code=303)
    return redirect(url_for("visits.cabinet"), code=303)


def reserve_visit(master_id, service_id, starts, client_id, is_admin):
    date = starts.date()
    with transaction() as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            "SELECT id FROM users WHERE id=%s AND role='client' AND active FOR NO KEY UPDATE",
            (client_id,),
        )
        if cursor.fetchone() is None:
            if is_admin:
                abort(400, "Выберите активного клиента.")
            abort(403)

        # Serialize bookings for this master before reading the price and availability.
        cursor.execute("SELECT id FROM masters WHERE id=%s FOR UPDATE", (master_id,))
        if cursor.fetchone() is None:
            abort(404, "Мастер не найден.")
        cursor.execute(
            "SELECT duration, original, price, discount FROM offers(%s) WHERE master_id=%s AND service_id=%s",
            (date, master_id, service_id),
        )
        offer = cursor.fetchone()
        if offer is None or starts not in available_starts(
            cursor, master_id, date, offer["duration"], now()
        ):
            abort(409, "Это окно уже недоступно. Выберите другое время.")

        ends = starts + timedelta(minutes=offer["duration"])
        cursor.execute(
            """
            SELECT 1
            FROM visits
            WHERE client_id=%s AND status <> 'cancelled' AND starts < %s AND ends > %s
            LIMIT 1
            """,
            (client_id, ends, starts),
        )
        if cursor.fetchone():
            return None

        price = first_visit_offer(offer, is_first_visit(cursor, client_id))["price"]
        cursor.execute(
            """
            INSERT INTO visits (client_id, master_id, service_id, starts, ends, price)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                client_id,
                master_id,
                service_id,
                starts,
                ends,
                price,
            ),
        )
        return cursor.fetchone()["id"]


def cabinet_filters():
    raw_day = request.args.get("day")
    date = day(raw_day) if raw_day is not None else None
    raw_period = request.args.get("period")
    if raw_period is not None and raw_period not in ("1", "7"):
        abort(400, "Выберите календарь на день или неделю.")
    period = int(raw_period) if raw_period is not None else None
    return date, period


@bp.get("/cabinet")
@roles("client", "master", "admin")
def cabinet():
    current = now()
    date, period = cabinet_filters()
    role = g.user["role"]
    filtered = role != "client" or date is not None or period is not None
    date = date or current.date()
    period = period or 1
    conditions = []
    params = []
    if filtered:
        conditions.extend(("v.starts >= %s::date", "v.starts < %s::date + %s"))
        params.extend((date, date, period))
    if role == "client":
        conditions.append("v.client_id=%s")
        params.append(g.user["id"])
    elif role == "master":
        conditions.append("v.master_id=%s")
        params.append(g.user["id"])

    with transaction() as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT v.*, u.name AS master, m.photo AS master_photo, c.name AS client,
                   s.name AS service, s.category, r.rating
            FROM visits AS v
            JOIN masters AS m ON m.id = v.master_id
            JOIN users AS u ON u.id = m.id
            JOIN users AS c ON c.id = v.client_id
            JOIN services AS s ON s.id = v.service_id
            LEFT JOIN reviews AS r ON r.visit_id = v.id
            WHERE """ + " AND ".join(conditions) + " ORDER BY v.starts, v.id",
            params,
        )
        visits = cursor.fetchall()
    return render_template(
        "cabinet.html", visits=visits, date=date, period=period, current=current, filtered=filtered
    )


def locked_visit(cursor, visit_id):
    cursor.execute(
        "SELECT * FROM visits WHERE id=%s FOR UPDATE",
        (visit_id,),
    )
    visit = cursor.fetchone()
    if visit is None:
        abort(404)
    return visit


@bp.post("/visits/<int:visit_id>/cancel")
@roles("client", "admin")
def cancel(visit_id):
    date, period = cabinet_filters()
    is_client = g.user["role"] == "client"
    with transaction() as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
        visit = locked_visit(cursor, visit_id)
        if is_client and visit["client_id"] != g.user["id"]:
            abort(403)
        if visit["status"] != "booked":
            abort(409, "Отменить можно только запланированную запись.")
        if is_client and visit["starts"] - now() < timedelta(hours=2):
            abort(409, "Клиент может отменить запись не позднее чем за два часа до начала.")
        cursor.execute("UPDATE visits SET status='cancelled' WHERE id=%s", (visit_id,))

    flash("Запись отменена.")
    if not is_client and date is None and period is None:
        date = visit["starts"].date()
    return redirect(url_for("visits.cabinet", day=date, period=period), code=303)


@bp.post("/visits/<int:visit_id>/complete")
@roles("master", "admin")
def complete(visit_id):
    with transaction() as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
        visit = locked_visit(cursor, visit_id)
        if g.user["role"] == "master" and visit["master_id"] != g.user["id"]:
            abort(403)
        if visit["status"] != "booked" or visit["ends"] > now():
            abort(409, "Завершить можно только состоявшийся запланированный визит.")
        cursor.execute("UPDATE visits SET status='completed' WHERE id=%s", (visit_id,))

    flash("Визит завершён.")
    return redirect(url_for("visits.cabinet", day=visit["starts"].date().isoformat()), code=303)


@bp.post("/visits/<int:visit_id>/review")
@roles("client")
def review(visit_id):
    rating = number(request.form.get("rating"), 1, 5)
    body = required("body", 2000)
    with transaction() as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
        visit = locked_visit(cursor, visit_id)
        if visit["client_id"] != g.user["id"]:
            abort(403)
        if visit["status"] != "completed":
            abort(409, "Отзыв доступен после завершения визита.")
        cursor.execute(
            """
            INSERT INTO reviews (visit_id, rating, body) VALUES (%s, %s, %s)
            ON CONFLICT (visit_id) DO NOTHING
            RETURNING visit_id
            """,
            (visit_id, rating, body),
        )
        if cursor.fetchone() is None:
            abort(409, "Отзыв об этом визите уже опубликован.")
        cursor.execute("SELECT active FROM users WHERE id=%s", (visit["master_id"],))
        master_active = cursor.fetchone()["active"]

    flash("Отзыв опубликован.")
    if master_active:
        return redirect(url_for("public.profile", mid=visit["master_id"]), code=303)
    return redirect(url_for("visits.cabinet"), code=303)
