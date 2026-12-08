"""Flask integration tests for a freshly initialized PostgreSQL database beauty_ci."""

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from decimal import Decimal
from threading import Barrier
from unittest.mock import patch
from urllib.parse import urlparse

from salon import create_app
from salon.auth import COOKIE
from salon.db import transaction
from salon.forms import now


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
        cls.gel = rows("SELECT id FROM services WHERE name='Гель-лак'")[0][0]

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

    def booking(self, date, starts):
        return {
            "master": self.accounts["anna"], "service": self.gel,
            "day": date.isoformat(), "time": starts,
        }

    def test_calendar_competition(self):
        date = self.current.date() + timedelta(days=1)
        payload = self.booking(date, "11:00")
        browsers = [self.login(account) for account in ("ivan", "alina")]
        for browser in browsers:
            page = browser.get("/book", query_string=payload)
            self.assertEqual(page.status_code, 200)
            self.assertIn('name="time" value="11:00"', page.get_data(as_text=True))
        submissions = [(browser, self.form(browser, {**payload, "price": "1"})) for browser in browsers]
        barrier = Barrier(2, timeout=10)

        def reserve(submission):
            browser, data = submission
            barrier.wait()
            return browser.post("/visits", data=data).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(reserve, submissions))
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
        self.post(master, "/manage/tariffs", 403, master=self.accounts["olga"], service=self.gel, price="0")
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
