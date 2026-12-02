from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token, get_current_user, hash_password, require_admin, verify_password
from app.models.inventory import (
    Adjustment,
    Category,
    InboundItem,
    InboundOrder,
    OutboundItem,
    OutboundOrder,
    Product,
    Role,
    StockBalance,
    StockBatch,
    User,
)
from app.schemas import (
    AdjustmentCreate,
    CurrentUserResponse,
    InboundCreate,
    LoginRequest,
    OutboundCreate,
    ProductCreate,
    ProductResponse,
    RejectRequest,
    TokenResponse,
    UserCreate,
    UserResponse,
)
from app.services.inventory import approve_adjustment, approve_inbound, approve_outbound, order_no

router = APIRouter()


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == payload.username))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    return TokenResponse(access_token=create_access_token(user.id))


def user_response(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role_code": user.role.role_code,
        "role_name": user.role.role_name,
        "is_active": user.is_active,
    }


@router.get("/auth/me", response_model=CurrentUserResponse)
def current_user(user: User = Depends(get_current_user)):
    return {**user_response(user), "is_admin": user.role.role_code == "admin"}


@router.get("/users", response_model=list[UserResponse])
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    users = db.scalars(select(User).order_by(User.username)).all()
    return [user_response(user) for user in users]


@router.post("/users", response_model=UserResponse, status_code=201)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    role = db.scalar(select(Role).where(Role.role_code == "staff"))
    if role is None:
        role = Role(role_code="staff", role_name="普通员工", permissions='["inventory:read", "inbound:create", "outbound:create"]')
        db.add(role)
        db.flush()
    user = User(
        username=payload.username,
        display_name=payload.display_name,
        password_hash=hash_password(payload.password),
        role_id=role.id,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="用户名已存在")
    db.refresh(user)
    return user_response(user)


@router.get("/products", response_model=list[ProductResponse])
def list_products(
    keyword: str | None = None,
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(Product)
    if keyword:
        stmt = stmt.where(
            Product.name.contains(keyword)
            | Product.product_code.contains(keyword)
            | Product.brand.contains(keyword)
        )
    if not (include_inactive and user.role.role_code == "admin"):
        stmt = stmt.where(Product.is_active.is_(True))
    return db.scalars(stmt.order_by(Product.name).limit(500)).all()


@router.put("/products/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int,
    payload: ProductCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="商品不存在")
    duplicate = db.scalar(
        select(Product).where(Product.product_code == payload.product_code, Product.id != product_id)
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="商品编号已存在")
    for key, value in payload.model_dump().items():
        setattr(product, key, value)
    db.commit()
    db.refresh(product)
    return product


@router.post("/products/{product_id}/set-active", response_model=ProductResponse)
def set_product_active(
    product_id: int,
    is_active: bool,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="商品不存在")
    product.is_active = is_active
    db.commit()
    db.refresh(product)
    return product


@router.post("/products", response_model=ProductResponse)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    if db.scalar(select(Product).where(Product.product_code == payload.product_code)):
        raise HTTPException(status_code=409, detail="商品编号已存在")
    product = Product(**payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.get("/inventory")
def inventory(
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(Product, StockBalance).join(
        StockBalance, StockBalance.product_id == Product.id, isouter=True
    )
    if not (include_inactive and user.role.role_code == "admin"):
        stmt = stmt.where(Product.is_active.is_(True))
    rows = db.execute(stmt.order_by(Product.name)).all()
    return [{
        "id": product.id,
        "product_code": product.product_code,
        "name": product.name,
        "brand": product.brand,
        "specification": product.specification,
        "category_id": product.category_id,
        "storage_location": product.storage_location,
        "base_unit": product.base_unit,
        "quantity": balance.quantity if balance else 0,
        "min_stock": product.min_stock,
        "max_stock": product.max_stock,
        "is_active": product.is_active,
    } for product, balance in rows]


@router.get("/dashboard")
def dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    today = date.today()
    expiry_limit = today + timedelta(days=30)
    quantity = func.coalesce(StockBalance.quantity, 0)
    low_stock_rows = db.execute(
        select(Product, quantity.label("quantity"))
        .join(StockBalance, StockBalance.product_id == Product.id, isouter=True)
        .where(
            Product.is_active.is_(True),
            or_(quantity <= 0, and_(Product.min_stock > 0, quantity < Product.min_stock)),
        )
        .order_by(quantity, Product.name)
        .limit(50)
    ).all()

    def batch_summary(batch: StockBatch, product: Product) -> dict:
        days_left = (batch.expiry_date - today).days
        return {
            "product_id": product.id,
            "product_code": product.product_code,
            "product_name": product.name,
            "batch_no": batch.batch_no,
            "remaining_qty": batch.remaining_qty,
            "base_unit": product.base_unit,
            "expiry_date": batch.expiry_date,
            "days_left": days_left,
        }

    expiring_rows = db.execute(
        select(StockBatch, Product)
        .join(Product, Product.id == StockBatch.product_id)
        .where(
            StockBatch.remaining_qty > 0,
            StockBatch.expiry_date >= today,
            StockBatch.expiry_date <= expiry_limit,
        )
        .order_by(StockBatch.expiry_date, Product.name)
        .limit(100)
    ).all()
    expired_rows = db.execute(
        select(StockBatch, Product)
        .join(Product, Product.id == StockBatch.product_id)
        .where(StockBatch.remaining_qty > 0, StockBatch.expiry_date < today)
        .order_by(StockBatch.expiry_date, Product.name)
        .limit(100)
    ).all()

    return {
        "product_count": db.scalar(select(func.count(Product.id)).where(Product.is_active.is_(True))) or 0,
        "expiry_window_days": 30,
        "pending_inbound_count": db.scalar(
            select(func.count(InboundOrder.id)).where(InboundOrder.status == "draft")
        ) or 0,
        "pending_outbound_count": db.scalar(
            select(func.count(OutboundOrder.id)).where(OutboundOrder.status == "draft")
        ) or 0,
        "low_stock_products": [{
            "product_id": product.id,
            "product_code": product.product_code,
            "product_name": product.name,
            "quantity": stock_qty,
            "min_stock": product.min_stock,
            "base_unit": product.base_unit,
        } for product, stock_qty in low_stock_rows],
        "expiring_batches": [batch_summary(batch, product) for batch, product in expiring_rows],
        "expired_batches": [batch_summary(batch, product) for batch, product in expired_rows],
    }


@router.get("/inbound")
def list_inbound_orders(
    status: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(InboundOrder)
    if status:
        stmt = stmt.where(InboundOrder.status == status)
    orders = db.scalars(stmt.order_by(InboundOrder.order_date.desc(), InboundOrder.id.desc()).limit(200)).all()
    if not orders:
        return []

    order_ids = [order.id for order in orders]
    user_ids = {order.created_by for order in orders} | {
        order.approved_by for order in orders if order.approved_by is not None
    }
    user_names = {
        row.id: row.display_name
        for row in db.scalars(select(User).where(User.id.in_(user_ids))).all()
    } if user_ids else {}
    items_by_order: dict[int, list] = {}
    item_rows = db.execute(
        select(InboundItem, Product)
        .join(Product, Product.id == InboundItem.product_id)
        .where(InboundItem.inbound_order_id.in_(order_ids))
        .order_by(InboundItem.id)
    ).all()
    for item, product in item_rows:
        row = {
            "id": item.id,
            "product_code": product.product_code,
            "product_name": product.name,
            "brand": product.brand,
            "purchase_qty": float(item.purchase_qty),
            "purchase_unit": item.purchase_unit,
            "base_qty": float(item.base_qty),
            "base_unit": product.base_unit,
            "batch_no": item.batch_no,
            "production_date": item.production_date,
            "expiry_date": item.expiry_date,
        }
        items_by_order.setdefault(item.inbound_order_id, []).append(row)

    return [{
        "id": order.id,
        "order_no": order.order_no,
        "status": order.status,
        "order_date": order.order_date,
        "created_by_name": user_names.get(order.created_by, ""),
        "approved_by_name": user_names.get(order.approved_by) if order.approved_by else None,
        "approved_at": order.approved_at,
        "remark": order.remark,
        "items": items_by_order.get(order.id, []),
    } for order in orders]


@router.get("/outbound")
def list_outbound_orders(
    status: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(OutboundOrder)
    if status:
        stmt = stmt.where(OutboundOrder.status == status)
    orders = db.scalars(stmt.order_by(OutboundOrder.outbound_date.desc(), OutboundOrder.id.desc()).limit(200)).all()
    if not orders:
        return []

    order_ids = [order.id for order in orders]
    user_ids = {order.applicant_id for order in orders} | {
        order.approved_by for order in orders if order.approved_by is not None
    }
    user_names = {
        row.id: row.display_name
        for row in db.scalars(select(User).where(User.id.in_(user_ids))).all()
    } if user_ids else {}

    items_by_order: dict[int, list] = {}
    item_rows = db.execute(
        select(OutboundItem, Product)
        .join(Product, Product.id == OutboundItem.product_id)
        .where(OutboundItem.outbound_order_id.in_(order_ids))
        .order_by(OutboundItem.id)
    ).all()
    for item, product in item_rows:
        row = {
            "id": item.id,
            "product_code": product.product_code,
            "product_name": product.name,
            "brand": product.brand,
            "requested_qty": float(item.requested_qty),
            "base_qty": float(item.base_qty),
            "base_unit": product.base_unit,
        }
        items_by_order.setdefault(item.outbound_order_id, []).append(row)

    return [{
        "id": order.id,
        "order_no": order.order_no,
        "status": order.status,
        "outbound_date": order.outbound_date,
        "department": order.department,
        "applicant_name": user_names.get(order.applicant_id, ""),
        "approved_by_name": user_names.get(order.approved_by) if order.approved_by else None,
        "approved_at": order.approved_at,
        "remark": order.remark,
        "items": items_by_order.get(order.id, []),
    } for order in orders]


@router.post("/inbound")
def create_inbound(
    payload: InboundCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = InboundOrder(
        order_no=order_no("IN"),
        order_date=payload.order_date,
        remark=payload.remark,
        created_by=user.id,
    )
    db.add(order)
    db.flush()
    for line in payload.items:
        if line.custom_product:
            if user.role.role_code != "admin":
                db.rollback()
                raise HTTPException(status_code=403, detail="仅管理员可通过入库新增商品档案")
            data = line.custom_product
            if db.scalar(select(Product).where(Product.product_code == data.product_code)):
                db.rollback()
                raise HTTPException(status_code=409, detail=f"商品编号已存在：{data.product_code}")
            if data.category_id is not None and db.get(Category, data.category_id) is None:
                db.rollback()
                raise HTTPException(status_code=404, detail="商品分类不存在")
            product = Product(**data.model_dump())
            db.add(product)
            db.flush()
        else:
            product = db.get(Product, line.product_id)
        if product is None:
            db.rollback()
            raise HTTPException(status_code=404, detail="商品不存在")
        base_qty = line.purchase_qty * product.conversion_rate
        db.add(InboundItem(
            inbound_order_id=order.id,
            product_id=product.id,
            purchase_qty=line.purchase_qty,
            purchase_unit=product.purchase_unit,
            conversion_rate_snapshot=product.conversion_rate,
            base_qty=base_qty,
            production_date=line.production_date,
            expiry_date=line.expiry_date,
            batch_no=line.batch_no or order_no("LOT"),
        ))
    db.commit()
    db.refresh(order)
    return {"id": order.id, "order_no": order.order_no, "status": order.status}


@router.post("/inbound/{order_id}/approve")
def approve_inbound_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    order = db.scalar(select(InboundOrder).where(InboundOrder.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="入库单不存在")
    try:
        approve_inbound(db, order, user.id)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc))
    return {"id": order.id, "status": order.status}


@router.post("/inbound/{order_id}/reject")
def reject_inbound_order(
    order_id: int,
    payload: RejectRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    order = db.scalar(select(InboundOrder).where(InboundOrder.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="入库单不存在")
    if order.status != "draft":
        raise HTTPException(status_code=409, detail="只有待审核的入库单可以驳回")
    order.status = "rejected"
    order.remark = f"{order.remark or ''}\n[驳回] {payload.reason}".strip()
    order.approved_by = user.id
    order.approved_at = datetime.utcnow()
    db.commit()
    return {"id": order.id, "status": order.status}


@router.post("/outbound")
def create_outbound(
    payload: OutboundCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = OutboundOrder(
        order_no=order_no("OUT"),
        department=payload.department,
        applicant_id=user.id,
        outbound_date=payload.outbound_date,
        remark=payload.remark,
    )
    db.add(order)
    db.flush()
    for line in payload.items:
        product = db.get(Product, line.product_id)
        if product is None:
            raise HTTPException(status_code=404, detail="商品不存在")
        db.add(OutboundItem(
            outbound_order_id=order.id,
            product_id=product.id,
            requested_qty=line.qty,
            base_qty=line.qty,
        ))
    db.commit()
    db.refresh(order)
    return {"id": order.id, "order_no": order.order_no, "status": order.status}


@router.post("/outbound/{order_id}/approve")
def approve_outbound_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    order = db.scalar(select(OutboundOrder).where(OutboundOrder.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="领用单不存在")
    try:
        approve_outbound(db, order, user.id)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc))
    return {"id": order.id, "status": order.status}


@router.post("/outbound/{order_id}/reject")
def reject_outbound_order(
    order_id: int,
    payload: RejectRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    order = db.scalar(select(OutboundOrder).where(OutboundOrder.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="领用单不存在")
    if order.status != "draft":
        raise HTTPException(status_code=409, detail="只有待审核的领用单可以驳回")
    order.status = "rejected"
    order.remark = f"{order.remark or ''}\n[驳回] {payload.reason}".strip()
    order.approved_by = user.id
    order.approved_at = datetime.utcnow()
    db.commit()
    return {"id": order.id, "status": order.status}


@router.get("/batches")
def list_batches(
    keyword: str | None = None,
    stock_status: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    today = date.today()
    stmt = (
        select(StockBatch, Product)
        .join(Product, Product.id == StockBatch.product_id)
        .where(StockBatch.remaining_qty > 0)
    )
    if keyword:
        stmt = stmt.where(
            Product.name.contains(keyword)
            | Product.product_code.contains(keyword)
            | Product.brand.contains(keyword)
            | StockBatch.batch_no.contains(keyword)
        )
    rows = db.execute(
        stmt.order_by(
            StockBatch.expiry_date.is_(None).asc(), StockBatch.expiry_date.asc(), StockBatch.received_date.asc()
        ).limit(500)
    ).all()
    result = []
    for batch, product in rows:
        days_left = (batch.expiry_date - today).days if batch.expiry_date else None
        state = (
            "expired" if days_left is not None and days_left < 0
            else "expiring" if days_left is not None and days_left <= 30
            else "ok"
        )
        if stock_status and state != stock_status:
            continue
        result.append({
            "id": batch.id,
            "product_id": product.id,
            "product_code": product.product_code,
            "product_name": product.name,
            "brand": product.brand,
            "specification": product.specification,
            "base_unit": product.base_unit,
            "storage_location": product.storage_location,
            "batch_no": batch.batch_no,
            "production_date": batch.production_date,
            "expiry_date": batch.expiry_date,
            "days_left": days_left,
            "remaining_qty": float(batch.remaining_qty),
            "received_date": batch.received_date,
            "status": state,
        })
    return result


@router.post("/adjustments")
def create_adjustment(
    payload: AdjustmentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    product = db.get(Product, payload.product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="商品不存在")
    if payload.batch_id is not None:
        batch = db.get(StockBatch, payload.batch_id)
        if batch is None or batch.product_id != product.id:
            raise HTTPException(status_code=404, detail="批次不存在")
    adjustment = Adjustment(
        adjustment_no=order_no("ADJ"),
        adjustment_type=payload.adjustment_type,
        product_id=payload.product_id,
        batch_id=payload.batch_id,
        qty=payload.qty,
        reason=payload.reason.strip(),
        status="draft",
        created_by=user.id,
    )
    db.add(adjustment)
    db.commit()
    db.refresh(adjustment)
    return {"id": adjustment.id, "adjustment_no": adjustment.adjustment_no, "status": adjustment.status}


@router.get("/adjustments")
def list_adjustments(
    status: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(Adjustment, Product).join(Product, Product.id == Adjustment.product_id)
    if status:
        stmt = stmt.where(Adjustment.status == status)
    rows = db.execute(stmt.order_by(Adjustment.created_at.desc(), Adjustment.id.desc()).limit(200)).all()
    if not rows:
        return []
    user_ids = {row.created_by for row, _ in rows} | {
        row.approved_by for row, _ in rows if row.approved_by is not None
    }
    user_names = {
        user.id: user.display_name
        for user in db.scalars(select(User).where(User.id.in_(user_ids))).all()
    } if user_ids else {}
    batch_ids = {row.batch_id for row, _ in rows if row.batch_id is not None}
    batch_numbers = {
        batch.id: batch.batch_no
        for batch in db.scalars(select(StockBatch).where(StockBatch.id.in_(batch_ids))).all()
    } if batch_ids else {}
    return [{
        "id": adjustment.id,
        "adjustment_no": adjustment.adjustment_no,
        "adjustment_type": adjustment.adjustment_type,
        "status": adjustment.status,
        "product_id": product.id,
        "product_name": product.name,
        "product_code": product.product_code,
        "brand": product.brand,
        "base_unit": product.base_unit,
        "qty": float(adjustment.qty),
        "batch_id": adjustment.batch_id,
        "batch_no": batch_numbers.get(adjustment.batch_id),
        "reason": adjustment.reason,
        "created_by_name": user_names.get(adjustment.created_by, ""),
        "approved_by_name": user_names.get(adjustment.approved_by) if adjustment.approved_by else None,
        "created_at": adjustment.created_at,
        "approved_at": adjustment.approved_at,
    } for adjustment, product in rows]


@router.post("/adjustments/{adjustment_id}/approve")
def approve_adjustment_order(
    adjustment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    adjustment = db.scalar(select(Adjustment).where(Adjustment.id == adjustment_id).with_for_update())
    if adjustment is None:
        raise HTTPException(status_code=404, detail="调整单不存在")
    try:
        approve_adjustment(db, adjustment, user.id)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc))
    return {"id": adjustment.id, "status": adjustment.status}


@router.post("/adjustments/{adjustment_id}/reject")
def reject_adjustment_order(
    adjustment_id: int,
    payload: RejectRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    adjustment = db.scalar(select(Adjustment).where(Adjustment.id == adjustment_id).with_for_update())
    if adjustment is None:
        raise HTTPException(status_code=404, detail="调整单不存在")
    if adjustment.status != "draft":
        raise HTTPException(status_code=409, detail="只有待审核的调整单可以驳回")
    adjustment.status = "rejected"
    adjustment.reason = f"{adjustment.reason}\n[驳回] {payload.reason}".strip()
    adjustment.approved_by = user.id
    adjustment.approved_at = datetime.utcnow()
    db.commit()
    return {"id": adjustment.id, "status": adjustment.status}
