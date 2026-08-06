import uuid

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.product import Product


class ProductRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, product_id: uuid.UUID) -> Product | None:
        return self.db.query(Product).filter(Product.id == product_id).first()

    def _adjust_stock_stmt(self, product_id: uuid.UUID, quantity_change: int, expected_version: int) -> int:
        stmt = (
            update(Product)
            .where(Product.id == product_id)
            .where(Product.version == expected_version)
            .where((Product.stock + quantity_change) >= 0)
            .values(stock=Product.stock + quantity_change, version=Product.version + 1)
        )
        return self.db.execute(stmt).rowcount

    def adjust_stock(self, product_id: uuid.UUID, quantity_change: int, expected_version: int) -> int:
        rowcount = self._adjust_stock_stmt(product_id, quantity_change, expected_version)
        self.db.commit()
        return rowcount

    def adjust_stock_in_transaction(self, product_id: uuid.UUID, quantity_change: int, expected_version: int) -> int:
        """Mesma operação atômica, sem commit -- quem chama controla a transação.
        Usado por OrderService.confirm_payment para decrementar N produtos
        atomicamente: se um item falhar, rollback desfaz todos os anteriores."""
        return self._adjust_stock_stmt(product_id, quantity_change, expected_version)

    def list_paginated(self, page: int, page_size: int) -> tuple[list[Product], int]:
        query = self.db.query(Product).order_by(Product.created_at.desc())
        total = query.count()
        items = query.offset((page - 1) * page_size).limit(page_size).all()
        return items, total

    def create(self, **fields) -> Product:
        product = Product(**fields)
        self.db.add(product)
        self.db.commit()
        self.db.refresh(product)
        return product

    def update(self, product: Product, **fields) -> Product:
        for key, value in fields.items():
            if value is not None:
                setattr(product, key, value)
        self.db.commit()
        self.db.refresh(product)
        return product

    def delete(self, product: Product) -> None:
        self.db.delete(product)
        self.db.commit()
