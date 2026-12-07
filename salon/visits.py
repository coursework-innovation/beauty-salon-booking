from datetime import datetime, timedelta

from flask import Blueprint, g, render_template, request
from psycopg2.extras import RealDictCursor

from .auth import roles
from .db import transaction
from .forms import day, now, number
from .public import services


bp = Blueprint("visits", __name__)


def free_times(cursor, master_id, date, minutes, current):
    cursor.execute(
        "SELECT opens, closes FROM shifts WHERE master_id=%s AND weekday=%s",
        (master_id, date.weekday()),
    )
    shift = cursor.fetchone()
    if not shift:
        return []

    start = datetime.combine(date, shift["opens"])
    close = datetime.combine(date, shift["closes"])
    cursor.execute(
        """
        SELECT starts, ends
        FROM visits
        WHERE master_id=%s AND status <> 'cancelled' AND starts < %s AND ends > %s
        """,
        (master_id, close, start),
    )
    occupied = cursor.fetchall()
    duration = timedelta(minutes=minutes)
    step = timedelta(minutes=30)
    last_step = (close - start - duration) // step
    result = []
    for offset in range(last_step + 1):
        slot = start + offset * step
        if slot > current and all(
            slot + duration <= visit["starts"] or slot >= visit["ends"]
            for visit in occupied
        ):
            result.append(slot.strftime("%H:%M"))
    return result


@bp.get("/book")
@roles("client", "admin")
def book():
    current = now()
    date = day(request.args.get("day", current.date().isoformat()))
    service = request.args.get("service", "").strip()
    sid = number(service) if service else None
    mid = request.args.get("master", type=int)

    with transaction() as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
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
        if sid is not None:
            for offer in offers:
                if mid is not None and offer["master_id"] != mid:
                    continue
                times = free_times(cursor, offer["master_id"], date, offer["duration"], current)
                if times:
                    groups.append(dict(offer, times=times))

        clients = []
        if g.user["role"] == "admin":
            cursor.execute(
                "SELECT id, name, email FROM users WHERE role='client' AND active ORDER BY name, id"
            )
            clients = cursor.fetchall()

    return render_template(
        "book.html",
        services=services(),
        staff=list(staff.values()),
        groups=groups,
        sid=sid,
        mid=mid,
        date=date,
        clients=clients,
    )
