import uuid
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    price: Decimal = Field(gt=0)
    stock: int = Field(default=0, ge=0)


class ProductUpdate(BaseModel):
    # Sem stock aqui de propósito -- estoque só muda via endpoint dedicado
    # com lock otimista (PATCH /products/{id}/stock, Etapa 5).
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    price: Decimal | None = Field(default=None, gt=0)


class ProductResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    price: Decimal
    stock: int
    image_url: str | None
    # Exposto para o cliente poder enviar de volta no PATCH de estoque
    # (lock otimista compara este valor com o que está no banco).
    version: int

    model_config = {"from_attributes": True}


class StockAdjustmentRequest(BaseModel):
    # Positivo = entrada (reposição), negativo = saída (venda/baixa manual).
    quantity_change: int
    expected_version: int = Field(ge=0)

    @field_validator("quantity_change")
    @classmethod
    def quantity_change_must_not_be_zero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("quantity_change não pode ser zero -- não há ajuste a fazer.")
        return value


class ProductListResponse(BaseModel):
    items: list[ProductResponse]
    total: int
    page: int
    page_size: int
