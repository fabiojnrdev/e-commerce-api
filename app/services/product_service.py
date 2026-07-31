import math
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    InsufficientStockError,
    OptimisticLockError,
    ProductInUseError,
    ProductNotFoundError,
)
from app.models.product import Product
from app.repositories.product_repository import ProductRepository
from app.schemas.product import ProductCreate, ProductUpdate


class ProductService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ProductRepository(db)

    def get(self, product_id: uuid.UUID) -> Product:
        product = self.repo.get_by_id(product_id)
        if not product:
            raise ProductNotFoundError(f"Produto {product_id} não encontrado.")
        return product

    def list(self, page: int, page_size: int) -> tuple[list[Product], int, int]:
        items, total = self.repo.list_paginated(page, page_size)
        total_pages = math.ceil(total / page_size) if total else 0
        return items, total, total_pages

    def create(self, payload: ProductCreate) -> Product:
        return self.repo.create(**payload.model_dump())

    def update(self, product_id: uuid.UUID, payload: ProductUpdate) -> Product:
        product = self.get(product_id)
        return self.repo.update(product, **payload.model_dump(exclude_unset=True))

    def adjust_stock(self, product_id: uuid.UUID, quantity_change: int, expected_version: int) -> Product:
        rowcount = self.repo.adjust_stock(product_id, quantity_change, expected_version)

        if rowcount == 1:
            self.db.expire_all()
            return self.get(product_id)

        # rowcount == 0: o UPDATE não aplicou. Re-consulta pra diagnosticar
        # a causa exata -- o WHERE atômico não distingue os dois motivos.
        product = self.get(product_id)  # levanta ProductNotFoundError se não existir

        if product.version != expected_version:
            raise OptimisticLockError(
                f"Versão desatualizada: esperado {expected_version}, atual {product.version}. "
                "Outra escrita foi aplicada antes -- releia o produto e tente de novo."
            )

        if product.stock + quantity_change < 0:
            raise InsufficientStockError(
                f"Estoque insuficiente: disponível {product.stock}, solicitado {-quantity_change}."
            )

        # Não deveria chegar aqui: as duas causas acima cobrem todo rowcount==0 possível.
        raise OptimisticLockError("Ajuste de estoque falhou por motivo não identificado.")

    def delete(self, product_id: uuid.UUID) -> None:
        product = self.get(product_id)
        try:
            self.repo.delete(product)
        except IntegrityError:
            # FK sem CASCADE em order_items.product_id: o Postgres recusa o
            # delete se o produto está referenciado em algum pedido.
            self.db.rollback()
            raise ProductInUseError(
                "Produto não pode ser removido: existe em pedidos já realizados."
            )
