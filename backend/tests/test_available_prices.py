"""
Un precio viejo (más de 72 hs) o sin stock se muestra, pero no puede ganar como "el más barato".
Suma a la base de conftest precios muy bajos que NO deben contar.
"""
from datetime import timedelta
from decimal import Decimal
from uuid import UUID

import pytest

from app.config.database import get_db
from app.main import app
from app.models.price_history import PriceHistory, Supermarket
from app.utils.time import utcnow_aware


@pytest.fixture
def client(api_client):
    db = next(app.dependency_overrides[get_db]())
    leche = UUID(api_client.products["leche"])
    db.add(PriceHistory(product_id=leche, supermarket=Supermarket.LA_ANONIMA, price=Decimal("100"),
                        scraped_at=utcnow_aware() - timedelta(days=10), in_stock=True))
    db.add(PriceHistory(product_id=leche, supermarket=Supermarket.VEA, price=Decimal("200"),
                        scraped_at=utcnow_aware(), in_stock=False))
    db.commit()
    return api_client


def test_detail_shows_every_price_but_only_available_ones_compete(client):
    data = client.get(f"/api/v1/products/{client.products['leche']}").json()

    assert {p["supermarket"] for p in data["current_prices"]} == {"coto", "disco", "la_anonima", "vea"}
    assert data["lowest_price"] == 1500.0 and data["highest_price"] == 1600.0
    assert data["price_difference"] == 100.0


def test_product_without_available_prices_has_no_lowest_price(client):
    data = client.get(f"/api/v1/products/{client.products['gato']}").json()

    assert len(data["current_prices"]) == 1
    assert data["lowest_price"] is None and data["price_difference"] is None


def test_sort_by_price_ignores_unavailable_prices(client):
    items = client.get("/api/v1/products?sort=price_asc").json()["items"]

    assert [i["lowest_price"] for i in items] == [1300.0, 1500.0, 5000.0, None]


def test_price_range_filter_ignores_unavailable_prices(client):
    cheap = client.get("/api/v1/products/search?q=a&price_max=500").json()
    in_range = client.get("/api/v1/products/search?q=a&price_min=1400&price_max=1550").json()

    assert cheap["items"] == [] and cheap["total"] == 0
    assert [i["name"] for i in in_range["items"]] == ["Leche entera La Serenisima 1L"]


def test_compare_best_deal_is_an_available_price(client):
    data = client.get("/api/v1/prices/compare", params={"product_id": client.products["leche"]}).json()

    assert data["best_deal"] == "coto" and float(data["lowest_price"]) == 1500.0


def test_last_update_returns_latest_scrape_with_timezone(client):
    value = client.get("/api/v1/products/last-update").json()["last_updated"]

    assert value.startswith(utcnow_aware().date().isoformat())
    assert value.endswith("Z") or "+" in value
