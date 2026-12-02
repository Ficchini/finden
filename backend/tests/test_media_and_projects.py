from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.modules.briefing_matching.service import (
    BriefingValidationError,
    EventProjectInput,
    EventProjectRecord,
    ProjectNotFoundOrForbiddenError,
    VendorCandidate,
    create_event_project,
    get_project_matches,
)
from app.modules.catalog.service import (
    MAX_PHOTO_BYTES,
    InvalidPhotoFormatError,
    LocalMediaStorage,
    MediaNotFoundOrForbiddenError,
    PhotoLimitExceededError,
    PhotoTooLargeError,
    VendorMediaRecord,
    VendorProfileInput,
    VendorProfileRecord,
    VendorServiceInput,
    VendorServiceRecord,
    detect_image_mime,
    remove_vendor_photo,
    save_my_vendor_profile,
    upload_vendor_photo,
)
from app.modules.identity.service import AuthenticatedUser

JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"0" * 32
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"0" * 32
WEBP_BYTES = b"RIFF\x12\x00\x00\x00WEBP" + b"0" * 32
FAKE_PDF_BYTES = b"%PDF-1.7\n1 0 obj"


class InMemoryMediaCatalogStore:
    def __init__(self, fail_media_insert: bool = False) -> None:
        self.vendors: dict[int, VendorProfileRecord] = {}
        self.media: dict[int, VendorMediaRecord] = {}
        self._next_vendor_id = 1
        self._next_media_id = 1
        self.fail_media_insert = fail_media_insert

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
        rec = VendorProfileRecord(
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
        )
        self.vendors[rec.id] = rec
        self._next_vendor_id += 1
        return rec

    def list_vendor_services(self, vendor_id: int) -> list[VendorServiceRecord]:
        return []

    def create_vendor_service(
        self, vendor_id: int, data: VendorServiceInput
    ) -> VendorServiceRecord:
        raise NotImplementedError

    def delete_vendor_service(self, vendor_id: int, service_id: int) -> bool:
        return False

    def count_vendor_media(self, vendor_id: int) -> int:
        return sum(1 for m in self.media.values() if m.vendor_id == vendor_id)

    def list_vendor_media(self, vendor_id: int) -> list[VendorMediaRecord]:
        return [m for m in self.media.values() if m.vendor_id == vendor_id]

    def create_vendor_media(
        self, vendor_id: int, object_key: str, content_type: str, is_cover: bool
    ) -> VendorMediaRecord:
        if self.fail_media_insert:
            raise RuntimeError("Falha simulada no banco")
        rec = VendorMediaRecord(
            id=self._next_media_id,
            vendor_id=vendor_id,
            object_key=object_key,
            content_type=content_type,
            sort_order=self.count_vendor_media(vendor_id),
            is_cover=is_cover,
        )
        self.media[rec.id] = rec
        self._next_media_id += 1
        return rec

    def delete_vendor_media(self, vendor_id: int, media_id: int) -> VendorMediaRecord | None:
        m = self.media.get(media_id)
        if m is None or m.vendor_id != vendor_id:
            return None
        return self.media.pop(media_id)


class InMemoryProjectStore:
    def __init__(self, candidates_by_cat: dict[str, list[VendorCandidate]]) -> None:
        self.projects: dict[int, EventProjectRecord] = {}
        self.candidates_by_cat = candidates_by_cat
        self._next_id = 1

    def create_project(self, client_id: int, data: EventProjectInput) -> EventProjectRecord:
        rec = EventProjectRecord(
            id=self._next_id,
            client_id=client_id,
            title=data.title,
            event_type=data.event_type,
            city=data.city,
            state=data.state,
            event_date=data.event_date,
            guest_count=data.guest_count,
            total_budget_cents=data.total_budget_cents,
            category_slugs=data.category_slugs,
            priorities=data.priorities,
        )
        self.projects[rec.id] = rec
        self._next_id += 1
        return rec

    def list_projects_by_client(self, client_id: int) -> list[EventProjectRecord]:
        return [p for p in self.projects.values() if p.client_id == client_id]

    def get_project_by_id(self, project_id: int) -> EventProjectRecord | None:
        return self.projects.get(project_id)

    def list_approved_vendor_candidates(self, category_slug: str) -> list[VendorCandidate]:
        return self.candidates_by_cat.get(category_slug, [])


class TestVendorPhotoUpload(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.storage = LocalMediaStorage(self.tmp.name)
        self.store = InMemoryMediaCatalogStore()
        profile = VendorProfileInput(
            company_name="Buffet Indaiatuba",
            description="",
            city="Indaiatuba",
            state="SP",
            service_cities=(),
            tags=(),
            min_guests=20,
            max_guests=200,
        )
        save_my_vendor_profile(self.store, user_id=10, data=profile)
        save_my_vendor_profile(self.store, user_id=20, data=profile)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_detects_real_magic_bytes_and_rejects_spoofed_pdf(self) -> None:
        self.assertEqual(detect_image_mime(JPEG_BYTES), "image/jpeg")
        self.assertEqual(detect_image_mime(PNG_BYTES), "image/png")
        self.assertEqual(detect_image_mime(WEBP_BYTES), "image/webp")
        self.assertIsNone(detect_image_mime(FAKE_PDF_BYTES))

        with self.assertRaises(InvalidPhotoFormatError):
            upload_vendor_photo(
                self.store, self.storage, user_id=10, raw=FAKE_PDF_BYTES, declared_content_type="image/jpeg"
            )

    def test_upload_enforces_size_limit_and_max_10_photos_and_ownership(self) -> None:
        # > 5 MB bloqueado
        with self.assertRaises(PhotoTooLargeError):
            upload_vendor_photo(
                self.store, self.storage, user_id=10, raw=JPEG_BYTES + b"x" * MAX_PHOTO_BYTES
            )

        # Sobe 10 fotos válidas; a 1ª vira capa
        first = upload_vendor_photo(self.store, self.storage, user_id=10, raw=JPEG_BYTES, declared_content_type="image/jpeg")
        self.assertTrue(first.is_cover)
        self.assertTrue((Path(self.tmp.name) / first.object_key).is_file())

        for _ in range(9):
            rec = upload_vendor_photo(self.store, self.storage, user_id=10, raw=PNG_BYTES, declared_content_type="image/png")
            self.assertFalse(rec.is_cover)

        # 11ª foto bloqueada
        with self.assertRaises(PhotoLimitExceededError):
            upload_vendor_photo(self.store, self.storage, user_id=10, raw=WEBP_BYTES, declared_content_type="image/webp")

        # Anti-IDOR: fornecedor 20 não pode remover foto do fornecedor 10
        with self.assertRaises(MediaNotFoundOrForbiddenError):
            remove_vendor_photo(self.store, self.storage, user_id=20, media_id=first.id)

        # Dono remove e arquivo físico é apagado
        remove_vendor_photo(self.store, self.storage, user_id=10, media_id=first.id)
        self.assertFalse((Path(self.tmp.name) / first.object_key).is_file())

    def test_storage_blocks_path_traversal_and_rolls_back_on_db_error(self) -> None:
        with self.assertRaises(InvalidPhotoFormatError):
            self.storage.save("../escape.jpg", JPEG_BYTES)

        self.store.fail_media_insert = True
        with self.assertRaises(RuntimeError):
            upload_vendor_photo(self.store, self.storage, user_id=10, raw=JPEG_BYTES)
        # Nenhum arquivo órfão deixado em disco
        saved_files = list(Path(self.tmp.name).rglob("*.jpg"))
        self.assertEqual(saved_files, [])


class TestBriefingProjectsAndMatches(unittest.TestCase):
    def setUp(self) -> None:
        self.candidates = {
            "espaco": [
                VendorCandidate(
                    vendor_id=1,
                    company_name="Resort Indaiatuba",
                    approval_status="approved",
                    city="Indaiatuba",
                    state="SP",
                    service_cities=("Campinas",),
                    category_slugs=("espaco",),
                    min_guests=50,
                    max_guests=250,
                    price_min_cents=1_500_000,
                    price_max_cents=2_000_000,
                    tags=("estacionamento",),
                )
            ],
            "audiovisual": [
                VendorCandidate(
                    vendor_id=2,
                    company_name="AV Campinas LED",
                    approval_status="approved",
                    city="Campinas",
                    state="SP",
                    service_cities=("Indaiatuba",),
                    category_slugs=("audiovisual",),
                    min_guests=30,
                    max_guests=300,
                    price_min_cents=1_000_000,
                    price_max_cents=1_800_000,
                    tags=("telao-led",),
                )
            ],
        }
        self.store = InMemoryProjectStore(self.candidates)
        self.client_a = AuthenticatedUser(id=100, email="rh@empresaa.com.br", role="client")
        self.client_b = AuthenticatedUser(id=200, email="rh@empresab.com.br", role="client")
        self.admin = AuthenticatedUser(id=1, email="admin@findenhub.com.br", role="admin")

    def test_create_project_and_get_matches_enforces_ownership(self) -> None:
        project = create_event_project(
            self.store,
            client_id=self.client_a.id,
            data=EventProjectInput(
                title="Convenção Anual Q4",
                event_type="Convencao",
                city="Indaiatuba",
                state="sp",
                event_date=date(2026, 12, 15),
                guest_count=150,
                total_budget_cents=5_000_000,  # R$ 50.000 -> R$ 25.000/cat
                category_slugs=("espaco", "audiovisual", "espaco"),
                priorities=("telao-led",),
            ),
        )
        self.assertEqual(project.state, "SP")
        self.assertEqual(project.category_slugs, ("espaco", "audiovisual"))

        # Contratante B não acessa matches do projeto do Contratante A (anti-IDOR)
        with self.assertRaises(ProjectNotFoundOrForbiddenError):
            get_project_matches(self.store, project.id, viewer=self.client_b)

        # Dono recebe matches por categoria com explicação
        _, matches = get_project_matches(self.store, project.id, viewer=self.client_a)
        self.assertEqual(set(matches.keys()), {"espaco", "audiovisual"})
        self.assertEqual(matches["audiovisual"][0].score, 100)
        self.assertEqual(matches["espaco"][0].vendor_id, 1)

        # Admin também pode inspecionar com filtro de categoria
        _, filtered = get_project_matches(
            self.store, project.id, viewer=self.admin, category_filter="audiovisual"
        )
        self.assertEqual(list(filtered.keys()), ["audiovisual"])

        # Filtro para categoria fora do briefing é rejeitado
        with self.assertRaises(BriefingValidationError):
            get_project_matches(
                self.store, project.id, viewer=self.client_a, category_filter="bebidas"
            )


if __name__ == "__main__":
    unittest.main()
