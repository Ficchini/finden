from __future__ import annotations

import base64
import json
import sys
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.modules.identity.service import (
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
    hash_password,
    register_user,
    verify_password,
)


class InMemoryUserStore:
    def __init__(self) -> None:
        self._users: dict[int, UserRecord] = {}
        self._next_id = 1

    def get_by_email(self, email: str) -> UserRecord | None:
        for user in self._users.values():
            if user.email == email:
                return user
        return None

    def get_by_id(self, user_id: int) -> UserRecord | None:
        return self._users.get(user_id)

    def create_user(self, email: str, password_hash: str, role: str) -> UserRecord:
        record = UserRecord(
            id=self._next_id,
            email=email,
            password_hash=password_hash,
            role=role,
            is_active=True,
        )
        self._users[self._next_id] = record
        self._next_id += 1
        return record

    def deactivate(self, user_id: int) -> None:
        u = self._users[user_id]
        self._users[user_id] = UserRecord(
            id=u.id,
            email=u.email,
            password_hash=u.password_hash,
            role=u.role,
            is_active=False,
        )


class TestIdentitySecurity(unittest.TestCase):
    def setUp(self) -> None:
        self.store = InMemoryUserStore()
        self.secret = "findenhub-test-secret-key-32-chars!"

    def test_register_normalizes_email_and_blocks_duplicate_case_insensitive(self) -> None:
        user = register_user(self.store, "  RH@Empresa.COM.BR ", "SenhaForte123", "client")
        self.assertEqual(user.email, "rh@empresa.com.br")
        self.assertEqual(user.role, "client")

        with self.assertRaises(DuplicateEmailError):
            register_user(self.store, "rh@empresa.com.br", "OutraSenha123", "vendor")

    def test_register_blocks_admin_self_promotion_and_weak_password(self) -> None:
        with self.assertRaises(InvalidRoleError):
            register_user(self.store, "hacker@empresa.com", "SenhaForte123", "admin")

        with self.assertRaises(WeakPasswordError):
            register_user(self.store, "curta@empresa.com", "1234567", "client")

        with self.assertRaises(InvalidEmailError):
            register_user(self.store, "email-invalido", "SenhaForte123", "client")

    def test_scrypt_password_hashing_uses_unique_salts_and_verifies(self) -> None:
        h1 = hash_password("MinhaSenhaSegura99")
        h2 = hash_password("MinhaSenhaSegura99")
        self.assertNotEqual(h1, h2)
        self.assertTrue(h1.startswith("scrypt$"))
        self.assertTrue(verify_password("MinhaSenhaSegura99", h1))
        self.assertFalse(verify_password("SenhaErrada99", h1))
        self.assertFalse(verify_password("MinhaSenhaSegura99", "hash-corrompido"))

    def test_login_succeeds_and_rejects_wrong_password_or_inactive_user(self) -> None:
        created = register_user(self.store, "buffet@indaiatuba.com.br", "Buffet2026!", "vendor")
        authed = authenticate_user(self.store, "BUFFET@indaiatuba.com.br", "Buffet2026!")
        self.assertEqual(authed, created)

        with self.assertRaises(InvalidCredentialsError):
            authenticate_user(self.store, "buffet@indaiatuba.com.br", "Errada!")

        with self.assertRaises(InvalidCredentialsError):
            authenticate_user(self.store, "naoexiste@indaiatuba.com.br", "Buffet2026!")

        self.store.deactivate(created.id)
        with self.assertRaises(InvalidCredentialsError):
            authenticate_user(self.store, "buffet@indaiatuba.com.br", "Buffet2026!")

    def test_jwt_roundtrip_expiry_tampering_and_alg_none_attack(self) -> None:
        user = AuthenticatedUser(id=42, email="comprador@campinas.com.br", role="client")
        token = create_access_token(user, secret=self.secret, expire_minutes=60, now_ts=1_700_000_000)

        decoded = decode_access_token(token, secret=self.secret, now_ts=1_700_000_100)
        self.assertEqual(decoded, user)

        # Expirado
        with self.assertRaises(InvalidTokenError):
            decode_access_token(token, secret=self.secret, now_ts=1_700_003_600)

        # Assinatura com segredo errado
        with self.assertRaises(InvalidTokenError):
            decode_access_token(token, secret="outro-segredo-qualquer-12345", now_ts=1_700_000_100)

        # Payload adulterado (tentativa de elevar role para admin)
        h_seg, p_seg, s_seg = token.split(".")
        tampered_payload = base64.urlsafe_b64encode(
            json.dumps({"sub": "42", "email": user.email, "role": "admin", "iat": 1_700_000_000, "exp": 1_700_003_600}).encode()
        ).rstrip(b"=").decode("ascii")
        with self.assertRaises(InvalidTokenError):
            decode_access_token(f"{h_seg}.{tampered_payload}.{s_seg}", secret=self.secret, now_ts=1_700_000_100)

        # Ataque clássico alg=none
        none_header = base64.urlsafe_b64encode(
            json.dumps({"alg": "none", "typ": "JWT"}).encode()
        ).rstrip(b"=").decode("ascii")
        with self.assertRaises(InvalidTokenError):
            decode_access_token(f"{none_header}.{p_seg}.", secret=self.secret, now_ts=1_700_000_100)

    def test_rbac_ensure_role(self) -> None:
        client = AuthenticatedUser(id=1, email="c@e.com", role="client")
        admin = AuthenticatedUser(id=2, email="a@e.com", role="admin")

        ensure_role(client, ("client", "admin"))
        ensure_role(admin, ("admin",))
        with self.assertRaises(ForbiddenRoleError):
            ensure_role(client, ("admin",))


if __name__ == "__main__":
    unittest.main()
