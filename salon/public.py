from flask import Blueprint, abort, render_template, request
from psycopg2.extras import RealDictCursor

from .db import transaction
from .dottie_journal import featured_issue, issues
from .forms import money, now, number

bp = Blueprint("public", __name__)


def _fetch_all(sql, params=()):
    with transaction() as connection:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()


def services():
    return _fetch_all(
        """
        SELECT *
        FROM services
        WHERE active
        ORDER BY category, name
        """
    )


def directory():
    service = request.args.get("service", "").strip()
    budget = request.args.get("budget", "").strip().replace(",", ".")
    query = request.args.get("q", "").strip()
    sort = "price" if request.args.get("sort") == "price" else "rating"

    service_id = number(service) if service else None
    budget_limit = money(budget) if budget else None

    masters = _fetch_all(
        """
        WITH ratings AS (
            SELECT v.master_id, ROUND(AVG(r.rating), 1) AS rating
            FROM reviews r
            JOIN visits v ON v.id = r.visit_id
            GROUP BY v.master_id
        )
        SELECT m.id, u.name, m.specialty, m.photo, m.experience,
               r.rating, MIN(o.price) AS min_price
        FROM masters m
        JOIN users u ON u.id = m.id
        JOIN offers(%s) o ON o.master_id = m.id
        LEFT JOIN ratings r ON r.master_id = m.id
        WHERE u.active
          AND o.service_id = COALESCE(%s, o.service_id)
          AND (
              STRPOS(LOWER(u.name), LOWER(%s)) > 0
              OR STRPOS(LOWER(m.specialty), LOWER(%s)) > 0
          )
        GROUP BY m.id, u.name, r.rating
        HAVING MIN(o.price) <= COALESCE(%s, MIN(o.price))
        ORDER BY CASE WHEN %s = 'price' THEN MIN(o.price) END,
                 r.rating DESC NULLS LAST, m.id
        """,
        (now().date(), service_id, query, query, budget_limit, sort),
    )

    return dict(
        masters=masters,
        services=services(),
        service=service,
        budget=budget,
        q=query,
        sort=sort,
    )


def current_promos():
    today = now().date()
    return _fetch_all(
        """
        SELECT p.*, s.name AS service, u.name AS master,
               MIN(o.original) AS original, MIN(o.price) AS price,
               MIN(o.price) <> MAX(o.price) AS varies
        FROM promotions p
        JOIN services s ON s.id = p.service_id
        JOIN offers(%s) o ON o.service_id = p.service_id
            AND (p.master_id IS NULL OR p.master_id = o.master_id)
            AND o.discount = p.discount
        LEFT JOIN users u ON u.id = p.master_id
        WHERE %s BETWEEN p.begins AND p.ends
        GROUP BY p.id, s.name, u.name
        ORDER BY p.ends, p.id
        """,
        (today, today),
    )


@bp.get("/")
def home():
    return render_template("home.html", **directory(), promos=current_promos(), issues=issues.values())


@bp.get("/masters")
def masters():
    return render_template("masters.html", **directory())


@bp.get("/masters/<int:mid>")
def profile(mid):
    result = _fetch_all(
        """
        SELECT m.*, u.name
        FROM masters m
        JOIN users u ON u.id = m.id
        WHERE m.id = %s AND u.active
        """,
        (mid,),
    )
    if not result:
        abort(404)

    reviews = _fetch_all(
        """
        SELECT r.*, u.name, ROUND(AVG(r.rating) OVER (), 1) AS average_rating
        FROM reviews r
        JOIN visits v ON v.id = r.visit_id
        JOIN users u ON u.id = v.client_id
        WHERE v.master_id = %s
        ORDER BY v.starts DESC
        """,
        (mid,),
    )

    return render_template(
        "profile.html",
        m=result[0],
        reviews=reviews,
        rating=reviews[0]["average_rating"] if reviews else None,
        offers=_fetch_all(
            "SELECT * FROM offers(%s) WHERE master_id = %s ORDER BY name",
            (now().date(), mid),
        ),
        works=_fetch_all(
            "SELECT * FROM works WHERE master_id = %s ORDER BY id DESC",
            (mid,),
        ),
        shifts=_fetch_all(
            "SELECT * FROM shifts WHERE master_id = %s ORDER BY weekday",
            (mid,),
        ),
    )


@bp.get("/services")
def service_list():
    return render_template(
        "services.html",
        services=services(),
        prices=_fetch_all(
            """
            SELECT o.*, u.name AS master, m.photo
            FROM offers(%s) o
            JOIN masters m ON m.id = o.master_id
            JOIN users u ON u.id = o.master_id
            ORDER BY o.price, u.name
            """,
            (now().date(),),
        ),
    )


@bp.get("/promotions")
def promotions():
    return render_template("promos.html", promos=current_promos())


@bp.get("/journal")
def journal():
    return journal_materials()


@bp.get("/journal/materials")
def journal_materials():
    month = now().date().replace(day=1)
    issue, most_viewed = featured_issue(month)
    return render_template(
        "journal.html",
        issues=issues.values(),
        featured=issue,
        most_viewed=most_viewed,
        trends=_fetch_all(
            "SELECT title, body FROM trends WHERE month=%s ORDER BY id DESC",
            (month,),
        ),
        brands=_fetch_all("SELECT * FROM brands ORDER BY name"),
        articles=_fetch_all(
            """
            SELECT a.*, u.name AS author, m.id AS master_id, m.photo, m.specialty
            FROM articles a
            JOIN users u ON u.id = a.author_id
            LEFT JOIN masters m ON m.id = u.id AND u.active
            ORDER BY a.id DESC
            """
        ),
    )
