from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import (
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    RefreshTokenExpiredError,
    UserAlreadyExistsError,
)
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.user import User
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.user_repository import UserRepository


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.user_repo = UserRepository(db)
        self.refresh_repo = RefreshTokenRepository(db)

    def register(self, email: str, password: str) -> User:
        if self.user_repo.get_by_email(email):
            raise UserAlreadyExistsError(f"Usuário com email {email} já existe.")
        return self.user_repo.create(email=email, hashed_password=hash_password(password))

    def login(self, email: str, password: str) -> tuple[str, str]:
        user = self.user_repo.get_by_email(email)
        if not user or not verify_password(password, user.hashed_password):
            raise InvalidCredentialsError("Email ou senha inválidos.")
        return self._issue_token_pair(user)

    def refresh(self, raw_refresh_token: str) -> tuple[str, str]:
        token_hash = hash_refresh_token(raw_refresh_token)
        stored = self.refresh_repo.get_by_hash(token_hash)

        if not stored:
            raise InvalidRefreshTokenError("Refresh token inválido.")
        if stored.revoked:
            raise InvalidRefreshTokenError("Refresh token já foi revogado.")
        if stored.expires_at <= datetime.now(timezone.utc):
            raise RefreshTokenExpiredError("Refresh token expirado.")

        # Rotação: o token usado é sempre revogado, mesmo em caso de sucesso.
        # Reuso do mesmo refresh token duas vezes é sinal de token roubado.
        self.refresh_repo.revoke(stored)

        user = self.user_repo.get_by_id(stored.user_id)
        return self._issue_token_pair(user)

    def logout(self, raw_refresh_token: str) -> None:
        token_hash = hash_refresh_token(raw_refresh_token)
        stored = self.refresh_repo.get_by_hash(token_hash)
        if stored and not stored.revoked:
            self.refresh_repo.revoke(stored)

    def _issue_token_pair(self, user: User) -> tuple[str, str]:
        access_token = create_access_token(user_id=str(user.id), role=user.role.value)

        raw_refresh_token = generate_refresh_token()
        expires_at = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)
        self.refresh_repo.create(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_refresh_token),
            expires_at=expires_at,
        )

        return access_token, raw_refresh_token
