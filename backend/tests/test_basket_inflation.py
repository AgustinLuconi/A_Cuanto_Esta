"""Inflación personal (POST /analysis/basket-inflation) contra la base SQLite de conftest."""
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from app.config.database import get_db
from app.main import app
from app.models.indec_observation import IndecObservation
from app.models.price_history import PriceHistory, Supermarket
from app.utils.time import utcnow_aware

URL = "/api/v1/analysis/basket-inflation"


@pytest.fixture
def db(api_client):
    return next(app.dependency_overrides[get_db]())


def _price(db, client, key, supermarket, value, days_ago, in_stock=True):
    db.add(PriceHistory(
        product_id=UUID(client.products[key]), supermarket=supermarket, price=Decimal(str(value)),
        scraped_at=utcnow_aware() - timedelta(days=days_ago), in_stock=in_stock,
    ))
    db.commit()


def _ipc(db, period, value, food=False):
    db.add(IndecObservation(
        dataset="ipc_nacional", classifier="COICOP Argentina 2019" if food else "IPC",
        level="x", series_code="01" if food else "0", series_name="x", region="Nacional",
        indicator="", indicator_type="v_m", period=period, value=Decimal(str(value)),
    ))
    db.commit()


def _ask(client, *items, days=30):
    body = {"items": [{"product_id": client.products.get(k, k), "qty": q} for k, q in items], "days": days}
    response = client.post(URL, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_weights_products_by_quantity(api_client, db):
    # hoy: leche coto $1.500, arroz carrefour $1.300
    _price(db, api_client, "leche", Supermarket.COTO, 1200, 30)
    _price(db, api_client, "arroz", Supermarket.CARREFOUR, 1300, 30)

    data = _ask(api_client, ("leche", 2), ("arroz", 1))

    assert (data["start_total"], data["end_total"]) == (3700.0, 4300.0)
    assert data["change_pct"] == pytest.approx(600 / 3700, abs=1e-4)
    assert {p["change_pct"] for p in data["products"]} == {0.25, 0.0}
    assert data["excluded_ids"] == []


def test_only_compares_supermarkets_present_at_both_ends(api_client, db):
    # Vea era el más barato pero hoy no tiene precio: no puede hacer parecer que la leche subió 200%.
    _price(db, api_client, "leche", Supermarket.VEA, 500, 30)
    _price(db, api_client, "leche", Supermarket.DISCO, 1600, 30)

    data = _ask(api_client, ("leche", 1))

    assert data["change_pct"] == 0.0 and data["end_total"] == 1600.0


def test_start_price_is_the_closest_in_stock_one(api_client, db):
    _price(db, api_client, "arroz", Supermarket.CARREFOUR, 900, 32)
    _price(db, api_client, "arroz", Supermarket.CARREFOUR, 1000, 31)
    _price(db, api_client, "arroz", Supermarket.CARREFOUR, 1, 30, in_stock=False)
    _price(db, api_client, "arroz", Supermarket.CARREFOUR, 1100, 28)

    assert _ask(api_client, ("arroz", 1))["start_total"] == 1000.0


def test_products_without_comparable_history_are_reported(api_client, db):
    _price(db, api_client, "arroz", Supermarket.CARREFOUR, 1000, 30)
    _price(db, api_client, "gato", Supermarket.COTO, 1000, 30)  # hoy sin stock
    _price(db, api_client, "leche", Supermarket.COTO, 1000, 40)  # fuera del margen
    unknown = str(uuid4())

    data = _ask(api_client, ("arroz", 1), ("gato", 1), ("leche", 1), (unknown, 1))

    assert data["change_pct"] == 0.3
    assert set(data["excluded_ids"]) == {api_client.products["gato"], api_client.products["leche"], unknown}


def test_without_any_history_there_is_no_number(api_client, db):
    data = _ask(api_client, ("arroz", 1))

    assert data["change_pct"] is None and data["start_total"] is None
    assert data["products"] == [] and data["official"] is None


def test_official_inflation_compounds_latest_published_months(api_client, db):
    for month, general, food in ((8, 9.0, 9.0), (9, 2.0, 3.0), (10, 3.0, 1.0)):
        _ipc(db, date(2026, month, 1), general)
        _ipc(db, date(2026, month, 1), food, food=True)

    one = _ask(api_client, ("arroz", 1), days=30)["official"]
    two = _ask(api_client, ("arroz", 1), days=60)["official"]

    assert one == {"months": ["2026-10-01"], "general_pct": 0.03, "food_pct": 0.01}
    assert two["months"] == ["2026-09-01", "2026-10-01"]
    assert two["general_pct"] == pytest.approx(0.0506) and two["food_pct"] == pytest.approx(0.0403)


def test_official_inflation_tolerates_missing_data(api_client, db):
    _ipc(db, date(2026, 10, 1), 3.0)

    assert _ask(api_client, ("arroz", 1), days=30)["official"]["food_pct"] is None
    assert _ask(api_client, ("arroz", 1), days=90)["official"] is None  # faltan meses


@pytest.mark.parametrize("body", [
    {"items": []},
    {"items": [{"product_id": str(uuid4()), "qty": 0}]},
    {"items": [{"product_id": str(uuid4())}], "days": 45},
    {"items": [{"product_id": str(uuid4())}] * 101},
])
def test_rejects_invalid_requests(api_client, body):
    assert api_client.post(URL, json=body).status_code == 422
