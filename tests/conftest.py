import uuid

import pytest

from app.core.database import SessionLocal
from app.models.product import Product


@pytest.fixture
def db_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def product_factory(db_session):
    created_ids: list[uuid.UUID] = []

    def _create(stock: int = 10, price: str = "100.00", name: str = "Produto de Teste") -> Product:
        product = Product(name=name, price=price, stock=stock, version=0)
        db_session.add(product)
        db_session.commit()
        db_session.refresh(product)
        created_ids.append(product.id)
        return product

    yield _create

    # Limpeza: apaga o que este teste criou, independente de ter passado ou falhado.
    for product_id in created_ids:
        db_session.query(Product).filter(Product.id == product_id).delete()
    db_session.commit()
