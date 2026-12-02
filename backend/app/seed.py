from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CORPORATE_CATEGORIES, Category


def seed_categories(db: Session) -> int:
    """Insere de forma idempotente as 8 categorias corporativas oficiais da V1."""
    existing_slugs = set(db.scalars(select(Category.slug)).all())
    created = 0
    for slug, name in CORPORATE_CATEGORIES:
        if slug not in existing_slugs:
            db.add(Category(slug=slug, name=name))
            created += 1
    if created:
        db.commit()
    return created
