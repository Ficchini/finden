"""Módulo catalog — Perfil comercial, serviços e validações de mídia do fornecedor (T-03 / T-04)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.modules.identity.service import AuthenticatedUser

ALLOWED_IMAGE_MIME_TYPES: frozenset[str] = frozenset(
    {"image/jpeg", "image/png", "image/webp"}
)
_MIME_TO_EXT: dict[str, str] = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}
MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_PHOTOS_PER_VENDOR = 10
VALID_CATEGORY_SLUGS: frozenset[str] = frozenset(
    {
        "espaco",
        "gastronomia",
        "bebidas",
        "audiovisual",
        "decoracao",
        "entretenimento",
        "seguranca",
        "logistica",
    }
)


class CatalogError(Exception):
    """Erro base de domínio do módulo catalog."""


class ValidationCatalogError(CatalogError):
    pass


class VendorNotFoundError(CatalogError):
    pass


class ServiceNotFoundOrForbiddenError(CatalogError):
    pass


class InvalidPhotoFormatError(CatalogError):
    pass


class PhotoTooLargeError(CatalogError):
    pass


class PhotoLimitExceededError(CatalogError):
    pass


class MediaNotFoundOrForbiddenError(CatalogError):
    pass


@dataclass(frozen=True)
class VendorMediaRecord:
    id: int
    vendor_id: int
    object_key: str
    content_type: str
    sort_order: int
    is_cover: bool


@dataclass(frozen=True)
class VendorProfileInput:
    company_name: str
    description: str
    city: str
    state: str
    service_cities: tuple[str, ...]
    tags: tuple[str, ...]
    min_guests: int
    max_guests: int


@dataclass(frozen=True)
class VendorProfileRecord:
    id: int
    user_id: int
    company_name: str
    description: str
    city: str
    state: str
    service_cities: tuple[str, ...]
    tags: tuple[str, ...]
    min_guests: int
    max_guests: int
    approval_status: str
    rejection_reason: str | None = None


@dataclass(frozen=True)
class VendorServiceInput:
    category_slug: str
    title: str
    description: str
    price_min_cents: int | None
    price_max_cents: int | None
    is_quote_only: bool


@dataclass(frozen=True)
class VendorServiceRecord:
    id: int
    vendor_id: int
    category_slug: str
    title: str
    description: str
    price_min_cents: int | None
    price_max_cents: int | None
    is_quote_only: bool


class CatalogStore(Protocol):
    def get_vendor_by_user_id(self, user_id: int) -> VendorProfileRecord | None: ...
    def get_vendor_by_id(self, vendor_id: int) -> VendorProfileRecord | None: ...
    def upsert_vendor_profile(
        self, user_id: int, data: VendorProfileInput
    ) -> VendorProfileRecord: ...
    def list_vendor_services(self, vendor_id: int) -> list[VendorServiceRecord]: ...
    def create_vendor_service(
        self, vendor_id: int, data: VendorServiceInput
    ) -> VendorServiceRecord: ...
    def delete_vendor_service(self, vendor_id: int, service_id: int) -> bool: ...
    def count_vendor_media(self, vendor_id: int) -> int: ...
    def list_vendor_media(self, vendor_id: int) -> list[VendorMediaRecord]: ...
    def create_vendor_media(
        self, vendor_id: int, object_key: str, content_type: str, is_cover: bool
    ) -> VendorMediaRecord: ...
    def delete_vendor_media(self, vendor_id: int, media_id: int) -> VendorMediaRecord | None: ...


class MediaStorage(Protocol):
    def save(self, object_key: str, data: bytes) -> None: ...
    def delete(self, object_key: str) -> None: ...


class LocalMediaStorage:
    """Storage local para desenvolvimento com proteção contra Path Traversal."""

    def __init__(self, base_dir: str | Path) -> None:
        self._base = Path(base_dir).resolve()

    def _safe_path(self, object_key: str) -> Path:
        target = (self._base / object_key).resolve()
        if not target.is_relative_to(self._base):
            raise InvalidPhotoFormatError("Chave de objeto inválida.")
        return target

    def save(self, object_key: str, data: bytes) -> None:
        target = self._safe_path(object_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def delete(self, object_key: str) -> None:
        target = self._safe_path(object_key)
        if target.is_file():
            target.unlink()


def detect_image_mime(raw: bytes) -> str | None:
    """Detecta tipo real de imagem pelos magic bytes (não confia só no header HTTP)."""
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return None


def validate_photo_upload(content_type: str, size_bytes: int, current_count: int) -> None:
    """Regras básicas de validação do upload de fotos (Ticket T-04)."""
    if content_type not in ALLOWED_IMAGE_MIME_TYPES:
        raise ValueError("Formato de imagem não suportado. Use JPEG, PNG ou WebP.")
    if size_bytes <= 0 or size_bytes > MAX_PHOTO_BYTES:
        raise ValueError("Arquivo deve ter entre 1 byte e 5 MB.")
    if current_count >= MAX_PHOTOS_PER_VENDOR:
        raise ValueError("Limite máximo de 10 fotos por fornecedor atingido.")


def upload_vendor_photo(
    store: CatalogStore,
    storage: MediaStorage,
    user_id: int,
    raw: bytes,
    declared_content_type: str | None = None,
) -> VendorMediaRecord:
    """Valida magic bytes, tamanho (<= 5 MB), limite (10 fotos) e grava mídia com UUID seguro."""
    vendor = store.get_vendor_by_user_id(user_id)
    if vendor is None:
        raise VendorNotFoundError("Cadastre o perfil da empresa antes de enviar fotos.")

    size = len(raw)
    if size == 0:
        raise InvalidPhotoFormatError("Arquivo vazio.")
    if size > MAX_PHOTO_BYTES:
        raise PhotoTooLargeError("Arquivo excede o limite de 5 MB.")

    current_count = store.count_vendor_media(vendor.id)
    if current_count >= MAX_PHOTOS_PER_VENDOR:
        raise PhotoLimitExceededError("Limite máximo de 10 fotos por fornecedor atingido.")

    detected_mime = detect_image_mime(raw)
    if detected_mime is None or detected_mime not in ALLOWED_IMAGE_MIME_TYPES:
        raise InvalidPhotoFormatError("Conteúdo inválido. Envie uma imagem JPEG, PNG ou WebP real.")
    if declared_content_type and declared_content_type != detected_mime:
        raise InvalidPhotoFormatError("Tipo declarado diverge do conteúdo real do arquivo.")

    ext = _MIME_TO_EXT[detected_mime]
    object_key = f"vendors/{vendor.id}/{uuid.uuid4().hex}.{ext}"
    storage.save(object_key, raw)
    try:
        return store.create_vendor_media(
            vendor_id=vendor.id,
            object_key=object_key,
            content_type=detected_mime,
            is_cover=(current_count == 0),
        )
    except Exception:
        storage.delete(object_key)
        raise


def remove_vendor_photo(
    store: CatalogStore,
    storage: MediaStorage,
    user_id: int,
    media_id: int,
) -> None:
    """Remove foto validando ownership (anti-IDOR) e apaga o objeto no storage."""
    vendor = store.get_vendor_by_user_id(user_id)
    if vendor is None:
        raise VendorNotFoundError("Perfil de fornecedor não encontrado.")
    removed = store.delete_vendor_media(vendor_id=vendor.id, media_id=media_id)
    if removed is None:
        raise MediaNotFoundOrForbiddenError("Foto não encontrada para este fornecedor.")
    storage.delete(removed.object_key)


def _clean_text_tuple(items: tuple[str, ...], max_items: int = 20) -> tuple[str, ...]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in items:
        val = raw.strip()
        if not val:
            continue
        key = val.casefold()
        if key not in seen:
            seen.add(key)
            cleaned.append(val)
        if len(cleaned) >= max_items:
            break
    return tuple(cleaned)


def validate_vendor_profile(data: VendorProfileInput) -> VendorProfileInput:
    company_name = data.company_name.strip()
    city = data.city.strip()
    state = data.state.strip().upper()
    if len(company_name) < 2 or len(company_name) > 160:
        raise ValidationCatalogError("Nome da empresa deve ter entre 2 e 160 caracteres.")
    if len(city) < 2 or len(city) > 100:
        raise ValidationCatalogError("Cidade inválida.")
    if len(state) != 2 or not state.isalpha():
        raise ValidationCatalogError("UF deve conter exatamente 2 letras (ex.: SP).")
    if data.min_guests < 1 or data.max_guests < data.min_guests:
        raise ValidationCatalogError("Faixa de convidados inválida (min_guests >= 1 e max >= min).")

    return VendorProfileInput(
        company_name=company_name,
        description=data.description.strip(),
        city=city,
        state=state,
        service_cities=_clean_text_tuple(data.service_cities),
        tags=_clean_text_tuple(data.tags),
        min_guests=data.min_guests,
        max_guests=data.max_guests,
    )


def validate_vendor_service(data: VendorServiceInput) -> VendorServiceInput:
    slug = data.category_slug.strip().lower()
    if slug not in VALID_CATEGORY_SLUGS:
        raise ValidationCatalogError(f"Categoria inválida: {slug!r}.")
    title = data.title.strip()
    if len(title) < 3 or len(title) > 160:
        raise ValidationCatalogError("Título do serviço deve ter entre 3 e 160 caracteres.")

    p_min = data.price_min_cents
    p_max = data.price_max_cents
    if data.is_quote_only:
        p_min = None
        p_max = None
    else:
        if p_min is None or p_min < 0:
            raise ValidationCatalogError(
                "Informe price_min_cents >= 0 ou marque o serviço como sob consulta."
            )
        if p_max is not None and p_max < p_min:
            raise ValidationCatalogError("price_max_cents não pode ser menor que price_min_cents.")

    return VendorServiceInput(
        category_slug=slug,
        title=title,
        description=data.description.strip(),
        price_min_cents=p_min,
        price_max_cents=p_max,
        is_quote_only=data.is_quote_only,
    )


def save_my_vendor_profile(
    store: CatalogStore, user_id: int, data: VendorProfileInput
) -> VendorProfileRecord:
    """Cria ou atualiza o perfil do fornecedor; perfis novos sempre nascem 'pending'."""
    clean = validate_vendor_profile(data)
    return store.upsert_vendor_profile(user_id=user_id, data=clean)


def add_service_to_my_vendor(
    store: CatalogStore, user_id: int, data: VendorServiceInput
) -> VendorServiceRecord:
    vendor = store.get_vendor_by_user_id(user_id)
    if vendor is None:
        raise VendorNotFoundError("Cadastre o perfil da sua empresa antes de adicionar serviços.")
    clean = validate_vendor_service(data)
    return store.create_vendor_service(vendor_id=vendor.id, data=clean)


def remove_service_from_my_vendor(
    store: CatalogStore, user_id: int, service_id: int
) -> None:
    """Remove serviço validando ownership do fornecedor (anti-IDOR)."""
    vendor = store.get_vendor_by_user_id(user_id)
    if vendor is None:
        raise VendorNotFoundError("Perfil de fornecedor não encontrado.")
    deleted = store.delete_vendor_service(vendor_id=vendor.id, service_id=service_id)
    if not deleted:
        raise ServiceNotFoundOrForbiddenError("Serviço não encontrado para este fornecedor.")


def get_public_vendor_showcase(
    store: CatalogStore,
    vendor_id: int,
    viewer: AuthenticatedUser | None = None,
) -> tuple[VendorProfileRecord, list[VendorServiceRecord]]:
    """Retorna vitrine pública apenas se aprovado, ou se o visualizador for o dono/admin."""
    vendor = store.get_vendor_by_id(vendor_id)
    if vendor is None:
        raise VendorNotFoundError("Fornecedor não encontrado.")

    is_owner = viewer is not None and viewer.id == vendor.user_id
    is_admin = viewer is not None and viewer.role == "admin"
    if vendor.approval_status != "approved" and not (is_owner or is_admin):
        # Retorna NotFound (404) para não vazar existência de fornecedores pendentes/reprovados.
        raise VendorNotFoundError("Fornecedor não encontrado.")

    services = store.list_vendor_services(vendor.id)
    return vendor, services
