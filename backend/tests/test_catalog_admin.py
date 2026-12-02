from __future__ import annotations

import sys
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.modules.admin.service import (
    AdminValidationError,
    AdminVendorNotFoundError,
    AuditLogEntry,
    decide_vendor_approval,
    list_vendors_queue,
)
from app.modules.catalog.service import (
    ServiceNotFoundOrForbiddenError,
    ValidationCatalogError,
    VendorNotFoundError,
    VendorProfileInput,
    VendorProfileRecord,
    VendorServiceInput,
    VendorServiceRecord,
    add_service_to_my_vendor,
    get_public_vendor_showcase,
    remove_service_from_my_vendor,
    save_my_vendor_profile,
)
from app.modules.identity.service import AuthenticatedUser


class InMemoryMarketplaceStore:
    """Implementa CatalogStore e AdminVendorStore em memória para testes unitários."""

    def __init__(self) -> None:
        self.vendors: dict[int, VendorProfileRecord] = {}
        self.services: dict[int, VendorServiceRecord] = {}
        self.audit_logs: list[AuditLogEntry] = []
        self._next_vendor_id = 1
        self._next_service_id = 1

    # CatalogStore
    def get_vendor_by_user_id(self, user_id: int) -> VendorProfileRecord | None:
        for v in self.vendors.values():
            if v.user_id == user_id:
                return v
        return None

    def get_vendor_by_id(self, vendor_id: int) -> VendorProfileRecord | None:
        return self.vendors.get(vendor_id)

    def upsert_vendor_profile(
        self, user_id: int, data: VendorProfileInput
    ) -> VendorProfileRecord:
        existing = self.get_vendor_by_user_id(user_id)
        if existing is None:
            record = VendorProfileRecord(
                id=self._next_vendor_id,
                user_id=user_id,
                company_name=data.company_name,
                description=data.description,
                city=data.city,
                state=data.state,
                service_cities=data.service_cities,
                tags=data.tags,
                min_guests=data.min_guests,
                max_guests=data.max_guests,
                approval_status="pending",
                rejection_reason=None,
            )
            self.vendors[record.id] = record
            self._next_vendor_id += 1
            return record

        requeue = existing.approval_status == "rejected"
        updated = VendorProfileRecord(
            id=existing.id,
            user_id=existing.user_id,
            company_name=data.company_name,
            description=data.description,
            city=data.city,
            state=data.state,
            service_cities=data.service_cities,
            tags=data.tags,
            min_guests=data.min_guests,
            max_guests=data.max_guests,
            approval_status="pending" if requeue else existing.approval_status,
            rejection_reason=None if requeue else existing.rejection_reason,
        )
        self.vendors[updated.id] = updated
        return updated

    def list_vendor_services(self, vendor_id: int) -> list[VendorServiceRecord]:
        return [s for s in self.services.values() if s.vendor_id == vendor_id]

    def create_vendor_service(
        self, vendor_id: int, data: VendorServiceInput
    ) -> VendorServiceRecord:
        svc = VendorServiceRecord(
            id=self._next_service_id,
            vendor_id=vendor_id,
            category_slug=data.category_slug,
            title=data.title,
            description=data.description,
            price_min_cents=data.price_min_cents,
            price_max_cents=data.price_max_cents,
            is_quote_only=data.is_quote_only,
        )
        self.services[svc.id] = svc
        self._next_service_id += 1
        return svc

    def delete_vendor_service(self, vendor_id: int, service_id: int) -> bool:
        svc = self.services.get(service_id)
        if svc is None or svc.vendor_id != vendor_id:
            return False
        del self.services[service_id]
        return True

    # AdminVendorStore
    def list_vendors_by_status(self, approval_status: str) -> list[VendorProfileRecord]:
        return [v for v in self.vendors.values() if v.approval_status == approval_status]

    def apply_approval_decision(
        self,
        vendor_id: int,
        new_status: str,
        rejection_reason: str | None,
        audit_entry: AuditLogEntry | None,
    ) -> VendorProfileRecord:
        existing = self.vendors[vendor_id]
        updated = VendorProfileRecord(
            id=existing.id,
            user_id=existing.user_id,
            company_name=existing.company_name,
            description=existing.description,
            city=existing.city,
            state=existing.state,
            service_cities=existing.service_cities,
            tags=existing.tags,
            min_guests=existing.min_guests,
            max_guests=existing.max_guests,
            approval_status=new_status,
            rejection_reason=rejection_reason,
        )
        self.vendors[vendor_id] = updated
        if audit_entry is not None:
            self.audit_logs.append(audit_entry)
        return updated


class TestCatalogAndAdmin(unittest.TestCase):
    def setUp(self) -> None:
        self.store = InMemoryMarketplaceStore()
        self.sample_profile = VendorProfileInput(
            company_name="  Espaço Indaiá Corporativo  ",
            description="Salão modular para convenções.",
            city="Indaiatuba",
            state="sp",
            service_cities=("Campinas", "campinas", "Salto"),
            tags=("telao-led", "estacionamento"),
            min_guests=30,
            max_guests=250,
        )

    def test_new_vendor_starts_pending_and_normalizes_fields(self) -> None:
        vendor = save_my_vendor_profile(self.store, user_id=10, data=self.sample_profile)
        self.assertEqual(vendor.approval_status, "pending")
        self.assertEqual(vendor.company_name, "Espaço Indaiá Corporativo")
        self.assertEqual(vendor.state, "SP")
        self.assertEqual(vendor.service_cities, ("Campinas", "Salto"))

    def test_profile_and_service_validations(self) -> None:
        with self.assertRaises(ValidationCatalogError):
            save_my_vendor_profile(
                self.store,
                user_id=10,
                data=VendorProfileInput(
                    company_name="AV",
                    description="",
                    city="Indaiatuba",
                    state="SP",
                    service_cities=(),
                    tags=(),
                    min_guests=200,
                    max_guests=50,
                ),
            )

        save_my_vendor_profile(self.store, user_id=10, data=self.sample_profile)

        # Categoria fora das 8 oficiais
        with self.assertRaises(ValidationCatalogError):
            add_service_to_my_vendor(
                self.store,
                user_id=10,
                data=VendorServiceInput(
                    category_slug="casamentos",
                    title="Cerimonial",
                    description="",
                    price_min_cents=100_000,
                    price_max_cents=200_000,
                    is_quote_only=False,
                ),
            )

        # price_max < price_min
        with self.assertRaises(ValidationCatalogError):
            add_service_to_my_vendor(
                self.store,
                user_id=10,
                data=VendorServiceInput(
                    category_slug="espaco",
                    title="Auditório",
                    description="",
                    price_min_cents=500_000,
                    price_max_cents=200_000,
                    is_quote_only=False,
                ),
            )

        # Sob consulta limpa preços automaticamente
        svc = add_service_to_my_vendor(
            self.store,
            user_id=10,
            data=VendorServiceInput(
                category_slug="espaco",
                title="Pacote Convenção Dia Inteiro",
                description="Inclui coffee break.",
                price_min_cents=999_999,
                price_max_cents=None,
                is_quote_only=True,
            ),
        )
        self.assertTrue(svc.is_quote_only)
        self.assertIsNone(svc.price_min_cents)

    def test_service_deletion_enforces_ownership_anti_idor(self) -> None:
        save_my_vendor_profile(self.store, user_id=10, data=self.sample_profile)
        save_my_vendor_profile(self.store, user_id=20, data=self.sample_profile)

        svc = add_service_to_my_vendor(
            self.store,
            user_id=10,
            data=VendorServiceInput(
                category_slug="gastronomia",
                title="Coffee Break Premium",
                description="",
                price_min_cents=450_000,
                price_max_cents=600_000,
                is_quote_only=False,
            ),
        )

        # Fornecedor 20 tenta deletar serviço do Fornecedor 10 -> bloqueado
        with self.assertRaises(ServiceNotFoundOrForbiddenError):
            remove_service_from_my_vendor(self.store, user_id=20, service_id=svc.id)

        # Dono (10) consegue deletar normalmente
        remove_service_from_my_vendor(self.store, user_id=10, service_id=svc.id)
        self.assertEqual(self.store.list_vendor_services(vendor_id=1), [])

    def test_public_showcase_hides_pending_vendor_until_admin_approves(self) -> None:
        vendor = save_my_vendor_profile(self.store, user_id=10, data=self.sample_profile)
        client = AuthenticatedUser(id=99, email="rh@empresa.com.br", role="client")
        owner = AuthenticatedUser(id=10, email="dono@espaco.com.br", role="vendor")
        admin = AuthenticatedUser(id=1, email="admin@findenhub.com.br", role="admin")

        # Visitante anônimo e contratante recebem 404 enquanto pending
        with self.assertRaises(VendorNotFoundError):
            get_public_vendor_showcase(self.store, vendor.id, viewer=None)
        with self.assertRaises(VendorNotFoundError):
            get_public_vendor_showcase(self.store, vendor.id, viewer=client)

        # Dono e Admin conseguem visualizar
        v_owner, _ = get_public_vendor_showcase(self.store, vendor.id, viewer=owner)
        v_admin, _ = get_public_vendor_showcase(self.store, vendor.id, viewer=admin)
        self.assertEqual(v_owner.id, vendor.id)
        self.assertEqual(v_admin.id, vendor.id)

        # Admin lista fila pending, reprova sem motivo -> erro, reprova com motivo -> loga, depois aprova -> limpa motivo e fica público
        pending_queue = list_vendors_queue(self.store, "pending")
        self.assertEqual([v.id for v in pending_queue], [vendor.id])

        with self.assertRaises(AdminValidationError):
            decide_vendor_approval(self.store, vendor.id, admin.id, "rejected", "   ")

        rejected = decide_vendor_approval(
            self.store, vendor.id, admin.id, "rejected", "Faltam fotos do espaço"
        )
        self.assertEqual(rejected.approval_status, "rejected")
        self.assertEqual(rejected.rejection_reason, "Faltam fotos do espaço")

        # Ao corrigir o perfil após reprovação, fornecedor volta automaticamente para a fila pending
        resubmitted = save_my_vendor_profile(self.store, user_id=10, data=self.sample_profile)
        self.assertEqual(resubmitted.approval_status, "pending")
        self.assertIsNone(resubmitted.rejection_reason)

        approved = decide_vendor_approval(self.store, vendor.id, admin.id, "approved")
        self.assertEqual(approved.approval_status, "approved")
        self.assertIsNone(approved.rejection_reason)

        # Idempotência: aprovar novamente não duplica audit log
        decide_vendor_approval(self.store, vendor.id, admin.id, "approved")
        self.assertEqual(len(self.store.audit_logs), 2)
        self.assertEqual(self.store.audit_logs[0].to_status, "rejected")
        self.assertEqual(self.store.audit_logs[1].to_status, "approved")

        # Agora público para visitantes e contratantes!
        v_public, _ = get_public_vendor_showcase(self.store, vendor.id, viewer=client)
        self.assertEqual(v_public.approval_status, "approved")

    def test_admin_rejects_invalid_filter_and_unknown_vendor(self) -> None:
        with self.assertRaises(AdminValidationError):
            list_vendors_queue(self.store, "qualquer")
        with self.assertRaises(AdminVendorNotFoundError):
            decide_vendor_approval(self.store, vendor_id=999, admin_user_id=1, new_status="approved")


if __name__ == "__main__":
    unittest.main()
