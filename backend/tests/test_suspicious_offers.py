"""Ranking de ofertas dudosas (GET /analysis/suspicious-offers) contra la base SQLite de conftest."""
from datetime import timedelta
from decimal import Decimal
from uuid import UUID

import pytest

from app.config.database import get_db
from app.main import app
from app.models.price_history import PriceHistory, Supermarket
from app.services import suspicious_offers as service
from app.utils.time import utcnow_aware

URL = "/api/v1/analysis/suspicious-offers"


@pytest.fixture(autouse=True)
def clean_cache():
    service._cache.clear()
    yield
    service._cache.clear()


@pytest.fixture
def offer(api_client):
    """Crea una oferta de hoy con su historial: por defecto un precio diario durante 30 días."""
    db = next(app.dependency_overrides[get_db]())

    def create(key, supermarket, price, original, past_price, days=range(1, 31), in_stock=True):
        pid = UUID(api_client.products[key])
        db.add(PriceHistory(
            product_id=pid, supermarket=supermarket, price=Decimal(str(price)), in_stock=in_stock,
            original_price=Decimal(str(original)), was_on_sale=True, scraped_at=utcnow_aware(),
        ))
        for d in days:
            db.add(PriceHistory(product_id=pid, supermarket=supermarket, price=Decimal(str(past_price)),
                                scraped_at=utcnow_aware() - timedelta(days=d)))
        db.commit()
    return create


def _get(client, **params):
    response = client.get(URL, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_flags_offer_whose_original_price_was_never_charged(api_client, offer):
    offer("arroz", Supermarket.VEA, 700, 1000, 720)

    data = _get(api_client)

    [item] = data["items"]
    assert item["product_id"] == api_client.products["arroz"] and item["supermarket"] == "vea"
    assert (item["claimed_original_price"], item["real_max_price"]) == (1000.0, 720.0)
    assert item["claimed_discount_pct"] == 0.3
    assert item["real_discount_pct"] == pytest.approx(0.0278, abs=1e-4)
    assert data["supermarkets"] == [{"supermarket": "vea", "checked": 1, "suspicious": 1}]


def test_real_offer_is_checked_but_not_listed(api_client, offer):
    offer("arroz", Supermarket.VEA, 700, 1000, 960)  # 1000 está dentro del 5% de tolerancia

    data = _get(api_client)

    assert data["items"] == []
    assert data["supermarkets"] == [{"supermarket": "vea", "checked": 1, "suspicious": 0}]


@pytest.mark.parametrize("kwargs", [
    {"days": range(1, 10)},  # pocos días
    {"days": range(1, 19)},  # muchos días, pero en menos de 3 semanas
    {"days": range(50, 80)},  # historial viejo, fuera de la ventana
    {"in_stock": False},
])
def test_does_not_judge_without_enough_evidence(api_client, offer, kwargs):
    offer("arroz", Supermarket.VEA, 700, 1000, 720, **kwargs)

    assert _get(api_client) == {"lookback_days": 45, "supermarkets": [], "items": []}


def test_ignores_differences_that_look_like_data_errors(api_client, offer):
    offer("arroz", Supermarket.VEA, 2500, 3200, 1000)

    assert _get(api_client)["supermarkets"] == []


def test_offer_that_already_ended_is_not_listed(api_client, offer):
    offer("arroz", Supermarket.VEA, 700, 1000, 720)
    db = next(app.dependency_overrides[get_db]())
    db.add(PriceHistory(product_id=UUID(api_client.products["arroz"]), supermarket=Supermarket.VEA,
                        price=Decimal("720"), scraped_at=utcnow_aware() + timedelta(seconds=1)))
    db.commit()

    assert _get(api_client)["items"] == []


def test_ranks_by_gap_and_reports_price_increase(api_client, offer):
    offer("arroz", Supermarket.VEA, 700, 1000, 800)  # anuncia 30%, real 12,5%
    offer("gato", Supermarket.VEA, 900, 1200, 800)  # anuncia 25%, pero subió

    items = _get(api_client)["items"]

    assert [i["product_id"] for i in items] == [api_client.products["gato"], api_client.products["arroz"]]
    assert items[0]["real_discount_pct"] == -0.125
    assert len(_get(api_client, limit=1)["items"]) == 1


def test_same_product_appears_once_with_its_worst_case(api_client, offer):
    offer("arroz", Supermarket.VEA, 700, 1000, 720)
    offer("arroz", Supermarket.JUMBO, 700, 800, 720)

    [item] = _get(api_client)["items"]
    assert item["supermarket"] == "vea" and item["also_in"] == ["jumbo"]

    filtered = _get(api_client, supermarket="jumbo")
    assert filtered["items"][0]["supermarket"] == "jumbo" and filtered["items"][0]["also_in"] == ["vea"]
    assert {s["supermarket"] for s in filtered["supermarkets"]} == {"vea", "jumbo"}


def test_rejects_unknown_supermarket(api_client):
    assert api_client.get(URL, params={"supermarket": "nada"}).status_code == 422
