# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Proyecto

**A Cuanto Está?** — Plataforma de comparación de precios en supermercados argentinos con contexto económico en tiempo real (inflación, dólar, UVA). Proyecto de aprendizaje orientado a web scraping, APIs y full-stack.

## Comandos de desarrollo

### Backend (FastAPI)
```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# Migraciones
alembic upgrade head           # Aplicar todas las migraciones
alembic revision --autogenerate -m "descripción"  # Nueva migración

# Servidor de desarrollo
uvicorn app.main:app --reload

# Tests
pytest                         # Todos los tests
pytest tests/test_foo.py       # Un solo archivo
pytest -k "test_nombre"        # Un solo test por nombre
```

### Frontend (React)
```bash
cd frontend
# Gestor de paquetes: pnpm (versión fijada en package.json → "packageManager"; con Corepack: corepack enable)
pnpm install
pnpm dev         # Servidor desarrollo
pnpm build       # Build producción
pnpm lint        # Lint
pnpm typecheck   # tsc --noEmit
```

## Arquitectura

### Flujo de datos
```
Supermercados (Carrefour, Coto, Disco)
    └── Scrapers (BeautifulSoup4 + Selenium)
            └── Normalización de datos
                    └── PostgreSQL (price_history, products)
                            └── FastAPI REST API
                                    └── React Frontend

APIs externas (ArgentinaDatos, Datos.gob.ar)
    └── services/economic_indicators.py
            └── economic_indicators table → API → Frontend
```

### Backend (`backend/app/`)
- **`api/`** — Routers FastAPI. Cada recurso tiene su propio router.
- **`models/`** — Modelos SQLAlchemy (ORM). Tablas: `products`, `price_history`, `economic_indicators`.
- **`schemas/`** — Schemas Pydantic para validación de request/response.
- **`scrapers/`** — Un scraper por supermercado. Producen datos normalizados con la misma estructura.
  - Qué productos trae cada supermercado lo define su lista de términos de búsqueda en `scripts/populate_<super>_products.py` (máx. 25 productos por término): **ahí se agregan categorías nuevas**. Seis supermercados comparten `COMMON_CATEGORIES` de `scripts/populate_common.py` (Carrefour y Coto suman `FRESH_AND_STAPLES`: los términos de frutas, verduras, huevos, yerba y pan que alimentan el cruce INDEC; un test fija que no se pierdan), y ese módulo también hace fallar el script si no se guarda ningún precio. La Anónima está fuera del workflow diario porque su API devuelve 403 desde GitHub Actions.
- **`services/`** — Lógica de negocio: comparación de precios, integración con APIs económicas, lógica de análisis.
  - `services/indec/` — Ingesta de datos oficiales del INDEC: `client.py` (API paginada con token Bearer `INDEC_API_TOKEN`), `registry.py` (qué datasets y cortes se guardan: **acá se suma un dataset nuevo**), `loader.py` (upsert), `sync.py` (orquestador, usado por `scripts/fetch_indec_data.py` y el workflow `indec-sync`), `queries.py` (lectura para `/api/v1/indec`). Cruce de precios INDEC vs. supermercados: `units.py` (convierte "Valor por 390 g" y tamaños en nombres a kg/litro/unidad), `reference_rules.py` (**acá se suma un artículo al cruce**), `price_reference.py` (lógica pura) y `price_reference_queries.py` (acceso a datos + caché). El token vence el 2027-05-13. Si se agrega un corte nuevo a un dataset que ya tiene datos, correr una vez `fetch_indec_data.py --dataset <slug> --full` (el modo incremental solo mira los últimos 3 meses).
- **`config/`** — Settings via Pydantic BaseSettings leyendo desde `.env`.
- **`utils/`** — Helpers reutilizables (normalización de nombres de productos, etc).

### Base de datos
Ver `docs/DATABASE.md` cuando exista. Las tablas principales son:
- `products` — Catálogo normalizado (un producto puede tener entradas en varios supermercados)
- `price_history` — Historial de precios con timestamp, supermercado y producto. Retención: diario 100 días, semanal hasta 1 año, mensual después (`services/price_history_retention.py`; si se cambia `DAILY_RETENTION_DAYS` cambia el máximo de `days` de `/analysis`)
- `economic_indicators` — Snapshot de indicadores macroeconómicos (inflación, tipos de cambio)

### Automatización (Fase 5)
Celery + Redis para scraping programado. Los workers de Celery ejecutan scrapers periódicamente y guardan en PostgreSQL.

## Variables de entorno

Copiar `backend/.env.example` → `backend/.env`. Incluirá al menos:
- `DATABASE_URL` — conexión PostgreSQL
- `REDIS_URL` — para Celery (cuando se implemente)
- Credenciales de APIs externas si requieren auth

## Notas del entorno

- `firebase-debug.log` en la raíz es generado por el Firebase MCP Server de Antigravity (IDE). No pertenece al proyecto — debe estar en `.gitignore`.

## Estado actual

🚧 Proyecto en scaffolding inicial. Solo existe estructura de directorios. No hay código implementado aún.

**Roadmap activo:**
1. Fase 1 (en progreso): Cliente ArgentinaDatos API + primer scraper funcional
2. Fase 2: Scrapers de los 3 supermercados + normalización
3. Fase 3: API REST completa con endpoints de búsqueda y comparación
4. Fase 4: Frontend React
5. Fase 5: Automatización con Celery
6. Fase 6: Docker + Deploy
