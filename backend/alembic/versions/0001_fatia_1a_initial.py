"""Fatia 1A: schema inicial + seed das 8 categorias corporativas oficiais.

Revision ID: 0001_fatia_1a_initial
Revises:
Create Date: 2026-12-01
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_fatia_1a_initial"
down_revision = None
branch_labels = None
depends_on = None

CORPORATE_CATEGORIES = [
    {"slug": "espaco", "name": "Espaço"},
    {"slug": "gastronomia", "name": "Gastronomia"},
    {"slug": "bebidas", "name": "Bebidas"},
    {"slug": "audiovisual", "name": "Audiovisual"},
    {"slug": "decoracao", "name": "Decoração"},
    {"slug": "entretenimento", "name": "Entretenimento"},
    {"slug": "seguranca", "name": "Segurança"},
    {"slug": "logistica", "name": "Logística"},
]


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('client', 'vendor', 'admin')", name="ck_user_role"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    categories_table = op.create_table(
        "categories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(length=64), nullable=False, unique=True),
        sa.Column("name", sa.String(length=100), nullable=False),
    )
    op.bulk_insert(categories_table, CORPORATE_CATEGORIES)

    op.create_table(
        "vendors",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, unique=True),
        sa.Column("company_name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("state", sa.String(length=2), nullable=False),
        sa.Column("service_cities", sa.JSON(), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("min_guests", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("max_guests", sa.Integer(), nullable=False, server_default="300"),
        sa.Column("approval_status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "approval_status IN ('pending', 'approved', 'rejected')",
            name="ck_vendor_approval_status",
        ),
        sa.CheckConstraint("min_guests >= 1 AND max_guests >= min_guests", name="ck_vendor_guests"),
    )
    op.create_index("ix_vendors_city", "vendors", ["city"])
    op.create_index("ix_vendors_state", "vendors", ["state"])

    op.create_table(
        "vendor_services",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("vendor_id", sa.Integer(), sa.ForeignKey("vendors.id"), nullable=False),
        sa.Column("category_id", sa.Integer(), sa.ForeignKey("categories.id"), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("price_min_cents", sa.BigInteger(), nullable=True),
        sa.Column("price_max_cents", sa.BigInteger(), nullable=True),
        sa.Column("is_quote_only", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.CheckConstraint(
            "price_min_cents IS NULL OR price_max_cents IS NULL OR price_max_cents >= price_min_cents",
            name="ck_service_price_range",
        ),
    )
    op.create_index("ix_vendor_services_vendor_id", "vendor_services", ["vendor_id"])
    op.create_index("ix_vendor_services_category_id", "vendor_services", ["category_id"])

    op.create_table(
        "vendor_media",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("vendor_id", sa.Integer(), sa.ForeignKey("vendors.id"), nullable=False),
        sa.Column("object_key", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=64), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_cover", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_vendor_media_vendor_id", "vendor_media", ["vendor_id"])

    op.create_table(
        "event_projects",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("state", sa.String(length=2), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=True),
        sa.Column("guest_count", sa.Integer(), nullable=False),
        sa.Column("total_budget_cents", sa.BigInteger(), nullable=False),
        sa.Column("category_slugs", sa.JSON(), nullable=False),
        sa.Column("priorities", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("guest_count > 0", name="ck_project_guest_count"),
        sa.CheckConstraint("total_budget_cents >= 0", name="ck_project_budget"),
    )
    op.create_index("ix_event_projects_client_id", "event_projects", ["client_id"])

    op.create_table(
        "status_audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("from_status", sa.String(length=32), nullable=False),
        sa.Column("to_status", sa.String(length=32), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_status_audit_logs_entity", "status_audit_logs", ["entity_type", "entity_id"])


def downgrade() -> None:
    op.drop_table("status_audit_logs")
    op.drop_table("event_projects")
    op.drop_table("vendor_media")
    op.drop_table("vendor_services")
    op.drop_table("vendors")
    op.drop_table("categories")
    op.drop_table("users")
