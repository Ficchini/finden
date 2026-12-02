"""CLI operacional enxuto para bootstrap local e criação segura do 1º Admin.

Uso:
    python -m app.cli init-db
    python -m app.cli create-admin --email admin@findenhub.com.br --password <senha>
"""

from __future__ import annotations

import argparse
import getpass
import sys

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import User
from app.modules.identity.service import hash_password, normalize_email
from app.seed import seed_categories


def cmd_init_db() -> int:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        inserted = seed_categories(db)
    print(f"[OK] Banco inicializado. Categorias inseridas: {inserted}.")
    return 0


def cmd_create_admin(email: str, password: str | None) -> int:
    clean_email = normalize_email(email)
    secret_pw = password if password is not None else getpass.getpass("Senha do Admin (>= 8 chars): ")
    pw_hash = hash_password(secret_pw)

    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == clean_email))
        if existing is not None:
            print(f"[ERRO] Já existe usuário com e-mail {clean_email}.", file=sys.stderr)
            return 1
        admin = User(email=clean_email, password_hash=pw_hash, role="admin", is_active=True)
        db.add(admin)
        db.commit()
        db.refresh(admin)
        print(f"[OK] Admin criado: id={admin.id}, email={admin.email}.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="CLI operacional do FINDENHUB")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Cria tabelas (dev) e executa seed das 8 categorias.")

    p_admin = sub.add_parser("create-admin", help="Cria uma conta administrativa segura.")
    p_admin.add_argument("--email", required=True)
    p_admin.add_argument("--password", default=None, help="Opcional; se omitido, solicita com getpass.")

    args = parser.parse_args()
    if args.command == "init-db":
        return cmd_init_db()
    if args.command == "create-admin":
        return cmd_create_admin(args.email, args.password)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
