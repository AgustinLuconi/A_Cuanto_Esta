"""
Artículos mezclados: dos publicaciones distintas del MISMO supermercado unidas en un producto.

Los supermercados sin código de barras real (Coto) se unen por parecido de nombre, y a veces ese
parecido junta dos artículos distintos ("Toallas húmedas X48" de $5.416 y de $12.020). El precio
del producto pasa a saltar entre los dos según cuál se leyó último.

Que un supermercado publique el "mismo" producto a dos precios a la vez es la señal de que no es el
mismo. Las variantes al mismo precio (aromas, colores) se siguen agrupando: no engañan a nadie.
"""
import re
from dataclasses import dataclass, field
from datetime import timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.price_history import STALE_THRESHOLD_HOURS, PriceHistory, Supermarket
from app.models.product import Product
from app.models.product_alias import ProductAlias
from app.utils.time import utcnow_aware

PRICE_TOLERANCE = 0.05
LOOKBACK_DAYS = 30

_COTO_ARTICLE_RE = re.compile(r"/R-(\d+)-")


def prices_conflict(a: float, b: float) -> bool:
    """True si dos precios simultáneos difieren más que la tolerancia. $0 = agotado, no compara."""
    low, high = sorted((float(a), float(b)))
    return low > 0 and high / low > 1 + PRICE_TOLERANCE


def has_conflicting_listing(
    db: Session, product_id: UUID, store_name: str, url: str | None, price: float | None
) -> bool:
    """¿El producto ya tiene, en este supermercado, OTRA publicación vigente a otro precio?"""
    if not url or not price:
        return False
    db.flush()  # la sesión no hace autoflush: sin esto no se ven las filas de esta misma corrida
    rows = (
        db.query(PriceHistory.url, PriceHistory.price)
        .filter(
            PriceHistory.product_id == product_id,
            PriceHistory.supermarket == Supermarket(store_name),
            PriceHistory.scraped_at >= utcnow_aware() - timedelta(hours=STALE_THRESHOLD_HOURS),
            PriceHistory.url.isnot(None),
            PriceHistory.url != url,
        )
        .order_by(PriceHistory.scraped_at.asc())
        .all()
    )
    latest = {other_url: other_price for other_url, other_price in rows}
    return any(prices_conflict(price, other) for other in latest.values())


@dataclass
class MixedArticle:
    """Un artículo de Coto que comparte producto con otro de distinto precio."""

    product: Product
    alias: ProductAlias
    price: float  # último día en que se vieron los dos
    main_price: float
    price_ids: list[UUID] = field(default_factory=list)  # todo su historial, a mudar


def coto_article(url: str | None) -> str | None:
    match = _COTO_ARTICLE_RE.search(url or "")
    return f"coto_{match.group(1)}" if match else None


def find_mixed_articles(db: Session) -> list[MixedArticle]:
    """
    Artículos de Coto a separar. El principal de cada producto es el que le dio origen (su código
    está en `products.barcode`); los demás se comparan con él en el último día que se vieron ambos.
    Solo lee.
    """
    since = utcnow_aware() - timedelta(days=LOOKBACK_DAYS)
    recent = (
        db.query(PriceHistory.product_id, PriceHistory.url, PriceHistory.price, PriceHistory.scraped_at)
        .filter(PriceHistory.supermarket == Supermarket.COTO, PriceHistory.scraped_at >= since,
                PriceHistory.price > 0)
        .order_by(PriceHistory.scraped_at.asc())
        .all()
    )
    by_product: dict[UUID, dict[str, dict]] = {}
    for product_id, url, price, scraped_at in recent:
        article = coto_article(url)
        if article:
            by_product.setdefault(product_id, {}).setdefault(article, {})[scraped_at.date()] = float(price)

    mixed: list[MixedArticle] = []
    for product_id, articles in by_product.items():
        if len(articles) < 2:
            continue
        product = db.get(Product, product_id)
        main = articles.get(product.barcode or "")
        if main is None:
            continue
        for article, prices in articles.items():
            shared = prices.keys() & main.keys()
            if article == product.barcode or not shared:
                continue
            day = max(shared)
            if not prices_conflict(prices[day], main[day]):
                continue
            alias = db.query(ProductAlias).filter_by(
                alias_source="coto", alias_id=article, canonical_product_id=product_id).first()
            if alias is None:
                continue
            history = db.query(PriceHistory.id, PriceHistory.url).filter(
                PriceHistory.product_id == product_id, PriceHistory.supermarket == Supermarket.COTO).all()
            mixed.append(MixedArticle(
                product, alias, prices[day], main[day],
                [row_id for row_id, url in history if coto_article(url) == article],
            ))
    return sorted(mixed, key=lambda m: (m.product.name, m.alias.alias_id))


def split_article(db: Session, item: MixedArticle, data: dict) -> Product:
    """
    Muda un artículo y su historial a un producto propio, con los datos que publica Coto (`data`,
    de CotoScraper.parse_product). No hace commit. El alias queda apuntando al producto nuevo, así
    el scraping diario no los vuelve a unir.
    """
    article = item.alias.alias_id
    if data["barcode"] != article:
        raise ValueError(f"Los datos son de {data['barcode']}, no de {article}")
    target = db.query(Product).filter_by(barcode=article).first()
    if target is None:
        target = Product(**{k: data.get(k) for k in (
            "name", "normalized_name", "brand", "category", "unit", "quantity", "image_url", "barcode")})
        db.add(target)
        db.flush()
    item.alias.canonical_product_id = target.id
    item.alias.confidence = 1.0
    db.query(PriceHistory).filter(PriceHistory.id.in_(item.price_ids)).update(
        {PriceHistory.product_id: target.id}, synchronize_session=False)
    db.flush()
    return target
