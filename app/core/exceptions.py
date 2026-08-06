class DomainError(Exception):
    """Base para erros de regra de negócio, sem acoplamento a HTTP."""


class UserAlreadyExistsError(DomainError):
    pass


class InvalidCredentialsError(DomainError):
    pass


class InvalidRefreshTokenError(DomainError):
    pass


class RefreshTokenExpiredError(DomainError):
    pass


class ProductNotFoundError(DomainError):
    pass


class ProductInUseError(DomainError):
    """Levantada ao tentar apagar produto referenciado em pedidos existentes."""


class OptimisticLockError(DomainError):
    """Versão enviada não bate com a versão atual -- outra escrita venceu a corrida."""


class InsufficientStockError(DomainError):
    pass
class OrderNotFoundError(DomainError):
    pass

class InvalidOrderStatusTransitionError(DomainError):
    pass
