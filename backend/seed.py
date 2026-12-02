import os

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.inventory import Category, Product, Role, User

def seed_database(include_demo_product=True):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        role = db.query(Role).filter_by(role_code="admin").first()
        if role is None:
            role = Role(role_code="admin", role_name="老板/管理员", permissions='["*"]')
            db.add(role)
            db.flush()

        staff_role = db.query(Role).filter_by(role_code="staff").first()
        if staff_role is None:
            db.add(Role(
                role_code="staff",
                role_name="普通员工",
                permissions='["inventory:read", "inbound:create", "outbound:create"]',
            ))

        if db.query(User).filter_by(username="admin").first() is None:
            db.add(User(
                username="admin",
                password_hash=hash_password(os.getenv("ADMIN_PASSWORD", "admin123")),
                display_name="系统管理员",
                role_id=role.id,
            ))

        category = db.query(Category).filter_by(category_name="调味料").first()
        if category is None:
            category = Category(category_name="调味料")
            db.add(category)
            db.flush()

        if include_demo_product and db.query(Product).filter_by(product_code="T001").first() is None:
            db.add(Product(
                product_code="T001",
                name="生抽",
                category_id=category.id,
                base_unit="瓶",
                purchase_unit="箱",
                conversion_rate=6,
                min_stock=5,
                max_stock=30,
                storage_location="调料架A区",
                shelf_life_days=365,
            ))

        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
    print("Seed completed")
