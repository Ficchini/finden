"""Rotas HTTP do módulo admin — Fila de aprovação de fornecedores (1 tela na V1, Ticket T-05)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import StatusAuditLog, Vendor
from app.modules.admin.service import (
    AdminValidationError,
    AdminVendorNotFoundError,
    AuditLogEntry,
    decide_vendor_approval,
    list_vendors_queue,
)
from app.modules.catalog.router import VendorProfileResponse, _to_profile_response
from app.modules.catalog.service import VendorProfileRecord
from app.modules.identity.router import require_role
from app.modules.identity.service import AuthenticatedUser

router = APIRouter()


class ApprovalDecisionPayload(BaseModel):
    status: Literal["approved", "rejected"]
    rejection_reason: str | None = Field(default=None, max_length=1000)


class SqlAlchemyAdminVendorStore:
    def __init__(self, db: Session) -> None:
        self._db = db

    @staticmethod
    def _to_record(vendor: Vendor | None) -> VendorProfileRecord | None:
        if vendor is None:
            return None
        return VendorProfileRecord(
            id=vendor.id,
            user_id=vendor.user_id,
            company_name=vendor.company_name,
            description=vendor.description,
            city=vendor.city,
            state=vendor.state,
            service_cities=tuple(vendor.service_cities or ()),
            tags=tuple(vendor.tags or ()),
            min_guests=vendor.min_guests,
            max_guests=vendor.max_guests,
            approval_status=vendor.approval_status,
            rejection_reason=vendor.rejection_reason,
        )

    def list_vendors_by_status(self, approval_status: str) -> list[VendorProfileRecord]:
        rows = self._db.scalars(
            select(Vendor)
            .where(Vendor.approval_status == approval_status)
            .order_by(Vendor.created_at.asc())
        ).all()
        return [rec for row in rows if (rec := self._to_record(row)) is not None]

    def get_vendor_by_id(self, vendor_id: int) -> VendorProfileRecord | None:
        return self._to_record(self._db.get(Vendor, vendor_id))

    def apply_approval_decision(
        self,
        vendor_id: int,
        new_status: str,
        rejection_reason: str | None,
        audit_entry: AuditLogEntry | None,
    ) -> VendorProfileRecord:
        vendor = self._db.get(Vendor, vendor_id)
        if vendor is None:
            raise AdminVendorNotFoundError("Fornecedor não encontrado.")

        vendor.approval_status = new_status
        vendor.rejection_reason = rejection_reason
        if audit_entry is not None:
            self._db.add(
                StatusAuditLog(
                    entity_type=audit_entry.entity_type,
                    entity_id=audit_entry.entity_id,
                    actor_id=audit_entry.actor_id,
                    from_status=audit_entry.from_status,
                    to_status=audit_entry.to_status,
                    note=audit_entry.note,
                )
            )
        # Atualiza fornecedor e grava status_audit_logs atomicamente na mesma transação.
        self._db.commit()
        self._db.refresh(vendor)
        rec = self._to_record(vendor)
        assert rec is not None
        return rec


@router.get("/vendors", response_model=list[VendorProfileResponse])
def list_vendors_for_moderation(
    status_filter: str = Query(default="pending", alias="status"),
    _admin: AuthenticatedUser = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[VendorProfileResponse]:
    store = SqlAlchemyAdminVendorStore(db)
    try:
        vendors = list_vendors_queue(store, status_filter=status_filter)
    except AdminValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return [_to_profile_response(v) for v in vendors]


@router.patch("/vendors/{vendor_id}/approval", response_model=VendorProfileResponse)
def patch_vendor_approval(
    vendor_id: int,
    payload: ApprovalDecisionPayload,
    admin: AuthenticatedUser = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> VendorProfileResponse:
    store = SqlAlchemyAdminVendorStore(db)
    try:
        updated = decide_vendor_approval(
            store=store,
            vendor_id=vendor_id,
            admin_user_id=admin.id,
            new_status=payload.status,
            rejection_reason=payload.rejection_reason,
        )
    except AdminVendorNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except AdminValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return _to_profile_response(updated)
