from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.models.inventory import Product, Role, StockBalance, StockBatch, StockTransaction, User


@pytest.fixture
def api():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db():
        db = test_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with test_session() as db:
        admin_role = Role(role_code="admin", role_name="管理员", permissions='["*"]')
        db.add(admin_role)
        db.flush()
        db.add(User(
            username="admin",
            password_hash=hash_password("admin-pass-123"),
            display_name="管理员",
            role_id=admin_role.id,
        ))
        db.commit()

    client = TestClient(app)
    client.app.state.test_session = test_session
    yield client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def login(client: TestClient, username: str, password: str) -> str:
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def create_product(client: TestClient, headers: dict, code: str = "P001", brand: str = "测试品牌") -> dict:
    response = client.post(
        "/api/products",
        headers=headers,
        json={
            "product_code": code,
            "name": "测试商品",
            "brand": brand,
            "specification": "1L/瓶",
            "base_unit": "瓶",
            "purchase_unit": "箱",
            "conversion_rate": 6,
            "min_stock": 5,
        },
    )
    assert response.status_code == 200
    return response.json()


def create_inbound(client: TestClient, headers: dict, product_id: int, batch_no: str = "BATCH001") -> dict:
    response = client.post(
        "/api/inbound",
        headers=headers,
        json={
            "order_date": date.today().isoformat(),
            "items": [{
                "product_id": product_id,
                "purchase_qty": 2,
                "batch_no": batch_no,
                "production_date": (date.today() - timedelta(days=5)).isoformat(),
                "expiry_date": (date.today() + timedelta(days=30)).isoformat(),
            }],
        },
    )
    assert response.status_code == 200
    return response.json()


def test_admin_can_create_staff_but_staff_cannot_manage_accounts(api: TestClient):
    admin_headers = auth(login(api, "admin", "admin-pass-123"))
    response = api.post(
        "/api/users",
        headers=admin_headers,
        json={"username": "kitchen1", "display_name": "厨房员工", "password": "staff-pass-123"},
    )
    assert response.status_code == 201
    assert response.json()["role_code"] == "staff"

    staff_headers = auth(login(api, "kitchen1", "staff-pass-123"))
    assert api.get("/api/auth/me", headers=staff_headers).json()["is_admin"] is False
    denied = api.post(
        "/api/users",
        headers=staff_headers,
        json={"username": "another", "display_name": "其他员工", "password": "other-pass-123"},
    )
    assert denied.status_code == 403


def test_staff_inbound_without_price_or_supplier_and_inventory_has_no_cost(api: TestClient):
    admin_headers = auth(login(api, "admin", "admin-pass-123"))
    api.post(
        "/api/users",
        headers=admin_headers,
        json={"username": "kitchen1", "display_name": "厨房员工", "password": "staff-pass-123"},
    )
    staff_headers = auth(login(api, "kitchen1", "staff-pass-123"))
    product = create_product(api, admin_headers)

    denied_custom = api.post(
        "/api/inbound",
        headers=staff_headers,
        json={
            "order_date": date.today().isoformat(),
            "items": [{
                "custom_product": {
                    "product_code": "CUSTOM001", "name": "自定义商品",
                    "base_unit": "个", "purchase_unit": "箱", "conversion_rate": 6,
                },
                "purchase_qty": 2,
            }],
        },
    )
    assert denied_custom.status_code == 403

    created = create_inbound(api, staff_headers, product["id"])
    assert api.post(f"/api/inbound/{created['id']}/approve", headers=staff_headers).status_code == 403
    assert api.post(f"/api/inbound/{created['id']}/approve", headers=admin_headers).status_code == 200

    for headers in (staff_headers, admin_headers):
        row = next(row for row in api.get("/api/inventory", headers=headers).json() if row["product_code"] == "P001")
        assert float(row["quantity"]) == 12
        assert row["brand"] == "测试品牌"
        for field in ("average_cost", "stock_value", "unit_price", "price", "amount"):
            assert field not in row


def test_product_brand_can_be_updated_and_disabled(api: TestClient):
    headers = auth(login(api, "admin", "admin-pass-123"))
    product = create_product(api, headers)
    assert product["brand"] == "测试品牌"

    updated = api.put(
        f"/api/products/{product['id']}",
        headers=headers,
        json={
            "product_code": "P001", "name": "生抽", "brand": "新品牌", "base_unit": "瓶",
            "purchase_unit": "箱", "conversion_rate": 6,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["brand"] == "新品牌"
    assert api.get("/api/products", params={"keyword": "新品牌"}, headers=headers).json()[0]["id"] == product["id"]

    disabled = api.post(f"/api/products/{product['id']}/set-active", params={"is_active": False}, headers=headers)
    assert disabled.status_code == 200
    assert all(row["id"] != product["id"] for row in api.get("/api/products", headers=headers).json())
    assert api.get("/api/products", params={"include_inactive": True}, headers=headers).json()


def test_dashboard_fefo_and_no_expired_outbound(api: TestClient):
    headers = auth(login(api, "admin", "admin-pass-123"))
    product = create_product(api, headers, code="FEFO001")
    today = date.today()
    with api.app.state.test_session() as db:
        db.add(StockBalance(product_id=product["id"], quantity=12))
        db.add_all([
            StockBatch(product_id=product["id"], batch_no="EXPIRED", expiry_date=today - timedelta(days=1),
                       received_date=datetime.utcnow() - timedelta(days=20), remaining_qty=4),
            StockBatch(product_id=product["id"], batch_no="NEAR", expiry_date=today + timedelta(days=3),
                       received_date=datetime.utcnow() - timedelta(days=10), remaining_qty=4),
            StockBatch(product_id=product["id"], batch_no="LATER", expiry_date=today + timedelta(days=20),
                       received_date=datetime.utcnow(), remaining_qty=4),
        ])
        db.commit()

    create_product(api, headers, code="LOW001")
    dashboard = api.get("/api/dashboard", headers=headers).json()
    assert {row["batch_no"] for row in dashboard["expiring_batches"]} == {"NEAR", "LATER"}
    assert any(row["batch_no"] == "EXPIRED" for row in dashboard["expired_batches"])
    assert any(row["product_code"] == "LOW001" for row in dashboard["low_stock_products"])

    batches = api.get("/api/batches", headers=headers).json()
    assert len(batches) == 3
    assert batches[0]["brand"] == "测试品牌"

    outbound = api.post(
        "/api/outbound", headers=headers,
        json={"department": "厨房", "outbound_date": today.isoformat(),
              "items": [{"product_id": product["id"], "qty": 5}]},
    ).json()
    assert api.post(f"/api/outbound/{outbound['id']}/approve", headers=headers).status_code == 200
    with api.app.state.test_session() as db:
        remaining = {b.batch_no: b.remaining_qty for b in db.query(StockBatch).filter_by(product_id=product["id"])}
        assert float(remaining["EXPIRED"]) == 4
        assert float(remaining["NEAR"]) == 0
        assert float(remaining["LATER"]) == 3

    expired_only = create_product(api, headers, code="ONLYEXP")
    with api.app.state.test_session() as db:
        db.add(StockBalance(product_id=expired_only["id"], quantity=2))
        db.add(StockBatch(product_id=expired_only["id"], batch_no="ONLY-EXPIRED",
                          expiry_date=today - timedelta(days=1), received_date=datetime.utcnow(),
                          remaining_qty=2))
        db.commit()
    blocked = api.post(
        "/api/outbound", headers=headers,
        json={"department": "厨房", "outbound_date": today.isoformat(),
              "items": [{"product_id": expired_only["id"], "qty": 1}]},
    ).json()
    assert api.post(f"/api/outbound/{blocked['id']}/approve", headers=headers).status_code == 409


def test_negative_outbound_quantity_is_rejected(api: TestClient):
    headers = auth(login(api, "admin", "admin-pass-123"))
    product = create_product(api, headers)
    for qty in (-5, 0):
        response = api.post(
            "/api/outbound", headers=headers,
            json={"department": "厨房", "outbound_date": date.today().isoformat(),
                  "items": [{"product_id": product["id"], "qty": qty}]},
        )
        assert response.status_code == 422


def test_frontend_fallback_serves_spa_and_assets(api: TestClient, tmp_path, monkeypatch):
    from app import main

    assets = tmp_path / "assets"
    assets.mkdir()
    (tmp_path / "index.html").write_text("<html>inventory</html>", encoding="utf-8")
    (assets / "app.js").write_text("window.inventory = true", encoding="utf-8")
    monkeypatch.setattr(main, "STATIC_DIR", tmp_path)

    assert api.get("/dashboard").text == "<html>inventory</html>"
    assert api.get("/assets/app.js").text == "window.inventory = true"
    assert api.get("/api/not-a-route").status_code == 404


def test_inbound_transaction_tracks_quantity_without_amount(api: TestClient):
    headers = auth(login(api, "admin", "admin-pass-123"))
    product = create_product(api, headers)
    created = create_inbound(api, headers, product["id"], batch_no="COST-FREE")
    assert api.post(f"/api/inbound/{created['id']}/approve", headers=headers).status_code == 200
    with api.app.state.test_session() as db:
        batch = db.scalar(select(StockBatch).where(StockBatch.batch_no == "COST-FREE"))
        tx = db.scalar(select(StockTransaction).where(StockTransaction.transaction_type == "INBOUND"))
        balance = db.scalar(select(StockBalance).where(StockBalance.product_id == product["id"]))
        assert float(batch.remaining_qty) == 12
        assert float(tx.quantity_change) == 12
        assert float(balance.quantity) == 12


def test_reject_flow_and_pending_dashboard(api: TestClient):
    admin_headers = auth(login(api, "admin", "admin-pass-123"))
    api.post(
        "/api/users", headers=admin_headers,
        json={"username": "kitchen1", "display_name": "厨房员工", "password": "staff-pass-123"},
    )
    staff_headers = auth(login(api, "kitchen1", "staff-pass-123"))
    product = create_product(api, admin_headers, code="REJ001")
    created = create_inbound(api, staff_headers, product["id"])

    assert api.get("/api/dashboard", headers=admin_headers).json()["pending_inbound_count"] == 1
    admin_orders = api.get("/api/inbound", params={"status": "draft"}, headers=admin_headers).json()
    assert any(order["id"] == created["id"] for order in admin_orders)
    assert "total_amount" not in admin_orders[0]
    assert "supplier_name" not in admin_orders[0]

    response = api.post(
        f"/api/inbound/{created['id']}/reject", headers=admin_headers,
        json={"reason": "批号不清晰，请重新提交"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert api.post(
        f"/api/inbound/{created['id']}/reject", headers=admin_headers, json={"reason": "重复驳回"}
    ).status_code == 409
    assert api.get("/api/dashboard", headers=admin_headers).json()["pending_inbound_count"] == 0


def test_return_and_scrap_adjustments_change_quantity(api: TestClient):
    headers = auth(login(api, "admin", "admin-pass-123"))
    product = create_product(api, headers, code="ADJ001")
    with api.app.state.test_session() as db:
        db.add(StockBalance(product_id=product["id"], quantity=10))
        db.add(StockBatch(product_id=product["id"], batch_no="B1", expiry_date=date.today() + timedelta(days=10),
                          received_date=datetime.utcnow(), remaining_qty=10))
        db.flush()
        batch_id = db.scalar(select(StockBatch).where(StockBatch.batch_no == "B1")).id
        db.commit()

    returned = api.post(
        "/api/adjustments", headers=headers,
        json={"adjustment_type": "return", "product_id": product["id"], "batch_id": batch_id,
              "qty": 2, "reason": "领用后剩余退回"},
    ).json()
    assert api.post(f"/api/adjustments/{returned['id']}/approve", headers=headers).status_code == 200

    scrapped = api.post(
        "/api/adjustments", headers=headers,
        json={"adjustment_type": "scrap", "product_id": product["id"], "qty": 3, "reason": "过期变质"},
    ).json()
    assert api.post(f"/api/adjustments/{scrapped['id']}/approve", headers=headers).status_code == 200
    assert all(row["status"] == "approved" for row in api.get("/api/adjustments", headers=headers).json())

    with api.app.state.test_session() as db:
        balance = db.scalar(select(StockBalance).where(StockBalance.product_id == product["id"]))
        assert float(balance.quantity) == 9
        types = [row[0] for row in db.execute(select(StockTransaction.transaction_type))]
        assert "RETURN" in types and "SCRAP" in types


def test_outbound_list_and_approval_timestamp(api: TestClient):
    headers = auth(login(api, "admin", "admin-pass-123"))
    product = create_product(api, headers, code="OUT-LIST")
    create_inbound(api, headers, product["id"], batch_no="OUT-LIST-BATCH")
    inbound = api.get("/api/inbound", headers=headers).json()[0]
    assert api.post(f"/api/inbound/{inbound['id']}/approve", headers=headers).status_code == 200

    created = api.post(
        "/api/outbound", headers=headers,
        json={"department": "厨房", "outbound_date": date.today().isoformat(),
              "items": [{"product_id": product["id"], "qty": 1}]},
    ).json()
    assert api.post(f"/api/outbound/{created['id']}/approve", headers=headers).status_code == 200
    orders = api.get("/api/outbound", headers=headers)
    assert orders.status_code == 200
    assert orders.json()[0]["approved_at"] is not None


def test_rejected_inbound_cannot_be_approved(api: TestClient):
    headers = auth(login(api, "admin", "admin-pass-123"))
    product = create_product(api, headers, code="REJ-APPROVE")
    created = create_inbound(api, headers, product["id"], batch_no="REJ-APPROVE-BATCH")
    assert api.post(
        f"/api/inbound/{created['id']}/reject", headers=headers, json={"reason": "信息有误"}
    ).status_code == 200
    assert api.post(f"/api/inbound/{created['id']}/approve", headers=headers).status_code == 409
    assert all(row["quantity"] == 0 for row in api.get("/api/inventory", headers=headers).json())


def test_scrap_with_specified_batch_does_not_consume_other_batches(api: TestClient):
    headers = auth(login(api, "admin", "admin-pass-123"))
    product = create_product(api, headers, code="SCRAP-BATCH")
    with api.app.state.test_session() as db:
        db.add(StockBalance(product_id=product["id"], quantity=10))
        db.add_all([
            StockBatch(product_id=product["id"], batch_no="SCRAP-A", expiry_date=date.today() + timedelta(days=10),
                       received_date=datetime.utcnow(), remaining_qty=4),
            StockBatch(product_id=product["id"], batch_no="SCRAP-B", expiry_date=date.today() + timedelta(days=20),
                       received_date=datetime.utcnow(), remaining_qty=6),
        ])
        db.commit()
        batch_id = db.scalar(select(StockBatch).where(StockBatch.batch_no == "SCRAP-B")).id

    created = api.post(
        "/api/adjustments", headers=headers,
        json={"adjustment_type": "scrap", "product_id": product["id"], "batch_id": batch_id,
              "qty": 7, "reason": "指定批次报损"},
    ).json()
    assert api.post(f"/api/adjustments/{created['id']}/approve", headers=headers).status_code == 409
    with api.app.state.test_session() as db:
        remaining = {batch.batch_no: float(batch.remaining_qty)
                     for batch in db.scalars(select(StockBatch).where(StockBatch.product_id == product["id"]))}
    assert remaining == {"SCRAP-A": 4, "SCRAP-B": 6}
