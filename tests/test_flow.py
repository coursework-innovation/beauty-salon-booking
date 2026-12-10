"""Flask integration tests for a freshly initialized PostgreSQL database beauty_ci."""

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from decimal import Decimal
from threading import Barrier
from unittest.mock import patch
from urllib.parse import urlparse

from psycopg2.errors import DeadlockDetected, ExclusionViolation

from salon import create_app
from salon.auth import COOKIE
from salon.db import transaction
from salon.forms import now
from salon.visits import FIRST_VISIT_DISCOUNT


DEMO_PASSWORD = "only-used-by-f21-tests"


def rows(statement, params=()):
    with transaction() as connection, connection.cursor() as cursor:
        cursor.execute(statement, params)
        return cursor.fetchall()


class SalonFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("PGDATABASE") != "beauty_ci":
            raise RuntimeError("Set PGDATABASE=beauty_ci for the integration tests.")
        if rows("SELECT current_database()") != [("beauty_ci",)]:
            raise RuntimeError("The tests require a separate beauty_ci database.")
        if rows("SELECT 1 FROM users LIMIT 1"):
            raise RuntimeError("Initialize a clean beauty_ci database before running the tests.")

        cls.app = create_app()
        cls.app.config["TESTING"] = True
        cls.current = datetime.combine(now().date(), time(9))
        for module in ("salon", "salon.manage", "salon.public", "salon.seed", "salon.visits"):
            cls.enterClassContext(patch(f"{module}.now", return_value=cls.current))
        with patch("salon.seed.token_urlsafe", return_value=DEMO_PASSWORD):
            result = cls.app.test_cli_runner().invoke(args=["seed"])
        if result.exit_code:
            raise RuntimeError("The demo seed failed on beauty_ci.") from result.exception

        cls.accounts = dict(rows("SELECT split_part(email, '@', 1), id FROM users"))
        services = rows("SELECT id FROM services WHERE name = %s", ("Наращивание",))
        if not services:
            raise RuntimeError("Demo seed did not create the Наращивание service.")
        cls.extensions = services[0][0]

    def form(self, browser, fields):
        self.assertEqual(browser.get("/login").status_code, 200)
        with browser.session_transaction() as session:
            return {**fields, "csrf": session["csrf"]}

    def post(self, browser, path, status, **fields):
        response = browser.post(path, data=self.form(browser, fields))
        self.assertEqual(response.status_code, status, path)
        return response

    def login(self, account):
        browser = self.app.test_client()
        self.post(
            browser, "/login", 303,
            email=f"{account}@dottie.invalid", password=DEMO_PASSWORD,
        )
        return browser

    def booking(self, date, starts, master="anna"):
        return {
            "master": self.accounts[master], "service": self.extensions,
            "day": date.isoformat(), "time": starts,
        }

    def submit_concurrently(self, requests):
        submissions = [(browser, self.form(browser, fields)) for browser, fields in requests]
        barrier = Barrier(len(submissions), timeout=10)

        def reserve(submission):
            browser, data = submission
            barrier.wait()
            return browser.post("/visits", data=data).status_code

        with ThreadPoolExecutor(max_workers=len(submissions)) as pool:
            return list(pool.map(reserve, submissions))

    def test_first_visit_offer_is_visible_after_promotions_end(self):
        guest = self.app.test_client()
        with patch("salon.public.now", return_value=self.current + timedelta(days=31)):
            page = guest.get("/promotions")

        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        self.assertIn('id="first-visit"', html)
        self.assertIn(f'−{FIRST_VISIT_DISCOUNT}%', html)
        self.assertIn("Временных акций на отдельные услуги пока нет", html)
        self.assertNotIn('id="promo-', html)

    def test_calendar_competition(self):
        date = self.current.date() + timedelta(days=1)
        payload = self.booking(date, "11:00")
        browsers = [self.login(account) for account in ("ivan", "alina")]
        for browser in browsers:
            page = browser.get("/book", query_string=payload)
            self.assertEqual(page.status_code, 200)
            self.assertIn('name="time" value="11:00"', page.get_data(as_text=True))
        statuses = self.submit_concurrently(
            [(browser, {**payload, "price": "1"}) for browser in browsers]
        )
        self.assertCountEqual(statuses, (303, 409))

        starts = datetime.combine(date, time(11))
        client_id = self.accounts["ivan"] if statuses[0] == 303 else self.accounts["alina"]
        booked = rows(
            """
            SELECT client_id, ends, price, status FROM visits
            WHERE master_id=%s AND starts=%s
            """,
            (self.accounts["anna"], starts),
        )
        self.assertEqual(booked, [(client_id, starts + timedelta(hours=1), Decimal("1760"), "booked")])
        losing_browser = browsers[statuses.index(409)]
        self.post(losing_browser, "/visits", 409, **self.booking(date, "11:30"))

    def test_client_cannot_book_overlapping_visits_with_different_masters(self):
        date = self.current.date() + timedelta(days=3)
        customer = self.login("ivan")
        admin = self.login("admin")
        client_id = self.accounts["ivan"]
        with_anna = self.booking(date, "11:00")
        with_olga = self.booking(date, "11:00", master="olga")

        statuses = self.submit_concurrently(
            [(customer, with_anna), (admin, {**with_olga, "client": client_id})]
        )
        self.assertCountEqual(statuses, (303, 409))

        winner, other_master = ("anna", "olga") if statuses[0] == 303 else ("olga", "anna")
        starts = datetime.combine(date, time(11))
        ends = starts + timedelta(hours=1)
        self.assertEqual(
            rows(
                "SELECT master_id, starts, ends FROM visits WHERE client_id = %s AND starts = %s",
                (client_id, starts),
            ),
            [(self.accounts[winner], starts, ends)],
        )

        overlapping = self.booking(date, "11:30", master=other_master)
        page = customer.get("/book", query_string=overlapping)
        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        self.assertNotIn('name="time" value="11:30"', html)
        self.assertIn('name="time" value="12:00"', html)
        manicure_id = rows("SELECT id FROM services WHERE name = %s", ("Маникюр",))[0][0]
        admin_booking = {**overlapping, "service": manicure_id, "client": client_id}
        page = admin.get("/book", query_string=admin_booking)
        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        self.assertNotIn('name="time" value="11:30"', html)
        self.assertIn('name="time" value="12:00"', html)
        conflict = self.post(admin, "/visits", 409, **admin_booking)
        html = conflict.get_data(as_text=True)
        self.assertIn("data-booking-conflict", html)
        self.assertIn("В это время у клиента уже назначена другая процедура.", html)
        self.assertIn(f'<option value="{client_id}" selected>Иван', html)
        self.assertIn(f'name="service" value="{manicure_id}"', html)
        self.assertNotIn('name="time" value="11:30"', html)
        self.assertIn('name="time" value="12:00"', html)
        self.post(admin, "/visits", 303, **{**admin_booking, "time": "12:00"})

    def insert_visit(self, client, master, starts):
        return rows(
            """
            INSERT INTO visits (client_id, master_id, service_id, starts, ends, price)
            VALUES (%s, %s, %s, %s, %s, 2200) RETURNING id
            """,
            (
                self.accounts[client], self.accounts[master], self.extensions,
                starts, starts + timedelta(hours=1),
            ),
        )[0][0]

    def test_database_client_overlap_boundaries_and_cancellation(self):
        starts = datetime.combine(self.current.date() + timedelta(days=4), time(18))
        during = starts + timedelta(minutes=30)
        end = starts + timedelta(hours=1)
        first = self.insert_visit("ivan", "anna", starts)
        with self.assertRaises(ExclusionViolation) as conflict:
            self.insert_visit("ivan", "olga", during)
        self.assertEqual(conflict.exception.diag.constraint_name, "no_client_overlap")
        self.insert_visit("ivan", "olga", end)
        self.insert_visit("alina", "sofia", during)

        rows("UPDATE visits SET status='cancelled' WHERE id=%s RETURNING id", (first,))
        self.insert_visit("ivan", "olga", starts)

    def test_database_rejects_concurrent_overlapping_client_visits(self):
        starts = datetime.combine(self.current.date() + timedelta(days=5), time(18))
        barrier = Barrier(2, timeout=10)

        def reserve(master):
            barrier.wait()
            try:
                self.insert_visit("ivan", master, starts)
            except ExclusionViolation as conflict:
                self.assertEqual(conflict.diag.constraint_name, "no_client_overlap")
                return False
            except DeadlockDetected:
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(reserve, ("anna", "olga")), (True, False))
        self.assertEqual(
            rows("SELECT count(*) FROM visits WHERE client_id=%s AND starts=%s", (self.accounts["ivan"], starts)),
            [(1,)],
        )

    def test_roles_and_ownership(self):
        guest = self.app.test_client()
        request = guest.get("/book")
        self.assertEqual(request.status_code, 302)
        self.assertEqual(urlparse(request.location).path, "/login")
        self.assertEqual(guest.post("/login").status_code, 400)

        customer = self.login("ivan")
        outsider = self.login("alina")
        master = self.login("anna")
        admin = self.login("admin")
        self.assertEqual(customer.get("/manage").status_code, 403)
        self.assertEqual(master.get("/manage").status_code, 200)
        self.assertEqual(admin.get("/manage").status_code, 200)
        self.post(master, "/manage/tariffs", 403, master=self.accounts["olga"], service=self.extensions, price="0")
        self.post(master, "/manage/trends", 403)

        date = self.current.date() + timedelta(days=2)
        payload = self.booking(date, "12:00")
        self.post(customer, "/visits", 403, **payload, client=self.accounts["alina"])
        self.post(customer, "/visits", 303, **payload)
        starts = datetime.combine(date, time(12))
        visit_id = rows(
            "SELECT id FROM visits WHERE master_id=%s AND starts=%s",
            (self.accounts["anna"], starts),
        )[0][0]
        path = f"/visits/{visit_id}/cancel"
        self.post(outsider, path, 403)
        self.post(master, f"/visits/{visit_id}/complete", 409)
        self.post(
            master, "/manage/shift", 409, master=self.accounts["anna"],
            weekday=date.weekday(), opens="10:00", closes="12:30",
        )
        with patch("salon.visits.now", return_value=starts - timedelta(minutes=119)):
            self.post(customer, path, 409)
        with patch("salon.visits.now", return_value=starts - timedelta(minutes=120)):
            self.post(customer, path, 303)
        self.assertEqual(rows("SELECT status FROM visits WHERE id=%s", (visit_id,)), [("cancelled",)])

    def test_logout_revokes_token(self):
        browser = self.login("ivan")
        token = browser.get_cookie(COOKIE).value
        other_browser = self.app.test_client()
        other_browser.set_cookie(COOKIE, token)
        self.assertEqual(other_browser.get("/cabinet").status_code, 200)

        self.post(browser, "/logout", 303)
        response = other_browser.get("/cabinet")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(urlparse(response.location).path, "/login")

    def test_completed_visit_has_one_owner_review(self):
        customer = self.login("ivan")
        outsider = self.login("alina")
        master = self.login("anna")
        yesterday = self.current.date() - timedelta(days=1)
        vid = rows(
            "SELECT id FROM visits WHERE client_id=%s AND master_id=%s AND starts::date=%s",
            (self.accounts["ivan"], self.accounts["anna"], yesterday),
        )[0][0]
        path = f"/visits/{vid}/review"
        body = "Спасибо за работу, проверка F21."
        self.post(customer, path, 409, rating=5, body=body)
        self.post(master, f"/visits/{vid}/complete", 303)
        self.post(outsider, path, 403, rating=5, body=body)
        response = self.post(customer, path, 303, rating=5, body=body)
        self.assertEqual(response.location, f"/masters/{self.accounts['anna']}")
        self.post(customer, path, 409, rating=5, body=body)
        self.assertEqual(rows("SELECT rating, body FROM reviews WHERE visit_id=%s", (vid,)), [(5, body)])
        profile = self.app.test_client().get(response.location)
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.get_data(as_text=True).count(body), 1)

    def test_admin_sees_stored_first_visit_price_even_after_cancellation(self):
        newcomer = self.app.test_client()
        email = "first-visit@dottie.invalid"
        self.post(
            newcomer, "/register", 303,
            name="Гость приёмки", email=email, password=DEMO_PASSWORD,
        )
        client_id = rows("SELECT id FROM users WHERE email=%s", (email,))[0][0]
        manicure = rows("SELECT id FROM services WHERE name=%s", ("Маникюр",))[0][0]
        date = self.current.date() + timedelta(days=10)
        fields = {**self.booking(date, "11:00"), "service": manicure}
        admin = self.login("admin")

        page = admin.get("/book", query_string=fields)
        self.assertEqual(page.status_code, 200)
        self.assertNotIn('name="time" value=', page.get_data(as_text=True))

        fields["client"] = client_id
        page = admin.get("/book", query_string=fields)
        self.assertEqual(page.status_code, 200)
        self.assertIn("<b>1 200 ₽</b>", page.get_data(as_text=True))
        self.post(admin, "/visits", 303, **fields)

        visit_id, price = rows("SELECT id, price FROM visits WHERE client_id=%s", (client_id,))[0]
        self.assertEqual(price, Decimal("1200.00"))
        page = admin.get("/book", query_string={**fields, "time": "12:00"})
        self.assertIn("<b>1 500 ₽</b>", page.get_data(as_text=True))
        self.post(admin, f"/visits/{visit_id}/cancel", 303)

        page = admin.get("/book", query_string=fields)
        self.assertIn("<b>1 200 ₽</b>", page.get_data(as_text=True))
        self.assertIn('name="time" value="11:00"', page.get_data(as_text=True))
        self.post(admin, "/visits", 303, **fields)
        self.assertEqual(
            rows("SELECT price, status FROM visits WHERE client_id=%s ORDER BY id", (client_id,)),
            [(Decimal("1200.00"), "cancelled"), (Decimal("1200.00"), "booked")],
        )

    def test_admin_must_resolve_bookings_before_disabling_master(self):
        date = self.current.date() + timedelta(days=11)
        starts = datetime.combine(date, time(11))
        visit_id = self.insert_visit("ivan", "olga", starts)
        uid = self.accounts["olga"]
        admin = self.login("admin")
        master = self.login("olga")
        self.addCleanup(self.post, admin, "/manage/users", 303, id=uid, active="yes")

        conflict = self.post(admin, "/manage/users", 409, id=uid, active="no")
        self.assertIn("У мастера Ольга есть запланированные записи", conflict.get_data(as_text=True))
        self.assertIn(f"/cabinet?day={date}#visit-{visit_id}", conflict.get_data(as_text=True))
        self.assertEqual(master.get("/cabinet").status_code, 200)

        self.post(admin, f"/visits/{visit_id}/cancel", 303)
        self.post(admin, "/manage/users", 303, id=uid, active="no")
        self.assertEqual(master.get("/cabinet").status_code, 302)
        self.assertEqual(
            rows("SELECT status, price FROM visits WHERE id=%s", (visit_id,)),
            [("cancelled", Decimal("2200.00"))],
        )

    def test_client_can_filter_own_visits_by_day_and_week(self):
        date = self.current.date() + timedelta(days=14)
        starts = datetime.combine(date, time(11))
        today = self.insert_visit("ivan", "anna", starts)
        later = self.insert_visit("ivan", "anna", starts + timedelta(days=3))
        other = self.insert_visit("alina", "olga", starts)
        client = self.login("ivan")

        for params, visible in (
            ({"day": date, "period": 1}, {today}),
            ({"day": date, "period": 7}, {today, later}),
            ({}, {today, later}),
        ):
            with self.subTest(params=params):
                page = client.get("/cabinet", query_string=params)
                self.assertEqual(page.status_code, 200)
                html = page.get_data(as_text=True)
                for visit_id in (today, later, other):
                    self.assertEqual(f'id="visit-{visit_id}"' in html, visit_id in visible)

    def test_current_trend_is_public_in_journal(self):
        admin = self.login("admin")
        month = self.current.date().replace(day=1)
        later = (month + timedelta(days=32)).replace(day=1)
        self.post(
            admin, "/manage/trends", 303, month=month.strftime("%Y-%m"),
            title="Тренд для приёмки", body="Розовый полупрозрачный маникюр.",
        )
        self.post(
            admin, "/manage/trends", 303, month=later.strftime("%Y-%m"),
            title="Тренд следующего месяца", body="Будущая публикация.",
        )

        guest = self.app.test_client()
        for path in ("/journal", "/journal/materials"):
            with self.subTest(path=path):
                page = guest.get(path)
                self.assertEqual(page.status_code, 200)
                html = page.get_data(as_text=True)
                self.assertIn("Тренд для приёмки", html)
                self.assertIn("Розовый полупрозрачный маникюр.", html)
                self.assertNotIn("Тренд следующего месяца", html)
