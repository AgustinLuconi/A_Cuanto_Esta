"""VTEX informa $0 en los productos agotados: se guarda, pero nunca puede leerse como un precio."""
from datetime import timedelta
from decimal import Decimal
from uuid import UUID

import pytest

from app.config.database import get_db
from app.main import app
from app.models.price_history import PriceHistory, Supermarket
from app.scrapers.carrefour import CarrefourScraper
from app.utils.time import utcnow_aware


@pytest.fixture
def client(api_client):
    """Arroz en Vea: $1.000 durante 7 días y hoy agotado en $0."""
    db = next(app.dependency_overrides[get_db]())
    pid = UUID(api_client.products["arroz"])
    for days_ago in range(0, 7):
        db.add(PriceHistory(
            product_id=pid, supermarket=Supermarket.VEA, price=Decimal("0" if days_ago == 0 else "1000"),
            scraped_at=utcnow_aware() - timedelta(days=days_ago), in_stock=days_ago != 0,
        ))
    db.commit()
    return api_client


def test_sold_out_product_is_not_a_price_drop(client):
    assert [m["change_pct"] for m in client.get("/api/v1/analysis/top-movers?days=7").json()] == [0.0]
    assert client.get("/api/v1/analysis/price-index?days=7").json()["avg_change_pct"] == 0.0


def test_history_and_inflation_skip_zero_prices(client):
    pid = client.products["arroz"]
    history = client.get(f"/api/v1/products/{pid}/prices/history?supermarket=vea").json()
    analysis = client.get(f"/api/v1/analysis/price-vs-inflation?product_id={pid}&supermarket=vea").json()

    assert len(history) == 6 and all(float(h["price"]) > 0 for h in history)
    assert analysis["price_end"] == 1000.0 and analysis["price_change_percent"] == 0.0


def test_detail_keeps_the_supermarket_as_sold_out(client):
    data = client.get(f"/api/v1/products/{client.products['arroz']}").json()

    vea = next(p for p in data["current_prices"] if p["supermarket"] == "vea")
    assert vea["in_stock"] is False
    assert data["lowest_price"] == 1300.0


def _vtex(price, list_price, quantity=100):
    return {"productName": "Oblea 41.5 Grs", "linkText": "oblea", "items": [{"sellers": [{"commertialOffer": {
        "Price": price, "ListPrice": list_price, "AvailableQuantity": quantity}}]}]}


def test_vtex_scraper_ignores_cencosud_list_price():
    # Valores reales de disco.com.ar: ListPrice es el precio sin IVA en centavos.
    parsed = CarrefourScraper().parse_product(_vtex(3050.0, 252066.0))

    assert parsed["was_on_sale"] is False and parsed["original_price"] is None


def test_vtex_scraper_keeps_real_discounts_and_marks_zero_as_sold_out():
    assert CarrefourScraper().parse_product(_vtex(700, 1000))["original_price"] == 1000.0
    assert CarrefourScraper().parse_product(_vtex(0, 0))["in_stock"] is False
