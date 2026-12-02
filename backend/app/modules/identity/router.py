"""Rotas HTTP e dependências RBAC do módulo identity (Ticket T-02)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User
from app.modules.identity.service import (
    SESSION_COOKIE_NAME,
    AuthenticatedUser,
    DuplicateEmailError,
    ForbiddenRoleError,
    InvalidCredentialsError,
    InvalidEmailError,
    InvalidRoleError,
    InvalidTokenError,
    UserRecord,
    WeakPasswordError,
    authenticate_user,
    create_access_token,
    decode_access_token,
    ensure_role,
    register_user,
)

router = APIRouter()


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["client", "vendor"]


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: int
    email: str
    role: str


class SqlAlchemyUserStore:
    """Adaptador fino de persistência SQLAlchemy para o protocolo UserStore."""

    def __init__(self, db: Session) -> None:
        self._db = db

    @staticmethod
    def _to_record(user: User | None) -> UserRecord | None:
        if user is None:
            return None
        return UserRecord(
            id=user.id,
            email=user.email,
            password_hash=user.password_hash,
            role=user.role,
            is_active=user.is_active,
        )

    def get_by_email(self, email: str) -> UserRecord | None:
        user = self._db.scalar(select(User).where(User.email == email))
        return self._to_record(user)

    def get_by_id(self, user_id: int) -> UserRecord | None:
        user = self._db.get(User, user_id)
        return self._to_record(user)

    def create_user(self, email: str, password_hash: str, role: str) -> UserRecord:
        user = User(email=email, password_hash=password_hash, role=role)
        self._db.add(user)
        try:
            self._db.commit()
        except IntegrityError as exc:
            self._db.rollback()
            raise DuplicateEmailError("Já existe uma conta cadastrada com este e-mail.") from exc
        self._db.refresh(user)
        return UserRecord(
            id=user.id,
            email=user.email,
            password_hash=user.password_hash,
            role=user.role,
            is_active=user.is_active,
        )


def _set_session_cookie(response: Response, user: AuthenticatedUser) -> None:
    token = create_access_token(
        user=user,
        secret=settings.jwt_secret,
        expire_minutes=settings.jwt_expire_minutes,
    )
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.jwt_expire_minutes * 60,
        path="/",
    )


def get_current_user(
    session_token: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> AuthenticatedUser:
    if not session_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação necessária.",
        )
    try:
        token_user = decode_access_token(session_token, secret=settings.jwt_secret)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão inválida ou expirada.",
        ) from exc

    record = SqlAlchemyUserStore(db).get_by_id(token_user.id)
    if record is None or not record.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Conta inativa ou inexistente.",
        )
    return AuthenticatedUser(id=record.id, email=record.email, role=record.role)


def require_role(*allowed_roles: str) -> Callable[..., AuthenticatedUser]:
    """Dependency reutilizável para proteger rotas por papel (client, vendor, admin)."""

    def _checker(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        try:
            ensure_role(user, allowed_roles)
        except ForbiddenRoleError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        return user

    return _checker


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> UserResponse:
    store = SqlAlchemyUserStore(db)
    try:
        user = register_user(store, payload.email, payload.password, payload.role)
    except DuplicateEmailError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except (InvalidEmailError, WeakPasswordError, InvalidRoleError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    _set_session_cookie(response, user)
    return UserResponse(id=user.id, email=user.email, role=user.role)


@router.post("/login", response_model=UserResponse)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> UserResponse:
    store = SqlAlchemyUserStore(db)
    try:
        user = authenticate_user(store, payload.email, payload.password)
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    _set_session_cookie(response, user)
    return UserResponse(id=user.id, email=user.email, role=user.role)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )


@router.get("/me", response_model=UserResponse)
def me(user: AuthenticatedUser = Depends(get_current_user)) -> UserResponse:
    return UserResponse(id=user.id, email=user.email, role=user.role)
