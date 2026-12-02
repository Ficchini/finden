"""Módulo identity — Regras de autenticação, hash de senhas, JWT HS256 e RBAC (Ticket T-02).

Usa biblioteca padrão Python (hashlib.scrypt + hmac/sha256) seguindo o Degrau 3
da Escada de Simplicidade (zero dependências C extras para criptografia básica),
mantendo parâmetros seguros e comparação em tempo constante.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from dataclasses import dataclass
from typing import Protocol

ALLOWED_PUBLIC_ROLES: frozenset[str] = frozenset({"client", "vendor"})
ALL_ROLES: frozenset[str] = frozenset({"client", "vendor", "admin"})
SESSION_COOKIE_NAME = "findenhub_session"

# Parâmetros scrypt seguros (OWASP): N=16384, r=8, p=1, dklen=32
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MIN_PASSWORD_LEN = 8
_MAX_PASSWORD_LEN = 128
# Hash fictício válido para equalizar tempo de resposta quando o e-mail não existe (anti-timing attack).
_DUMMY_SCRYPT_HASH = (
    "scrypt$16384$8$1$AAAAAAAAAAAAAAAAAAAAAA==$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
)


class IdentityError(Exception):
    """Erro base de domínio do módulo identity."""


class InvalidEmailError(IdentityError):
    pass


class WeakPasswordError(IdentityError):
    pass


class InvalidRoleError(IdentityError):
    pass


class DuplicateEmailError(IdentityError):
    pass


class InvalidCredentialsError(IdentityError):
    pass


class InvalidTokenError(IdentityError):
    pass


class ForbiddenRoleError(IdentityError):
    pass


@dataclass(frozen=True)
class AuthenticatedUser:
    id: int
    email: str
    role: str


@dataclass(frozen=True)
class UserRecord:
    id: int
    email: str
    password_hash: str
    role: str
    is_active: bool = True


class UserStore(Protocol):
    def get_by_email(self, email: str) -> UserRecord | None: ...
    def get_by_id(self, user_id: int) -> UserRecord | None: ...
    def create_user(self, email: str, password_hash: str, role: str) -> UserRecord: ...


def normalize_email(email: str) -> str:
    normalized = email.strip().lower()
    if not normalized or len(normalized) > 255 or not _EMAIL_RE.match(normalized):
        raise InvalidEmailError("E-mail inválido.")
    return normalized


def validate_password_strength(password: str) -> None:
    if len(password) < _MIN_PASSWORD_LEN:
        raise WeakPasswordError(f"A senha deve ter ao menos {_MIN_PASSWORD_LEN} caracteres.")
    if len(password) > _MAX_PASSWORD_LEN:
        raise WeakPasswordError(f"A senha não pode exceder {_MAX_PASSWORD_LEN} caracteres.")


def is_allowed_public_role(role: str) -> bool:
    """Impede auto-promoção para 'admin' no cadastro público."""
    return role in ALLOWED_PUBLIC_ROLES


def hash_password(password: str) -> str:
    """Gera hash scrypt versionado com salt aleatório de 16 bytes."""
    validate_password_strength(password)
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    salt_b64 = base64.urlsafe_b64encode(salt).decode("ascii")
    hash_b64 = base64.urlsafe_b64encode(derived).decode("ascii")
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt_b64}${hash_b64}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifica senha em tempo constante contra hash scrypt versionado."""
    try:
        scheme, n_s, r_s, p_s, salt_b64, expected_b64 = stored_hash.split("$")
        if scheme != "scrypt":
            return False
        n, r, p = int(n_s), int(r_s), int(p_s)
        salt = base64.urlsafe_b64decode(salt_b64.encode("ascii"))
        expected = base64.urlsafe_b64decode(expected_b64.encode("ascii"))
    except (ValueError, TypeError):
        return False

    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=len(expected),
    )
    return hmac.compare_digest(derived, expected)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode((segment + padding).encode("ascii"))


def create_access_token(
    user: AuthenticatedUser,
    secret: str,
    expire_minutes: int,
    now_ts: int | None = None,
) -> str:
    """Emite JWT HS256 com claims mínimas (sub, email, role, iat, exp)."""
    if not secret or len(secret) < 16:
        raise ValueError("JWT_SECRET deve ter ao menos 16 caracteres.")
    iat = int(time.time()) if now_ts is None else now_ts
    exp = iat + (expire_minutes * 60)

    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "iat": iat,
        "exp": exp,
    }
    header_seg = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_seg = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_seg}.{payload_seg}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_seg}.{payload_seg}.{_b64url_encode(sig)}"


def decode_access_token(
    token: str,
    secret: str,
    now_ts: int | None = None,
) -> AuthenticatedUser:
    """Valida assinatura HS256, cabeçalho estrito (bloqueia alg=none) e expiração."""
    parts = token.split(".")
    if len(parts) != 3:
        raise InvalidTokenError("Token malformado.")

    header_seg, payload_seg, sig_seg = parts
    try:
        header = json.loads(_b64url_decode(header_seg))
        payload = json.loads(_b64url_decode(payload_seg))
        provided_sig = _b64url_decode(sig_seg)
    except Exception as exc:
        raise InvalidTokenError("Token inválido.") from exc

    if not isinstance(header, dict) or header.get("alg") != "HS256" or header.get("typ") != "JWT":
        raise InvalidTokenError("Algoritmo ou tipo de token não aceito.")

    signing_input = f"{header_seg}.{payload_seg}".encode("ascii")
    expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        raise InvalidTokenError("Assinatura inválida.")

    now = int(time.time()) if now_ts is None else now_ts
    exp = payload.get("exp")
    if not isinstance(exp, int) or exp <= now:
        raise InvalidTokenError("Token expirado.")

    sub = payload.get("sub")
    email = payload.get("email")
    role = payload.get("role")
    if not isinstance(sub, str) or not sub.isdigit() or not isinstance(email, str) or role not in ALL_ROLES:
        raise InvalidTokenError("Claims do token inválidas.")

    return AuthenticatedUser(id=int(sub), email=email, role=role)


def register_user(store: UserStore, email: str, password: str, role: str) -> AuthenticatedUser:
    """Registra usuário público (client ou vendor), bloqueando duplicidade e auto-promoção admin."""
    clean_email = normalize_email(email)
    if not is_allowed_public_role(role):
        raise InvalidRoleError("Papel inválido para cadastro público. Use 'client' ou 'vendor'.")
    if store.get_by_email(clean_email) is not None:
        raise DuplicateEmailError("Já existe uma conta cadastrada com este e-mail.")

    pw_hash = hash_password(password)
    created = store.create_user(email=clean_email, password_hash=pw_hash, role=role)
    return AuthenticatedUser(id=created.id, email=created.email, role=created.role)


def authenticate_user(store: UserStore, email: str, password: str) -> AuthenticatedUser:
    """Autentica usuário em tempo aproximadamente constante (anti-enumeração)."""
    try:
        clean_email = normalize_email(email)
    except InvalidEmailError as exc:
        verify_password(password, _DUMMY_SCRYPT_HASH)
        raise InvalidCredentialsError("Credenciais inválidas.") from exc

    record = store.get_by_email(clean_email)
    if record is None or not record.is_active:
        verify_password(password, _DUMMY_SCRYPT_HASH)
        raise InvalidCredentialsError("Credenciais inválidas.")
    if not verify_password(password, record.password_hash):
        raise InvalidCredentialsError("Credenciais inválidas.")
    return AuthenticatedUser(id=record.id, email=record.email, role=record.role)


def ensure_role(user: AuthenticatedUser, allowed_roles: tuple[str, ...]) -> None:
    """Garante autorização RBAC explícita."""
    if user.role not in allowed_roles:
        raise ForbiddenRoleError("Você não tem permissão para acessar este recurso.")
