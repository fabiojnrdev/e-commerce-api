from concurrent.futures import ThreadPoolExecutor

from app.core.database import SessionLocal
from app.core.exceptions import InsufficientStockError, OptimisticLockError
from app.repositories.product_repository import ProductRepository
from app.services.product_service import ProductService


def _adjust_in_new_session(product_id, quantity_change, expected_version):
    """Cada thread precisa da sua própria Session -- SQLAlchemy Session não
    é thread-safe. Isso simula duas requisições HTTP concorrentes reais,
    cada uma com sua própria conexão de banco.
    """
    session = SessionLocal()
    try:
        repo = ProductRepository(session)
        return repo.adjust_stock(product_id, quantity_change, expected_version)
    finally:
        session.close()


def test_concurrent_purchase_of_last_units_no_overselling(product_factory):
    """Regra de negócio crítica 2 da documentação: duas requisições
    simultâneas comprando o último item não podem resultar em overselling.
    """
    product = product_factory(stock=10)

    # Ambas as threads tentam levar TODO o estoque disponível (10 unidades),
    # partindo da mesma version=0 -- é exatamente a corrida que overselling exige.
    with ThreadPoolExecutor(max_workers=2) as executor:
        future_a = executor.submit(_adjust_in_new_session, product.id, -10, 0)
        future_b = executor.submit(_adjust_in_new_session, product.id, -10, 0)
        rowcount_a = future_a.result()
        rowcount_b = future_b.result()

    # Exatamente uma das duas escritas pode ter vencido a corrida.
    successes = [rowcount_a, rowcount_b].count(1)
    failures = [rowcount_a, rowcount_b].count(0)
    assert successes == 1
    assert failures == 1

    # Confirma no banco: estoque final é 0, nunca negativo.
    verify_session = SessionLocal()
    try:
        final_product = ProductRepository(verify_session).get_by_id(product.id)
        assert final_product.stock == 0
        assert final_product.version == 1
    finally:
        verify_session.close()


def test_insufficient_stock_rejected_atomically(db_session, product_factory):
    """Regra de negócio crítica 1: não pode vender mais do que existe,
    mesmo em uma única requisição sem concorrência.
    """
    product = product_factory(stock=5)
    service = ProductService(db_session)

    try:
        service.adjust_stock(product.id, quantity_change=-10, expected_version=0)
        assert False, "deveria ter levantado InsufficientStockError"
    except InsufficientStockError:
        pass

    db_session.expire_all()
    unchanged = ProductRepository(db_session).get_by_id(product.id)
    assert unchanged.stock == 5
    assert unchanged.version == 0


def test_stale_version_rejected_even_with_enough_stock(db_session, product_factory):
    """Cliente que leu o produto há um tempo e manda a version antiga --
    mesmo havendo estoque suficiente, a escrita deve ser recusada, porque
    o cliente pode estar decidindo com base em dados (preço, etc) já obsoletos.
    """
    product = product_factory(stock=10)
    service = ProductService(db_session)

    # Uma escrita legítima primeiro, version vira 1.
    service.adjust_stock(product.id, quantity_change=-1, expected_version=0)

    # Segunda tentativa usando a version antiga (0), que já não é mais atual.
    try:
        service.adjust_stock(product.id, quantity_change=-1, expected_version=0)
        assert False, "deveria ter levantado OptimisticLockError"
    except OptimisticLockError:
        pass

    db_session.expire_all()
    current = ProductRepository(db_session).get_by_id(product.id)
    assert current.stock == 9
    assert current.version == 1
