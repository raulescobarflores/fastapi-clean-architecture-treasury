# TreasurySync API

Hub de tesorería, conciliación e integraciones ERP multi-país (**Chile, Perú, Colombia y México**) diseñado para grupos empresariales con múltiples sociedades.

Construido con **Python 3.12**, **FastAPI**, **Pydantic v2**, **Clean Architecture estricta** y **PostgreSQL 16 con SQL escrito a mano (`psycopg` v3 async + `psycopg_pool`)**.

---

## Arquitectura

La regla de dependencias apunta estrictamente hacia adentro: `domain/` no tiene ninguna dependencia de FastAPI, Pydantic ni `psycopg`.

```mermaid
flowchart TD
    Client["Cliente / ERP / Webhook"] --> Presentation["Presentation Layer<br/>FastAPI Routers, Depends(), RBAC, Exception Handlers"]
    Presentation --> Application["Application Layer<br/>Use Cases, Pydantic v2 DTOs, Transacciones"]
    Application --> Domain["Domain Layer<br/>Entities, Value Objects, Exceptions, Ports (Protocol)"]
    Infrastructure["Infrastructure Layer<br/>PostgreSQL (psycopg v3 Raw SQL), ERP HTTP Client, AI Adapters, JWT/HMAC/PII"] -.->|Implements Ports| Domain
    Presentation -.->|Wires Dependencies| Infrastructure
```

### Estructura del Proyecto

```text
├── migrations/                  # Migraciones SQL puras reversibles (*.up.sql / *.down.sql)
├── src/treasury_sync/
│   ├── domain/                  # Entidades, Value Objects, Excepciones y Ports (Protocol)
│   ├── application/             # Casos de uso y DTOs Pydantic v2 (sin acoplamiento a infra)
│   ├── infrastructure/          # Repositorios psycopg v3, cliente ERP, adaptadores IA, JWT/HMAC/PII
│   ├── presentation/            # Routers FastAPI, Depends(), RBAC y exception handlers
│   ├── config.py                # Configuración tipada con pydantic-settings
│   └── main.py                  # Factory de la app y ciclo de vida (lifespan)
└── tests/
    ├── unit/                    # Tests de dominio, máquina de estados, PII masking y HMAC
    └── integration/             # Flujos HTTP completos (RBAC, aislamiento multi-tenant, webhooks, IA)
```

### Funcionalidades Principales
- **RBAC y Aislamiento Multi-País / Multi-Sociedad:** Roles `analyst`, `approver` y `regional_admin`. Todas las consultas SQL filtran obligatoriamente por `(country_code, company_id)` según el `TenantScope` inyectado vía `Depends()`.
- **Órdenes de Pago con Control de Concurrencia:** Máquina de estados (`DRAFT` → `PENDING_APPROVAL` → `APPROVED` / `REJECTED` → `SYNCED_ERP`). La aprobación bloquea la fila con `SELECT ... FOR UPDATE` en una transacción explícita para evitar aprobaciones duplicadas concurrentes.
- **Integración ERP Resiliente y Webhooks Idempotentes:** Sincronización asíncrona con `httpx.AsyncClient` (timeouts explícitos + backoff exponencial + modo sandbox). Endpoint `POST /api/v1/webhooks/erp` con verificación HMAC-SHA256 e idempotencia en PostgreSQL (`ON CONFLICT (external_event_id) DO NOTHING`).
- **Reportes de Tesorería en SQL Puro:** `GET /api/v1/reports/cashflow` consolidado con CTEs e índice compuesto `INCLUDE (amount)`.
- **IA Aplicada con Control de Costos y Human-in-the-Loop (HITL):** Detección de duplicados y montos atípicos validada con Pydantic v2, registro de tokens y costo estimado en USD, y confirmación humana obligatoria (`POST /api/v1/ai/proposals/{id}/confirm`) antes de mutar datos reales.
- **Auditoría Inmutable y Ley N° 21.719:** Tabla `audit_logs` con enmascaramiento automático de PII (RUT/DNI y cuentas bancarias) tanto en logs estructurados JSON como en base de datos.

---

## Por qué SQL puro sin ORM

En sistemas financieros y de tesorería, el acceso a datos es parte crítica de la lógica de negocio y la integridad transaccional:

1. **Control explícito de concurrencia:** `SELECT ... FOR UPDATE` y transacciones acotadas evitan condiciones de carrera en aprobaciones concurrentes sin depender de magia implícita de sesiones de ORM.
2. **Idempotencia nativa en PostgreSQL:** `INSERT ... ON CONFLICT (external_event_id) DO NOTHING RETURNING id` resuelve webhooks duplicados en un solo round-trip atómico.
3. **Consultas analíticas predecibles:** Los reportes de cashflow usan CTEs e índices `INCLUDE (amount)` diseñados a medida, evitando el problema N+1 y la sobrecarga de hidratación de objetos.
4. **Migraciones reversibles y auditables:** Archivos SQL puros (`*.up.sql` / `*.down.sql`) permiten revisar exactamente el DDL que se ejecutará en producción.

---

## Levantamiento Rápido con Docker

```bash
cp .env.example .env
docker compose up --build
```

La API quedará disponible en `http://localhost:8000` y la documentación interactiva OpenAPI en `http://localhost:8000/docs`.

### Ejecución Local (sin Docker)

Requiere Python 3.12+ y una instancia de PostgreSQL 16 corriendo según `DATABASE_URL` en `.env`:

```bash
python -m venv .venv
source .venv/bin/activate  # En Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m treasury_sync.infrastructure.db.migrator up
uvicorn treasury_sync.main:app --reload
```

### Migraciones Manuales (`UP` / `DOWN`)

```bash
python -m treasury_sync.infrastructure.db.migrator up
python -m treasury_sync.infrastructure.db.migrator down --steps 1
```

---

## Ejemplos de `curl`

### 1. Healthcheck
```bash
curl -s http://localhost:8000/health
```

### 2. Obtener JWT
> **Nota:** Las migraciones crean el esquema limpio sin usuarios hardcodeados. Para probar el flujo completo con `curl` en local, inserta primero una sociedad en `companies` y un usuario en `users` (generando su hash con `python -c "from treasury_sync.infrastructure.security.passwords import hash_password; print(hash_password('secret-password'))"`).

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/token \
  -H "Content-Type: application/json" \
  -d '{"email": "approver.cl@acme.com", "password": "secret-password"}' | jq -r .access_token)
```

### 3. Crear y Enviar Orden de Pago
```bash
curl -s -X POST http://localhost:8000/api/v1/payment-orders \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "beneficiary_name": "Proveedor Andino SpA",
    "beneficiary_tax_id": "76.123.456-7",
    "beneficiary_bank_account": "001234567890",
    "amount": "1500000.00",
    "currency": "CLP",
    "description": "Factura #4021",
    "submit_immediately": true
  }'
```

### 4. Aprobar Orden (dispara sincronización ERP asíncrona)
```bash
curl -s -X POST http://localhost:8000/api/v1/payment-orders/<ORDER_ID>/approve \
  -H "Authorization: Bearer $TOKEN"
```

### 5. Reporte de Cashflow Consolidado
```bash
curl -s "http://localhost:8000/api/v1/reports/cashflow?currency=CLP" \
  -H "Authorization: Bearer $TOKEN"
```

### 6. Análisis de Anomalías con IA + Confirmación Humana
```bash
curl -s -X POST http://localhost:8000/api/v1/ai/analyze-anomalies \
  -H "Authorization: Bearer $TOKEN"

curl -s -X POST http://localhost:8000/api/v1/ai/proposals/<PROPOSAL_ID>/confirm \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"confirm": true, "note": "Duplicado verificado con proveedor"}'
```

---

## Testing y Calidad de Código

```bash
pip install -e ".[dev]"
ruff check src tests
ruff format --check src tests
pytest -v
```

Los tests unitarios y de integración HTTP (`httpx.ASGITransport` con `InMemoryUnitOfWork`) se ejecutan sin requerir base de datos externa. En CI (`.github/workflows/ci.yml`) además se valida automáticamente el ciclo completo de migraciones `UP -> DOWN -> UP` contra PostgreSQL 16 real.
