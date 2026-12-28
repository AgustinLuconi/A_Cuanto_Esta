"""
Separa los artículos de Coto que quedaron unidos en un mismo producto teniendo precios distintos
(ver app/services/mixed_articles.py). Cada uno pasa a un producto propio, con su historial.

Uso:
    cd backend && source venv/bin/activate
    python scripts/split_mixed_articles.py                              # solo informa
    python scripts/split_mixed_articles.py --apply --backup-dir backups/

Consulta a Coto para obtener el nombre real de cada artículo; si no lo encuentra, no lo toca. Con
--apply guarda antes un JSON con cada fila que cambia, para poder deshacerlo.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config.database import SessionLocal  # noqa: E402
from app.scrapers.coto import CotoScraper  # noqa: E402
from app.services.mixed_articles import find_mixed_articles, split_article  # noqa: E402
from app.utils.time import utcnow_aware  # noqa: E402


def fetch_article(scraper, item) -> dict | None:
    """Busca el artículo en Coto por el nombre del producto con el que está mezclado."""
    response = (scraper.search(item.product.name) or {}).get("response", {})
    for raw in response.get("results") or []:
        data = scraper.parse_product(raw)
        if data and data["barcode"] == item.alias.alias_id:
            return data
    return None


def run(session, scraper, *, apply: bool, backup_dir: str | None, out=print) -> int:
    """Devuelve cuántos artículos se separaron (o se separarían)."""
    ready = []
    for item in find_mixed_articles(session):
        data = fetch_article(scraper, item)
        out(f"- {item.product.name}: ${item.main_price:,.2f}")
        out(f"    {item.alias.alias_id}: ${item.price:,.2f}, {len(item.price_ids)} precios → "
            + (f"producto nuevo \"{data['name']}\"" if data else "NO SE TOCA: Coto no lo devuelve"))
        if data:
            ready.append((item, data))

    if not apply or not ready:
        return len(ready)

    backup = [{
        "article": item.alias.alias_id,
        "alias_pk": str(item.alias.id),
        "alias_confidence": item.alias.confidence,
        "old_product_id": str(item.product.id),
        "price_ids": [str(i) for i in item.price_ids],
    } for item, _ in ready]
    path = Path(backup_dir) / f"mixed_articles_{utcnow_aware():%Y%m%d_%H%M%S}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(backup, indent=2))
    out(f"Respaldo: {path}")

    try:  # todo o nada
        for item, data in ready:
            split_article(session, item, data)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return len(ready)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Separar artículos de Coto mezclados")
    parser.add_argument("--apply", action="store_true", help="aplicar los cambios (por defecto, solo informa)")
    parser.add_argument("--backup-dir", help="carpeta del respaldo (obligatorio con --apply)")
    args = parser.parse_args(argv)
    if args.apply and not args.backup_dir:
        print("ERROR: --apply requiere --backup-dir: no se cambia nada sin respaldo")
        return 1

    session = SessionLocal()
    try:
        total = run(session, CotoScraper(), apply=args.apply, backup_dir=args.backup_dir)
    finally:
        session.close()
    print(f"{'Separados' if args.apply else 'A separar (no se cambió nada)'}: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
