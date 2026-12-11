from datetime import date, time
from decimal import Decimal
import unittest

from flask import Flask
from werkzeug.exceptions import BadRequest

from salon.auth import email_value, hash_password
from salon.forms import clock, day, money, number


class FormValidation(unittest.TestCase):
    def assert_rejected(self, parser, values):
        for value in values:
            with self.subTest(parser=parser.__name__, value=value):
                with self.assertRaises(BadRequest):
                    parser(value)

    def test_numeric_fields(self):
        self.assertEqual(number("2147483647"), 2147483647)
        self.assert_rejected(number, ("", None, "0", "2147483648", "1.5"))

    def test_money_supports_zero_and_kopecks(self):
        self.assertEqual(money("0"), Decimal("0.00"))
        self.assertEqual(money("1760.50"), Decimal("1760.50"))
        self.assert_rejected(money, ("-1", "1.234", "NaN", "Infinity", "100000000"))

    def test_dates_and_times_have_valid_boundaries(self):
        self.assertEqual(day("2028-02-29"), date(2028, 2, 29))
        self.assert_rejected(day, ("", None, "2026-02-29", "2026-02-30"))
        self.assertEqual(clock("10:30"), time(10, 30))
        self.assertEqual(clock("00:00"), time(0, 0))
        self.assert_rejected(clock, ("24:00", "T2400", "10:60", "10:30:01", "10:30+03:00"))

    def test_auth_form_fields(self):
        app = Flask(__name__)
        with app.test_request_context(method="POST", data={"email": " ALINA@dottie.invalid "}):
            self.assertEqual(email_value(), "alina@dottie.invalid")
        with app.test_request_context(method="POST", data={"email": "без адреса"}):
            with self.assertRaises(BadRequest):
                email_value()
        self.assert_rejected(hash_password, ("short", "я" * 37))
