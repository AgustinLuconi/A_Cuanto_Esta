"""Dos artículos distintos de un mismo supermercado no pueden compartir producto."""
import json
import os
import sys
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.price_history import PriceHistory, Supermarket
from app.models.product import Product, ProductCategory, ProductUnit
from app.models.product_alias import MatchType, ProductAlias
from app.scrapers.coto import CotoScraper
from app.services.mixed_articles import find_mixed_articles, prices_conflict
from app.utils.time import utcnow_aware

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import split_mixed_articles as script  # noqa: E402

NAME = "Toallas Húmedas Huggies Triple Proteccion X48"


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    for model in (Product, ProductAlias, PriceHistory):
        model.__table__.create(engine)
    session = sessionmaker(bind=engine, autoflush=False)()  # como en producción
    yield session
    session.close()


def _url(code):
    return f"https://www.cotodigital.com.ar/sitios/cdigi/p/_/R-{code}-{code}-200"


def _raw(code, price, name=NAME):
    return {"data": {"id": f"prod{code}", "sku_display_name": name, "product_list_price": price,
                     "url": f"_/R-{code}-{code}-200", "store_availability": ["x"]}}


def _save(db, code, price, name=NAME):
    scraper = CotoScraper()
    scraper._save_product(db, scraper.parse_product(_raw(code, price, name)))


def _article(db, code):
    return db.query(ProductAlias).filter_by(alias_id=f"coto_{code}").one().canonical_product_id


def test_prices_conflict_uses_a_tolerance_and_ignores_zero():
    assert prices_conflict(100, 106) and prices_conflict(106, 100)
    assert not prices_conflict(100, 105) and not prices_conflict(0, 100)


def test_new_article_with_another_price_gets_its_own_product(db):
    _save(db, "001", 5416)
    _save(db, "002", 12020)  # misma corrida, todavía sin commit
    db.commit()

    assert _article(db, "001") != _article(db, "002")


def test_variants_at_the_same_price_stay_together(db):
    _save(db, "001", 5416)
    _save(db, "002", 5416)
    db.commit()

    assert _article(db, "001") == _article(db, "002")


def test_other_supermarkets_can_have_another_price(db):
    _save(db, "001", 5416)
    db.commit()
    product = db.query(Product).one()
    data = {**CotoScraper().parse_product(_raw("x", 9000)), "barcode": None, "url": "https://disco/x/p"}
    with patch("app.scrapers.base.find_matching_product", return_value=(product, 0.95)):
        matched, is_new = CotoScraper()._get_or_create_product(db, None, "disco", data)

    assert matched.id == product.id and is_new is False


@pytest.fixture
def mixed(db):
    """Producto del artículo 001 con el 002 (otro precio) y el 003 (mismo precio) unidos."""
    product = Product(name=NAME, normalized_name=NAME.lower(), barcode="coto_001",
                      category=ProductCategory.LIMPIEZA, unit=ProductUnit.UNIDAD)
    db.add(product)
    db.flush()
    for code, price in (("001", 5416), ("002", 12020), ("003", 5416)):
        db.add(ProductAlias(alias_source="coto", alias_id=f"coto_{code}", canonical_product_id=product.id,
                            match_type=MatchType.FUZZY, confidence=0.9))
        for days in (0, 1, 60):
            db.add(PriceHistory(product_id=product.id, supermarket=Supermarket.COTO, price=Decimal(price),
                                url=_url(code), scraped_at=utcnow_aware() - timedelta(days=days)))
    db.commit()
    return product


class FakeCoto(CotoScraper):
    results = [_raw("001", 5416), _raw("002", 12020, "Toallas Húmedas Huggies Triple Proteccion Pack X3")]

    def search(self, query, page=1, per_page=None):
        return {"response": {"results": self.results}}


def test_finds_only_the_article_with_another_price(db, mixed):
    [item] = find_mixed_articles(db)

    assert item.alias.alias_id == "coto_002" and (item.price, item.main_price) == (12020.0, 5416.0)
    assert len(item.price_ids) == 3  # también el historial viejo


def test_old_price_changes_are_not_a_conflict(db, mixed):
    # 003 dejó de verse antes de que subiera el principal: se compara el último día compartido.
    db.query(PriceHistory).filter(PriceHistory.url == _url("002")).delete()
    db.query(PriceHistory).filter(PriceHistory.url == _url("003"), PriceHistory.scraped_at >
                                  utcnow_aware() - timedelta(hours=1)).delete()
    db.query(PriceHistory).filter(PriceHistory.url == _url("001"), PriceHistory.scraped_at >
                                  utcnow_aware() - timedelta(hours=1)).update({"price": Decimal(7000)})
    db.commit()

    assert find_mixed_articles(db) == []


def test_dry_run_changes_nothing(db, mixed, tmp_path):
    assert script.run(db, FakeCoto(), apply=False, backup_dir=None, out=lambda *_: None) == 1

    assert db.query(Product).count() == 1 and list(tmp_path.iterdir()) == []
    assert _article(db, "002") == mixed.id


def test_apply_moves_the_article_with_its_history_and_keeps_a_backup(db, mixed, tmp_path):
    assert script.run(db, FakeCoto(), apply=True, backup_dir=str(tmp_path), out=lambda *_: None) == 1

    new_id = _article(db, "002")
    assert new_id != mixed.id and _article(db, "003") == mixed.id
    assert db.get(Product, new_id).name.endswith("Pack X3")
    assert {p.url for p in db.query(PriceHistory).filter_by(product_id=new_id)} == {_url("002")}
    assert db.query(PriceHistory).filter_by(product_id=new_id).count() == 3
    assert db.query(PriceHistory).filter_by(product_id=mixed.id).count() == 6

    [saved] = json.loads(next(tmp_path.iterdir()).read_text())
    assert saved["old_product_id"] == str(mixed.id) and len(saved["price_ids"]) == 3

    # El scraping del día siguiente lo reconoce y no los vuelve a unir.
    _save(db, "002", 12500)
    db.commit()
    assert _article(db, "002") == new_id and find_mixed_articles(db) == []


def test_article_that_coto_no_longer_returns_is_left_alone(db, mixed, tmp_path):
    scraper = FakeCoto()
    scraper.results = [_raw("001", 5416)]

    assert script.run(db, scraper, apply=True, backup_dir=str(tmp_path), out=lambda *_: None) == 0
    assert _article(db, "002") == mixed.id


def test_apply_requires_a_backup_folder():
    assert script.main(["--apply"]) == 1
