"""
Inflación personal: cuánto cambió el costo de un changuito concreto frente al dato del INDEC.

Canasta fija: mismos productos y cantidades al principio y al final. Cada producto se valúa en su
supermercado más barato de cada momento, pero SOLO entre los supermercados que tienen precio en
los dos: si uno aparece o desaparece en el medio, la diferencia entre negocios se confundiría con
una suba o una baja. Los productos sin ningún supermercado comparable quedan afuera y se informan.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.indec_observation import IndecObservation
from app.models.price_history import PriceHistory
from app.utils.time import utcnow_aware

# Margen alrededor del día inicial, por si ese día falló el scraping o no había stock.
START_TOLERANCE_DAYS = 3


@dataclass(frozen=True)
class ProductChange:
    product_id: UUID
    qty: int
    start_price: float
    end_price: float


def compare_product(
    product_id: UUID, qty: int, start: dict[str, float], end: dict[str, float]
) -> ProductChange | None:
    """Precio más barato al inicio y al final entre los supermercados presentes en ambos."""
    common = [sm for sm in start.keys() & end.keys() if start[sm] > 0]
    if not common:
        return None
    return ProductChange(
        product_id, qty, min(start[sm] for sm in common), min(end[sm] for sm in common)
    )


def get_start_prices(db: Session, product_ids: list[UUID], days: int) -> dict[UUID, dict[str, float]]:
    """Por producto y supermercado, el precio con stock más cercano a hace `days` días."""
    target = utcnow_aware() - timedelta(days=days)
    margin = timedelta(days=START_TOLERANCE_DAYS)
    rows = (
        db.query(
            PriceHistory.product_id, PriceHistory.supermarket, PriceHistory.price, PriceHistory.scraped_at
        )
        .filter(
            PriceHistory.product_id.in_(product_ids),
            PriceHistory.scraped_at.between(target - margin, target + margin),
            PriceHistory.in_stock.isnot(False),
            PriceHistory.price > 0,
        )
        .all()
    )

    def distance(ts: datetime) -> timedelta:
        if ts.tzinfo is None:  # SQLite (tests) devuelve naive
            ts = ts.replace(tzinfo=timezone.utc)
        return abs(ts - target)

    prices: dict[UUID, dict[str, float]] = {}
    # Del más lejano al más cercano: el último que se escribe es el más cercano.
    for product_id, supermarket, price, _ in sorted(rows, key=lambda r: distance(r[3]), reverse=True):
        prices.setdefault(product_id, {})[supermarket.value] = float(price)
    return prices


def _monthly_rates(db: Session, classifier: str, code: str) -> dict[date, float]:
    rows = (
        db.query(IndecObservation.period, IndecObservation.value)
        .filter(
            IndecObservation.dataset == "ipc_nacional",
            IndecObservation.classifier == classifier,
            IndecObservation.series_code == code,
            IndecObservation.region == "Nacional",
            IndecObservation.indicator_type == "v_m",
        )
        .order_by(IndecObservation.period.desc())
        .limit(6)
        .all()
    )
    return {period: float(value) for period, value in rows}


def compound(rates: dict[date, float], months: list[date]) -> float | None:
    """Inflación acumulada (fracción) en esos meses; None si falta alguno."""
    total = 1.0
    for month in months:
        if month not in rates:
            return None
        total *= 1 + rates[month] / 100
    return total - 1


def get_official_inflation(db: Session, days: int) -> tuple[list[date], float, float | None] | None:
    """
    (meses, general, alimentos) con los últimos `days / 30` meses publicados por el INDEC.
    El mes en curso todavía no existe, así que la ventana no coincide día a día con la del
    changuito: por eso se devuelven los meses, para mostrarlos. None si faltan datos.
    """
    general = _monthly_rates(db, "IPC", "0")
    months = sorted(general)[-(days // 30):]
    if len(months) < days // 30:
        return None
    general_pct = compound(general, months)
    if general_pct is None:
        return None
    return months, general_pct, compound(_monthly_rates(db, "COICOP Argentina 2019", "01"), months)
