from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings


LEGACY_INVENTORY_COLUMNS = {
    "inbound_orders": ("supplier_id", "total_amount"),
    "inbound_items": ("unit_price", "line_amount"),
    "stock_batches": ("unit_cost", "supplier_id"),
    "stock_balances": ("average_cost", "stock_value"),
    "outbound_items": ("unit_cost", "line_cost"),
    "outbound_orders": ("total_cost",),
    "stock_transactions": ("unit_cost", "amount_change"),
}

# 已有数据库升级时补齐的新列（create_all 不会修改已存在的表）
NEW_COLUMNS = {
    "outbound_orders": {"approved_at": "DATETIME"},
}


class Base(DeclarativeBase):
    pass


engine_options = {"pool_pre_ping": True}
if settings.database_url.startswith("sqlite"):
    engine_options["connect_args"] = {"check_same_thread": False}

engine = create_engine(settings.database_url, **engine_options)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def make_legacy_inventory_columns_optional(bind=engine):
    if bind.dialect.name != "mysql":
        return

    with bind.begin() as connection:
        inspector = inspect(connection)
        for table_name, column_names in LEGACY_INVENTORY_COLUMNS.items():
            if not inspector.has_table(table_name):
                continue
            columns = {column["name"]: column for column in inspector.get_columns(table_name)}
            for column_name in column_names:
                column = columns.get(column_name)
                if column is None or column["nullable"]:
                    continue
                column_type = column["type"].compile(dialect=connection.dialect)
                connection.execute(text(
                    f"ALTER TABLE `{table_name}` "
                    f"MODIFY COLUMN `{column_name}` {column_type} NULL"
                ))


def ensure_new_columns(bind=engine):
    with bind.begin() as connection:
        inspector = inspect(connection)
        for table_name, columns in NEW_COLUMNS.items():
            if not inspector.has_table(table_name):
                continue
            existing = {column["name"] for column in inspector.get_columns(table_name)}
            for column_name, column_type in columns.items():
                if column_name not in existing:
                    connection.execute(text(
                        f"ALTER TABLE `{table_name}` ADD COLUMN `{column_name}` {column_type} NULL"
                    ))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
