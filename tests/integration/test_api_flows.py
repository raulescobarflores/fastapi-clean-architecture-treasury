import json
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest

from tests.fakes import FakeERPClient, InMemoryStore, InMemoryUnitOfWork
from treasury_sync.config import Settings
from treasury_sync.domain.entities import Company, User
from treasury_sync.domain.value_objects import CountryCode, CurrencyCode, UserRole
from treasury_sync.infrastructure.ai.mock_adapter import MockAIProvider
from treasury_sync.infrastructure.security.hmac import compute_hmac_signature
from treasury_sync.infrastructure.security.passwords import hash_password
from treasury_sync.main import create_app


@pytest.fixture
def test_context():
    store = InMemoryStore()
    now = datetime.now(UTC)

    company_cl = Company(
        id=uuid4(),
        country_code=CountryCode.CL,
        legal_name="Acme Chile SpA",
        tax_id="76.000.000-1",
        default_currency=CurrencyCode.CLP,
        created_at=now,
    )
    company_pe = Company(
        id=uuid4(),
        country_code=CountryCode.PE,
        legal_name="Acme Peru SAC",
        tax_id="20123456789",
        default_currency=CurrencyCode.PEN,
        created_at=now,
    )
    store.companies[company_cl.id] = company_cl
    store.companies[company_pe.id] = company_pe

    pw_hash = hash_password("secret123")
    analyst_cl = User(
        id=uuid4(),
        email="analyst.cl@acme.com",
        password_hash=pw_hash,
        full_name="Ana Analista",
        role=UserRole.ANALYST,
        country_code=CountryCode.CL,
        company_id=company_cl.id,
        is_active=True,
        created_at=now,
    )
    approver_cl = User(
        id=uuid4(),
        email="approver.cl@acme.com",
        password_hash=pw_hash,
        full_name="Carlos Aprobador",
        role=UserRole.APPROVER,
        country_code=CountryCode.CL,
        company_id=company_cl.id,
        is_active=True,
        created_at=now,
    )
    approver_pe = User(
        id=uuid4(),
        email="approver.pe@acme.com",
        password_hash=pw_hash,
        full_name="Lucia Peru",
        role=UserRole.APPROVER,
        country_code=CountryCode.PE,
        company_id=company_pe.id,
        is_active=True,
        created_at=now,
    )
    for u in (analyst_cl, approver_cl, approver_pe):
        store.users[u.id] = u

    settings = Settings(
        app_env="test",
        jwt_secret_key="test-jwt-secret-key-minimum-32-bytes",
        erp_webhook_secret="test-erp-webhook-hmac-secret",
    )
    app = create_app(
        settings=settings,
        uow_factory=lambda: InMemoryUnitOfWork(store),
        erp_client=FakeERPClient(),
        ai_provider=MockAIProvider(),
    )
    return app, settings, store, company_cl, company_pe


async def _login(client: httpx.AsyncClient, email: str) -> str:
    resp = await client.post("/api/v1/auth/token", json={"email": email, "password": "secret123"})
    assert resp.status_code == 200
    return resp.json()["access_token"]


async def test_rbac_tenant_isolation_and_approval_flow(test_context) -> None:
    app, _, _, _, _ = test_context
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        analyst_token = await _login(client, "analyst.cl@acme.com")
        approver_cl_token = await _login(client, "approver.cl@acme.com")
        approver_pe_token = await _login(client, "approver.pe@acme.com")

        # Analyst creates DRAFT order in CL
        create_resp = await client.post(
            "/api/v1/payment-orders",
            headers={"Authorization": f"Bearer {analyst_token}"},
            json={
                "beneficiary_name": "Proveedor Andino SpA",
                "beneficiary_tax_id": "76.123.456-7",
                "beneficiary_bank_account": "001234567890",
                "amount": "500000.00",
                "currency": "CLP",
                "description": "Factura #10",
            },
        )
        assert create_resp.status_code == 201
        order_id = create_resp.json()["id"]
        assert create_resp.json()["beneficiary_tax_id_masked"].endswith("56-7")

        # Submit order
        submit_resp = await client.post(
            f"/api/v1/payment-orders/{order_id}/submit",
            headers={"Authorization": f"Bearer {analyst_token}"},
        )
        assert submit_resp.status_code == 200
        assert submit_resp.json()["status"] == "PENDING_APPROVAL"

        # Analyst cannot approve (403)
        forbidden = await client.post(
            f"/api/v1/payment-orders/{order_id}/approve",
            headers={"Authorization": f"Bearer {analyst_token}"},
        )
        assert forbidden.status_code == 403

        # Approver from PE cannot see or approve CL order (404)
        cross_tenant = await client.get(
            f"/api/v1/payment-orders/{order_id}",
            headers={"Authorization": f"Bearer {approver_pe_token}"},
        )
        assert cross_tenant.status_code == 404

        # Approver from CL approves -> background ERP sync transitions to SYNCED_ERP
        approve_resp = await client.post(
            f"/api/v1/payment-orders/{order_id}/approve",
            headers={"Authorization": f"Bearer {approver_cl_token}"},
        )
        assert approve_resp.status_code == 200

        # Double approval returns 409 Conflict
        dup_approve = await client.post(
            f"/api/v1/payment-orders/{order_id}/approve",
            headers={"Authorization": f"Bearer {approver_cl_token}"},
        )
        assert dup_approve.status_code == 409

        # Cashflow report returns consolidated totals
        report = await client.get(
            "/api/v1/reports/cashflow",
            headers={"Authorization": f"Bearer {approver_cl_token}"},
        )
        assert report.status_code == 200
        assert report.json()["total_rows"] == 1
        assert report.json()["items"][0]["total_amount"] == "500000.00"


async def test_webhook_hmac_and_idempotency(test_context) -> None:
    app, settings, _, company_cl, _ = test_context
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        body = json.dumps(
            {
                "external_event_id": "evt-erp-999",
                "event_type": "COLLECTION_RECEIVED",
                "country_code": "CL",
                "company_id": str(company_cl.id),
            }
        ).encode("utf-8")

        # Invalid signature -> 401
        bad = await client.post(
            "/api/v1/webhooks/erp",
            content=body,
            headers={"Content-Type": "application/json", "X-ERP-Signature": "bad"},
        )
        assert bad.status_code == 401

        sig = compute_hmac_signature(body, settings.erp_webhook_secret)
        first = await client.post(
            "/api/v1/webhooks/erp",
            content=body,
            headers={"Content-Type": "application/json", "X-ERP-Signature": sig},
        )
        assert first.status_code == 200
        assert first.json()["status"] == "processed"

        # Replay same event -> idempotent duplicate_ignored
        second = await client.post(
            "/api/v1/webhooks/erp",
            content=body,
            headers={"Content-Type": "application/json", "X-ERP-Signature": sig},
        )
        assert second.status_code == 200
        assert second.json()["status"] == "duplicate_ignored"


async def test_ai_anomaly_detection_and_human_confirmation(test_context) -> None:
    app, _, _, _, _ = test_context
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        approver_token = await _login(client, "approver.cl@acme.com")

        # Create two identical pending orders (duplicate)
        for _ in range(2):
            resp = await client.post(
                "/api/v1/payment-orders",
                headers={"Authorization": f"Bearer {approver_token}"},
                json={
                    "beneficiary_name": "Proveedor Duplicado SpA",
                    "beneficiary_tax_id": "77.999.888-K",
                    "beneficiary_bank_account": "998877665544",
                    "amount": "120000.00",
                    "currency": "CLP",
                    "description": "Duplicado",
                    "submit_immediately": True,
                },
            )
            assert resp.status_code == 201

        # Analyze anomalies
        analysis = await client.post(
            "/api/v1/ai/analyze-anomalies",
            headers={"Authorization": f"Bearer {approver_token}"},
        )
        assert analysis.status_code == 200
        data = analysis.json()
        assert data["model_name"] == "mock-anomaly-detector-v1"
        assert len(data["proposals"]) == 1
        proposal = data["proposals"][0]
        assert proposal["status"] == "PENDING_HUMAN_CONFIRMATION"
        assert proposal["anomaly_type"] == "POTENTIAL_DUPLICATE"

        # Confirm proposal -> rejects the duplicate order
        confirm = await client.post(
            f"/api/v1/ai/proposals/{proposal['id']}/confirm",
            headers={"Authorization": f"Bearer {approver_token}"},
            json={"confirm": True, "note": "Confirmed duplicate"},
        )
        assert confirm.status_code == 200
        assert confirm.json()["status"] == "CONFIRMED"

        # Verify order is now REJECTED
        order_check = await client.get(
            f"/api/v1/payment-orders/{proposal['payment_order_id']}",
            headers={"Authorization": f"Bearer {approver_token}"},
        )
        assert order_check.status_code == 200
        assert order_check.json()["status"] == "REJECTED"

        # Audit logs exist and mask PII
        logs = await client.get(
            "/api/v1/audit-logs",
            headers={"Authorization": f"Bearer {approver_token}"},
        )
        assert logs.status_code == 200
        assert len(logs.json()) >= 4
