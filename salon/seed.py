from datetime import datetime, time, timedelta
from secrets import token_urlsafe

import bcrypt
import click

from .db import transaction
from .forms import now

VERSION = "dottie-demo-v1"
MASTERS = (
    ("anna", "Анна", "Ногтевой сервис", 6, 1),
    ("olga", "Ольга", "Ногтевой сервис", 4, 2),
    ("maria", "Мария", "Парикмахер", 8, 3),
    ("elena", "Елена", "Визажист", 5, 4),
    ("sofia", "София", "Парикмахер", 3, 5),
)
SERVICES = (
    ("Наращивание", "Ногти", 60, 2400),
    ("Маникюр", "Ногти", 45, 1500),
    ("Стрижка", "Волосы", 60, 2500),
    ("Укладка", "Волосы", 45, 2100),
    ("Макияж", "Макияж", 60, 3000),
)
TARIFFS = (
    ("anna", "Наращивание", 2200),
    ("anna", "Маникюр", None),
    ("olga", "Наращивание", 2500),
    ("olga", "Маникюр", 1700),
    ("maria", "Стрижка", None),
    ("maria", "Укладка", None),
    ("elena", "Макияж", None),
    ("sofia", "Стрижка", 2300),
    ("sofia", "Укладка", 1900),
)
CARE_TIPS = (
    ("anna", "Уход за кутикулой",
     "Наносите масло на чистую кожу вокруг ногтей после мытья рук."),
    ("olga", "Как подготовить ногти к покрытию",
     "В день записи оставьте крем для рук и масло для кутикулы на потом. Перед покрытием достаточно чистых и сухих ногтей."),
    ("maria", "Как сохранить объём укладки",
     "Дайте волосам остыть после фена и только потом расчешите их. На следующий день можно слегка приподнять пряди у корней пальцами."),
    ("elena", "Как подготовить кожу к макияжу",
     "Перед макияжем нанесите тонкий слой привычного увлажняющего крема. Дайте ему впитаться, чтобы тон лёг ровнее."),
)


def claim_seed_version(cursor, version):
    cursor.execute(
        """
        INSERT INTO seed_versions (version) VALUES (%s)
        ON CONFLICT (version) DO NOTHING RETURNING version
        """,
        (version,),
    )
    return cursor.fetchone() is not None


def add_care_tips(cursor):
    if not claim_seed_version(cursor, "dottie-care-tips-v1"):
        return

    cursor.executemany(
        """
        INSERT INTO articles (brand_id, author_id, kind, title, body)
        SELECT b.id, u.id, 'Совет', %s, %s
        FROM brands b
        JOIN users u ON u.email = %s
        JOIN masters m ON m.id = u.id
        WHERE b.name = 'Dottie'
          AND NOT EXISTS (
              SELECT 1 FROM articles a
              WHERE a.brand_id = b.id AND a.author_id = u.id AND a.title = %s
          )
        """,
        [(title, body, f"{login}@dottie.invalid", title) for login, title, body in CARE_TIPS],
    )


def add_user(cursor, login, name, role, password):
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    cursor.execute(
        """
        INSERT INTO users (name, email, password_hash, role)
        VALUES (%s, %s, %s, %s) RETURNING id
        """,
        (name, f"{login}@dottie.invalid", password_hash, role),
    )
    return cursor.fetchone()[0]


@click.command("seed")
def seed():
    """Загрузить учебный набор Dottie в локальную базу."""
    today = now().date()
    promo_end = today + timedelta(days=30)
    password = token_urlsafe(18)

    with transaction() as connection, connection.cursor() as cursor:
        # метка и данные сохраняются одной транзакцией, в том числе при параллельном запуске seed
        if not claim_seed_version(cursor, VERSION):
            add_care_tips(cursor)
            click.echo("Демоданные уже загружены.")
            return

        ivan = add_user(cursor, "ivan", "Иван", "client", password)
        add_user(cursor, "alina", "Алина", "client", password)
        add_user(cursor, "admin", "Администратор", "admin", password)
        masters = {}
        for login, name, specialty, experience, photo in MASTERS:
            master_id = add_user(cursor, login, name, "master", password)
            masters[login] = master_id
            cursor.execute(
                """
                INSERT INTO masters (id, specialty, bio, experience, photo)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    master_id, specialty, f"{name} консультирует по уходу после процедуры.",
                    experience, f"/static/dottie/assets/master-{photo}.png",
                ),
            )
            cursor.executemany(
                "INSERT INTO shifts (master_id, weekday, opens, closes) VALUES (%s, %s, %s, %s)",
                [(master_id, weekday, time(10), time(19)) for weekday in range(7)],
            )

        services = {}
        for name, category, duration, price in SERVICES:
            cursor.execute(
                """
                INSERT INTO services (name, category, duration, price)
                VALUES (%s, %s, %s, %s) RETURNING id
                """,
                (name, category, duration, price),
            )
            services[name] = cursor.fetchone()[0]

        cursor.executemany(
            "INSERT INTO tariffs (master_id, service_id, price) VALUES (%s, %s, %s)",
            [(masters[master], services[service], price) for master, service, price in TARIFFS],
        )

        extensions = services["Наращивание"]
        anna = masters["anna"]
        yesterday = today - timedelta(days=1)
        cursor.execute(
            """
            INSERT INTO promotions (title, service_id, discount, begins, ends)
            VALUES (%s, %s, %s, %s, %s)
            """,
            ("Наращивание со скидкой 20%", extensions, 20, today, promo_end),
        )
        cursor.execute(
            """
            INSERT INTO visits (client_id, master_id, service_id, starts, ends, price)
            SELECT %s, o.master_id, o.service_id, %s, %s, o.price
            FROM offers(%s) o WHERE o.master_id = %s AND o.service_id = %s
            """,
            (
                ivan, datetime.combine(yesterday, time(12)), datetime.combine(yesterday, time(13)),
                yesterday, anna, extensions,
            ),
        )
        cursor.execute(
            "INSERT INTO works (master_id, title, image) VALUES (%s, %s, %s)",
            (anna, "Полупрозрачное покрытие", "/static/dottie/assets/service-2.png"),
        )
        cursor.execute(
            "INSERT INTO trends (month, title, body) VALUES (%s, %s, %s)",
            (
                today.replace(day=1), "Полупрозрачные оттенки",
                "Молочные и розовые покрытия хорошо смотрятся на коротких ногтях.",
            ),
        )
        cursor.execute(
            "INSERT INTO brands (name, body) VALUES (%s, %s)",
            ("Dottie", "Салон красоты с услугами по уходу за волосами и ногтями."),
        )
        add_care_tips(cursor)

    click.echo(f"Демоданные загружены {today:%d.%m.%Y} по Москве. Акция до {promo_end:%d.%m.%Y} включительно.")
    click.echo("Учебные аккаунты: ivan@dottie.invalid, alina@dottie.invalid, anna@dottie.invalid, admin@dottie.invalid.")
    click.echo(f"Пароль для учебных аккаунтов: {password}")
