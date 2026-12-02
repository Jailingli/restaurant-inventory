from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.inventory import (
    Adjustment,
    Product,
    InboundItem,
    InboundOrder,
    OutboundItem,
    OutboundOrder,
    StockBalance,
    StockBatch,
    StockTransaction,
)

ZERO = Decimal("0")


def order_no(prefix: str) -> str:
    return f"{prefix}{datetime.utcnow().strftime('%Y%m%d%H%M%S')}{uuid4().hex[:6].upper()}"


def get_or_create_balance(db: Session, product_id: int) -> StockBalance:
    balance = db.scalar(
        select(StockBalance).where(StockBalance.product_id == product_id).with_for_update()
    )
    if balance is None:
        balance = StockBalance(product_id=product_id, quantity=0)
        db.add(balance)
        db.flush()
    return balance


def eligible_batches(db: Session, product_id: int) -> list[StockBatch]:
    batches = db.scalars(
        select(StockBatch)
        .where(StockBatch.product_id == product_id, StockBatch.remaining_qty > 0)
        .order_by(StockBatch.expiry_date.is_(None).asc(), StockBatch.expiry_date.asc(), StockBatch.received_date.asc())
        .with_for_update()
    ).all()
    return [
        batch for batch in batches
        if batch.expiry_date is None or batch.expiry_date >= date.today()
    ]


def add_transaction(
    db: Session,
    product_id: int,
    batch_id: int | None,
    transaction_type: str,
    quantity_change: Decimal,
    source_type: str,
    source_order_id: int,
    operator_id: int,
) -> None:
    db.add(StockTransaction(
        transaction_no=order_no("TX"),
        product_id=product_id,
        batch_id=batch_id,
        transaction_type=transaction_type,
        quantity_change=quantity_change,
        source_type=source_type,
        source_order_id=source_order_id,
        operator_id=operator_id,
        created_at=datetime.utcnow(),
    ))


def approve_inbound(db: Session, order: InboundOrder, approver_id: int) -> None:
    if order.status != "draft":
        raise ValueError("只有待审核的入库单可以审核")

    items = db.scalars(select(InboundItem).where(InboundItem.inbound_order_id == order.id)).all()
    for item in items:
        if item.conversion_rate_snapshot <= 0:
            raise ValueError("商品换算率必须大于零")
        batch = StockBatch(
            product_id=item.product_id,
            batch_no=item.batch_no,
            production_date=item.production_date,
            expiry_date=item.expiry_date,
            received_date=datetime.utcnow(),
            remaining_qty=item.base_qty,
            source_inbound_item_id=item.id,
        )
        db.add(batch)
        db.flush()

        balance = get_or_create_balance(db, item.product_id)
        balance.quantity += item.base_qty
        add_transaction(
            db, item.product_id, batch.id, "INBOUND", item.base_qty,
            "inbound", order.id, approver_id,
        )

    order.status = "received"
    order.approved_by = approver_id
    order.approved_at = datetime.utcnow()


def approve_outbound(db: Session, order: OutboundOrder, approver_id: int) -> None:
    if order.status != "draft":
        raise ValueError("只有待审核的领用单可以审核")

    items = db.scalars(select(OutboundItem).where(OutboundItem.outbound_order_id == order.id)).all()
    for item in items:
        if item.base_qty <= 0:
            raise ValueError("领用数量必须大于零")
        balance = db.scalar(select(StockBalance).where(StockBalance.product_id == item.product_id).with_for_update())
        if balance is None or balance.quantity < item.base_qty:
            raise ValueError("可用库存不足")

        remaining = item.base_qty
        batches = eligible_batches(db, item.product_id)
        available = sum((batch.remaining_qty for batch in batches), ZERO)
        if available < remaining:
            raise ValueError("可领用库存不足；已过期批次禁止领用")

        for batch in batches:
            if remaining <= 0:
                break
            qty = min(remaining, batch.remaining_qty)
            if qty <= 0:
                continue
            batch.remaining_qty -= qty
            remaining -= qty
            add_transaction(
                db, item.product_id, batch.id, "OUTBOUND", -qty,
                "outbound", order.id, approver_id,
            )
        if remaining > 0:
            raise ValueError("可领用库存不足；已过期批次禁止领用")

        balance.quantity -= item.base_qty

    order.status = "outbound"
    order.approved_by = approver_id
    order.approved_at = datetime.utcnow()


def approve_adjustment(db: Session, adjustment: Adjustment, approver_id: int) -> None:
    if adjustment.status != "draft":
        raise ValueError("单据已处理")
    product = db.get(Product, adjustment.product_id)
    if product is None:
        raise ValueError("商品不存在")

    balance = get_or_create_balance(db, product.id)
    if adjustment.adjustment_type == "return":
        batch = None
        if adjustment.batch_id is not None:
            batch = db.get(StockBatch, adjustment.batch_id)
            if batch is None or batch.product_id != product.id:
                raise ValueError("指定批次不存在")
            batch.remaining_qty += adjustment.qty
        else:
            batch = StockBatch(
                product_id=product.id,
                batch_no=f"RET{datetime.utcnow().strftime('%Y%m%d%H%M%S')}{uuid4().hex[:4].upper()}",
                production_date=None,
                expiry_date=None,
                received_date=datetime.utcnow(),
                remaining_qty=adjustment.qty,
            )
            db.add(batch)
            db.flush()
        balance.quantity += adjustment.qty
        add_transaction(
            db, product.id, batch.id, "RETURN", adjustment.qty,
            "adjustment", adjustment.id, approver_id,
        )
    else:
        if balance.quantity < adjustment.qty:
            raise ValueError("可报损库存不足")
        if adjustment.batch_id is not None:
            selected = db.scalar(
                select(StockBatch).where(StockBatch.id == adjustment.batch_id).with_for_update()
            )
            if selected is None or selected.product_id != product.id:
                raise ValueError("指定批次不存在")
            batches = [selected] if selected.remaining_qty > 0 else []
            insufficient_message = "指定批次剩余数量不足"
        else:
            batches = db.scalars(
                select(StockBatch)
                .where(StockBatch.product_id == product.id, StockBatch.remaining_qty > 0)
                .order_by(StockBatch.expiry_date.is_(None).asc(), StockBatch.expiry_date.asc(), StockBatch.received_date.asc())
                .with_for_update()
            ).all()
            insufficient_message = "可报损批次库存不足"
        available = sum((batch.remaining_qty for batch in batches), ZERO)
        if available < adjustment.qty:
            raise ValueError(insufficient_message)

        remaining = adjustment.qty
        for batch in batches:
            if remaining <= 0:
                break
            qty = min(remaining, batch.remaining_qty)
            if qty <= 0:
                continue
            batch.remaining_qty -= qty
            remaining -= qty
            add_transaction(
                db, product.id, batch.id, "SCRAP", -qty,
                "adjustment", adjustment.id, approver_id,
            )
        balance.quantity -= adjustment.qty

    adjustment.status = "approved"
    adjustment.approved_by = approver_id
    adjustment.approved_at = datetime.utcnow()
