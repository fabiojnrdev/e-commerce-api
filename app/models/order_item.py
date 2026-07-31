import uuid

from sqlalchemy import CheckConstraint, Column, ForeignKey, Integer, Numeric
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_items_quantity_positive"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # CASCADE: apagar o pedido apaga os itens, no nível do banco --
    # não depende do delete passar pelo ORM.
    order_id = Column(
        UUID(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Sem ondelete: produto referenciado em pedido existente não pode
    # ser apagado, só descontinuado (flag futura, fora de escopo agora).
    product_id = Column(UUID(as_uuid=True), ForeignKey("products.id"), nullable=False, index=True)
    quantity = Column(Integer, nullable=False)

    # Preço congelado no momento da compra. NUNCA referenciar Product.price
    # diretamente para exibir pedidos antigos -- o preço do produto muda,
    # o valor pago no passado não pode mudar retroativamente.
    unit_price_at_purchase = Column(Numeric(10, 2), nullable=False)

    order = relationship("Order", back_populates="items")
