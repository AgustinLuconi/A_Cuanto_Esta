"""
Ofertas dudosas: descuentos cuyo precio "antes" supera todo lo que el producto costó de verdad en
ese supermercado en las últimas semanas.

Usa el mismo criterio que `/analysis/discount-check`, pero como la lista es pública y nombra
supermercados, exige más evidencia: varios días de historial repartidos en varias semanas, y
descarta las diferencias tan grandes que apuntan a un error de datos (otro tamaño, un pack).
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from app.models.price_history import STALE_THRESHOLD_HOURS, PriceHistory, available_price_filter
from app.utils.time import utcnow_aware

LOOKBACK_DAYS = 45
TOLERANCE_PCT = 5.0
MIN_HISTORY_DAYS = 10  # días distintos con precio, sin contar el actual
MIN_HISTORY_SPAN_DAYS = 21  # entre el primero de esos días y hoy
MAX_PLAUSIBLE_RATIO = 3.0  # un precio "antes" (o actual) mayor a 3 veces lo real es un error de datos

CACHE_TTL = timedelta(hours=1)  # los precios cambian una vez por día
EMPTY_CACHE_TTL = timedelta(minutes=5)
_cache: dict = {}


@dataclass(frozen=True)
class CheckedOffer:
    product_id: UUID
    supermarket: str
    price: float
    claimed_original: float  # el precio "antes" que publica el supermercado
    real_max: float  # lo más caro que se registró en LOOKBACK_DAYS

    @property
    def claimed_discount(self) -> float:
        return 1 - self.price / self.claimed_original

    @property
    def real_discount(self) -> float:
        """Contra el precio real más alto. Cero o negativo: hoy no está más barato que antes."""
        return 1 - self.price / self.real_max

    @property
    def is_suspicious(self) -> bool:
        return self.claimed_original > self.real_max * (1 + TOLERANCE_PCT / 100)

    @property
    def gap(self) -> float:
        return self.claimed_discount - self.real_discount


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)  # SQLite (tests)


def fetch_checked_offers(db: Session, now: datetime | None = None) -> list[CheckedOffer]:
    """Ofertas vigentes con historial suficiente para juzgarlas, dudosas o no."""
    now = now or utcnow_aware()
    latest = (
        db.query(
            PriceHistory.product_id,
            PriceHistory.supermarket,
            func.max(PriceHistory.scraped_at).label("at"),
        )
        .filter(PriceHistory.scraped_at >= now - timedelta(hours=STALE_THRESHOLD_HOURS))
        .group_by(PriceHistory.product_id, PriceHistory.supermarket)
        .subquery()
    )
    on_sale = (
        db.query(
            PriceHistory.product_id, PriceHistory.supermarket, PriceHistory.price,
            PriceHistory.original_price, latest.c.at,
        )
        .join(latest, and_(
            PriceHistory.product_id == latest.c.product_id,
            PriceHistory.supermarket == latest.c.supermarket,
            PriceHistory.scraped_at == latest.c.at,
        ))
        .filter(
            available_price_filter(),
            PriceHistory.was_on_sale.is_(True),
            PriceHistory.price > 0,
            PriceHistory.original_price > PriceHistory.price,
        )
        .subquery()
    )
    rows = (
        db.query(
            on_sale.c.product_id, on_sale.c.supermarket, on_sale.c.price, on_sale.c.original_price,
            func.max(PriceHistory.price), func.min(PriceHistory.scraped_at),
            func.count(func.distinct(func.date(PriceHistory.scraped_at))),
        )
        .join(PriceHistory, and_(
            PriceHistory.product_id == on_sale.c.product_id,
            PriceHistory.supermarket == on_sale.c.supermarket,
            PriceHistory.scraped_at >= now - timedelta(days=LOOKBACK_DAYS),
            PriceHistory.scraped_at < on_sale.c.at,
            PriceHistory.price > 0,
        ))
        .group_by(on_sale.c.product_id, on_sale.c.supermarket, on_sale.c.price, on_sale.c.original_price)
        .all()
    )

    offers: dict[tuple[UUID, str], CheckedOffer] = {}
    for product_id, supermarket, price, original, real_max, first_seen, days in rows:
        if days < MIN_HISTORY_DAYS or now - _aware(first_seen) < timedelta(days=MIN_HISTORY_SPAN_DAYS):
            continue
        offer = CheckedOffer(product_id, supermarket.value, float(price), float(original), float(real_max))
        if offer.real_max <= 0 or offer.claimed_original > offer.real_max * MAX_PLAUSIBLE_RATIO:
            continue
        offers[(product_id, supermarket.value)] = offer
    return list(offers.values())


def get_checked_offers(db: Session) -> list[CheckedOffer]:
    """`fetch_checked_offers` cacheado: recorre semanas de historial y los precios son diarios."""
    now = utcnow_aware()
    cached = _cache.get("value")
    if cached is not None and now - _cache["at"] < (CACHE_TTL if cached else EMPTY_CACHE_TTL):
        return cached
    offers = fetch_checked_offers(db, now)
    _cache.update(at=now, value=offers)
    return offers
