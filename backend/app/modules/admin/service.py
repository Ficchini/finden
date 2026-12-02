"""Módulo admin — Fila de aprovação de fornecedores e trilha de auditoria (Ticket T-05)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.modules.catalog.service import VendorProfileRecord

VALID_APPROVAL_FILTERS: frozenset[str] = frozenset({"pending", "approved", "rejected"})


class AdminError(Exception):
    """Erro base de domínio do módulo admin."""


class AdminValidationError(AdminError):
    pass


class AdminVendorNotFoundError(AdminError):
    pass


@dataclass(frozen=True)
class AuditLogEntry:
    entity_type: str
    entity_id: int
    actor_id: int
    from_status: str
    to_status: str
    note: str | None


class AdminVendorStore(Protocol):
    def list_vendors_by_status(self, approval_status: str) -> list[VendorProfileRecord]: ...
    def get_vendor_by_id(self, vendor_id: int) -> VendorProfileRecord | None: ...
    def apply_approval_decision(
        self,
        vendor_id: int,
        new_status: str,
        rejection_reason: str | None,
        audit_entry: AuditLogEntry | None,
    ) -> VendorProfileRecord: ...


def validate_approval_decision(status: str, rejection_reason: str | None) -> str | None:
    """Garante decisão válida e motivo obrigatório em caso de reprovação (Ticket T-05)."""
    if status not in {"approved", "rejected"}:
        raise ValueError("Status deve ser 'approved' ou 'rejected'.")
    if status == "rejected":
        if not (rejection_reason and rejection_reason.strip()):
            raise ValueError("Motivo da reprovação é obrigatório.")
        return rejection_reason.strip()
    return None


def list_vendors_queue(store: AdminVendorStore, status_filter: str = "pending") -> list[VendorProfileRecord]:
    clean_status = status_filter.strip().lower()
    if clean_status not in VALID_APPROVAL_FILTERS:
        raise AdminValidationError("Filtro inválido. Use 'pending', 'approved' ou 'rejected'.")
    return store.list_vendors_by_status(clean_status)


def decide_vendor_approval(
    store: AdminVendorStore,
    vendor_id: int,
    admin_user_id: int,
    new_status: str,
    rejection_reason: str | None = None,
) -> VendorProfileRecord:
    """Aprova ou reprova fornecedor registrando transição em status_audit_logs."""
    try:
        clean_reason = validate_approval_decision(new_status, rejection_reason)
    except ValueError as exc:
        raise AdminValidationError(str(exc)) from exc

    vendor = store.get_vendor_by_id(vendor_id)
    if vendor is None:
        raise AdminVendorNotFoundError("Fornecedor não encontrado.")

    # Se já estiver no mesmo status e mesmo motivo, operação idempotente sem duplicar log.
    if vendor.approval_status == new_status and vendor.rejection_reason == clean_reason:
        return vendor

    audit_entry = AuditLogEntry(
        entity_type="vendor",
        entity_id=vendor.id,
        actor_id=admin_user_id,
        from_status=vendor.approval_status,
        to_status=new_status,
        note=clean_reason,
    )
    return store.apply_approval_decision(
        vendor_id=vendor.id,
        new_status=new_status,
        rejection_reason=clean_reason,
        audit_entry=audit_entry,
    )
