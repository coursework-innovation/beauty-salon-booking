from datetime import date, time
from decimal import Decimal
import pytest
from werkzeug.exceptions import BadRequest

from salon.forms import clock, day, money, number


def test_number_valid():
    assert number("5") == 5
    assert number("1", low=1, high=10) == 1
    assert number("10", low=1, high=10) == 10


def test_number_invalid():
    with pytest.raises(BadRequest):
        number("0", low=1, high=10)
    with pytest.raises(BadRequest):
        number("11", low=1, high=10)
    with pytest.raises(BadRequest):
        number("abc")


def test_money_valid():
    assert money("1500.00") == Decimal("1500.00")
    assert money("0.00") == Decimal("0.00")


def test_money_invalid():
    with pytest.raises(BadRequest):
        money("-100.00")
    with pytest.raises(BadRequest):
        money("1500.123")
    with pytest.raises(BadRequest):
        money("бесплатно")


def test_day_valid():
    assert day("2026-12-03") == date(2026, 12, 3)


def test_day_invalid():
    with pytest.raises(BadRequest):
        day("03.12.2026")
    with pytest.raises(BadRequest):
        day("2026-13-40")


def test_clock_valid():
    assert clock("14:30") == time(14, 30)


def test_clock_invalid():
    with pytest.raises(BadRequest):
        clock("25:00")
    with pytest.raises(BadRequest):
        clock("14:30:15")
