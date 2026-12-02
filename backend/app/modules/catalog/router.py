"""Rotas HTTP do módulo catalog — Perfil, Serviços e Vitrine Pública (T-03 / T-04)."""

from __future__ import annotations

from fastapi import APIRouter, Cookie, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Category, Vendor, VendorMedia, VendorService
from app.modules.catalog.service import (
    MAX_PHOTO_BYTES,
    InvalidPhotoFormatError,
    LocalMediaStorage,
    MediaNotFoundOrForbiddenError,
    PhotoLimitExceededError,
    PhotoTooLargeError,
    ServiceNotFoundOrForbiddenError,
    ValidationCatalogError,
    VendorMediaRecord,
    VendorNotFoundError,
    VendorProfileInput,
    VendorProfileRecord,
    VendorServiceInput,
    VendorServiceRecord,
    add_service_to_my_vendor,
    get_public_vendor_showcase,
    remove_service_from_my_vendor,
    remove_vendor_photo,
    save_my_vendor_profile,
    upload_vendor_photo as upload_vendor_photo_service,
)
from app.modules.identity.router import SqlAlchemyUserStore, require_role
from app.modules.identity.service import (
    SESSION_COOKIE_NAME,
    AuthenticatedUser,
    InvalidTokenError,
    decode_access_token,
)

router = APIRouter()


class VendorProfilePayload(BaseModel):
    company_name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=2)
    service_cities: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    min_guests: int = Field(ge=1, default=20)
    max_guests: int = Field(ge=1, default=300)


class VendorProfileResponse(BaseModel):
    id: int
    company_name: str
    description: str
    city: str
    state: str
    service_cities: list[str]
    tags: list[str]
    min_guests: int
    max_guests: int
    approval_status: str
    rejection_reason: str | None = None


class VendorServicePayload(BaseModel):
    category_slug: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(default="", max_length=1500)
    price_min_cents: int | None = Field(default=None, ge=0)
    price_max_cents: int | None = Field(default=None, ge=0)
    is_quote_only: bool = False


class VendorServiceResponse(BaseModel):
    id: int
    category_slug: str
    title: str
    description: str
    price_min_cents: int | None
    price_max_cents: int | None
    is_quote_only: bool


class VendorMediaResponse(BaseModel):
    id: int
    object_key: str
    content_type: str
    sort_order: int
    is_cover: bool


class VendorShowcaseResponse(BaseModel):
    vendor: VendorProfileResponse
    services: list[VendorServiceResponse]
    media: list[VendorMediaResponse] = Field(default_factory=list)


class SqlAlchemyCatalogStore:
    def __init__(self, db: Session) -> None:
        self._db = db

    @staticmethod
    def _to_vendor_record(vendor: Vendor | None) -> VendorProfileRecord | None:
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

    def get_vendor_by_user_id(self, user_id: int) -> VendorProfileRecord | None:
        vendor = self._db.scalar(select(Vendor).where(Vendor.user_id == user_id))
        return self._to_vendor_record(vendor)

    def get_vendor_by_id(self, vendor_id: int) -> VendorProfileRecord | None:
        vendor = self._db.get(Vendor, vendor_id)
        return self._to_vendor_record(vendor)

    def upsert_vendor_profile(
        self, user_id: int, data: VendorProfileInput
    ) -> VendorProfileRecord:
        vendor = self._db.scalar(select(Vendor).where(Vendor.user_id == user_id))
        if vendor is None:
            vendor = Vendor(
                user_id=user_id,
                company_name=data.company_name,
                description=data.description,
                city=data.city,
                state=data.state,
                service_cities=list(data.service_cities),
                tags=list(data.tags),
                min_guests=data.min_guests,
                max_guests=data.max_guests,
                approval_status="pending",
            )
            self._db.add(vendor)
        else:
            vendor.company_name = data.company_name
            vendor.description = data.description
            vendor.city = data.city
            vendor.state = data.state
            vendor.service_cities = list(data.service_cities)
            vendor.tags = list(data.tags)
            vendor.min_guests = data.min_guests
            vendor.max_guests = data.max_guests
            # Se estava reprovado, atualizar o perfil reenvia automaticamente para a fila pending.
            if vendor.approval_status == "rejected":
                vendor.approval_status = "pending"
                vendor.rejection_reason = None
        self._db.commit()
        self._db.refresh(vendor)
        record = self._to_vendor_record(vendor)
        assert record is not None
        return record

    def list_vendor_services(self, vendor_id: int) -> list[VendorServiceRecord]:
        rows = self._db.execute(
            select(VendorService, Category.slug)
            .join(Category, VendorService.category_id == Category.id)
            .where(VendorService.vendor_id == vendor_id)
            .order_by(VendorService.id.asc())
        ).all()
        return [
            VendorServiceRecord(
                id=svc.id,
                vendor_id=svc.vendor_id,
                category_slug=slug,
                title=svc.title,
                description=svc.description,
                price_min_cents=svc.price_min_cents,
                price_max_cents=svc.price_max_cents,
                is_quote_only=svc.is_quote_only,
            )
            for svc, slug in rows
        ]

    def create_vendor_service(
        self, vendor_id: int, data: VendorServiceInput
    ) -> VendorServiceRecord:
        category = self._db.scalar(select(Category).where(Category.slug == data.category_slug))
        if category is None:
            raise ValidationCatalogError(f"Categoria não encontrada no seed: {data.category_slug!r}.")
        svc = VendorService(
            vendor_id=vendor_id,
            category_id=category.id,
            title=data.title,
            description=data.description,
            price_min_cents=data.price_min_cents,
            price_max_cents=data.price_max_cents,
            is_quote_only=data.is_quote_only,
        )
        self._db.add(svc)
        self._db.commit()
        self._db.refresh(svc)
        return VendorServiceRecord(
            id=svc.id,
            vendor_id=svc.vendor_id,
            category_slug=data.category_slug,
            title=svc.title,
            description=svc.description,
            price_min_cents=svc.price_min_cents,
            price_max_cents=svc.price_max_cents,
            is_quote_only=svc.is_quote_only,
        )

    def delete_vendor_service(self, vendor_id: int, service_id: int) -> bool:
        result = self._db.execute(
            delete(VendorService).where(
                VendorService.id == service_id,
                VendorService.vendor_id == vendor_id,
            )
        )
        self._db.commit()
        return (result.rowcount or 0) > 0

    def count_vendor_media(self, vendor_id: int) -> int:
        count = self._db.scalar(
            select(func.count()).select_from(VendorMedia).where(VendorMedia.vendor_id == vendor_id)
        )
        return int(count or 0)

    def list_vendor_media(self, vendor_id: int) -> list[VendorMediaRecord]:
        rows = self._db.scalars(
            select(VendorMedia)
            .where(VendorMedia.vendor_id == vendor_id)
            .order_by(VendorMedia.sort_order.asc(), VendorMedia.id.asc())
        ).all()
        return [
            VendorMediaRecord(
                id=m.id,
                vendor_id=m.vendor_id,
                object_key=m.object_key,
                content_type=m.content_type,
                sort_order=m.sort_order,
                is_cover=m.is_cover,
            )
            for m in rows
        ]

    def create_vendor_media(
        self, vendor_id: int, object_key: str, content_type: str, is_cover: bool
    ) -> VendorMediaRecord:
        sort_order = self.count_vendor_media(vendor_id)
        media = VendorMedia(
            vendor_id=vendor_id,
            object_key=object_key,
            content_type=content_type,
            sort_order=sort_order,
            is_cover=is_cover,
        )
        self._db.add(media)
        self._db.commit()
        self._db.refresh(media)
        return VendorMediaRecord(
            id=media.id,
            vendor_id=media.vendor_id,
            object_key=media.object_key,
            content_type=media.content_type,
            sort_order=media.sort_order,
            is_cover=media.is_cover,
        )

    def delete_vendor_media(self, vendor_id: int, media_id: int) -> VendorMediaRecord | None:
        media = self._db.scalar(
            select(VendorMedia).where(
                VendorMedia.id == media_id,
                VendorMedia.vendor_id == vendor_id,
            )
        )
        if media is None:
            return None
        record = VendorMediaRecord(
            id=media.id,
            vendor_id=media.vendor_id,
            object_key=media.object_key,
            content_type=media.content_type,
            sort_order=media.sort_order,
            is_cover=media.is_cover,
        )
        was_cover = media.is_cover
        self._db.delete(media)
        self._db.flush()
        if was_cover:
            next_media = self._db.scalar(
                select(VendorMedia)
                .where(VendorMedia.vendor_id == vendor_id)
                .order_by(VendorMedia.sort_order.asc(), VendorMedia.id.asc())
                .limit(1)
            )
            if next_media is not None:
                next_media.is_cover = True
        self._db.commit()
        return record


def _optional_viewer(
    session_token: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> AuthenticatedUser | None:
    if not session_token:
        return None
    try:
        token_user = decode_access_token(session_token, secret=settings.jwt_secret)
    except InvalidTokenError:
        return None
    record = SqlAlchemyUserStore(db).get_by_id(token_user.id)
    if record is None or not record.is_active:
        return None
    return AuthenticatedUser(id=record.id, email=record.email, role=record.role)


def _to_profile_response(v: VendorProfileRecord) -> VendorProfileResponse:
    return VendorProfileResponse(
        id=v.id,
        company_name=v.company_name,
        description=v.description,
        city=v.city,
        state=v.state,
        service_cities=list(v.service_cities),
        tags=list(v.tags),
        min_guests=v.min_guests,
        max_guests=v.max_guests,
        approval_status=v.approval_status,
        rejection_reason=v.rejection_reason,
    )


def _to_service_response(s: VendorServiceRecord) -> VendorServiceResponse:
    return VendorServiceResponse(
        id=s.id,
        category_slug=s.category_slug,
        title=s.title,
        description=s.description,
        price_min_cents=s.price_min_cents,
        price_max_cents=s.price_max_cents,
        is_quote_only=s.is_quote_only,
    )


def _to_media_response(m: VendorMediaRecord) -> VendorMediaResponse:
    return VendorMediaResponse(
        id=m.id,
        object_key=m.object_key,
        content_type=m.content_type,
        sort_order=m.sort_order,
        is_cover=m.is_cover,
    )


def _get_media_storage() -> LocalMediaStorage:
    return LocalMediaStorage(settings.local_upload_dir)


@router.get("/me", response_model=VendorShowcaseResponse)
def get_my_vendor_profile(
    user: AuthenticatedUser = Depends(require_role("vendor")),
    db: Session = Depends(get_db),
) -> VendorShowcaseResponse:
    store = SqlAlchemyCatalogStore(db)
    vendor = store.get_vendor_by_user_id(user.id)
    if vendor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Perfil ainda não cadastrado.")
    services = store.list_vendor_services(vendor.id)
    media = store.list_vendor_media(vendor.id)
    return VendorShowcaseResponse(
        vendor=_to_profile_response(vendor),
        services=[_to_service_response(s) for s in services],
        media=[_to_media_response(m) for m in media],
    )


@router.put("/me", response_model=VendorProfileResponse)
def upsert_my_vendor_profile(
    payload: VendorProfilePayload,
    user: AuthenticatedUser = Depends(require_role("vendor")),
    db: Session = Depends(get_db),
) -> VendorProfileResponse:
    store = SqlAlchemyCatalogStore(db)
    try:
        vendor = save_my_vendor_profile(
            store,
            user.id,
            VendorProfileInput(
                company_name=payload.company_name,
                description=payload.description,
                city=payload.city,
                state=payload.state,
                service_cities=tuple(payload.service_cities),
                tags=tuple(payload.tags),
                min_guests=payload.min_guests,
                max_guests=payload.max_guests,
            ),
        )
    except ValidationCatalogError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return _to_profile_response(vendor)


@router.post("/me/services", response_model=VendorServiceResponse, status_code=status.HTTP_201_CREATED)
def create_my_service(
    payload: VendorServicePayload,
    user: AuthenticatedUser = Depends(require_role("vendor")),
    db: Session = Depends(get_db),
) -> VendorServiceResponse:
    store = SqlAlchemyCatalogStore(db)
    try:
        svc = add_service_to_my_vendor(
            store,
            user.id,
            VendorServiceInput(
                category_slug=payload.category_slug,
                title=payload.title,
                description=payload.description,
                price_min_cents=payload.price_min_cents,
                price_max_cents=payload.price_max_cents,
                is_quote_only=payload.is_quote_only,
            ),
        )
    except VendorNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValidationCatalogError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return _to_service_response(svc)


@router.delete("/me/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_service(
    service_id: int,
    user: AuthenticatedUser = Depends(require_role("vendor")),
    db: Session = Depends(get_db),
) -> None:
    store = SqlAlchemyCatalogStore(db)
    try:
        remove_service_from_my_vendor(store, user.id, service_id)
    except (VendorNotFoundError, ServiceNotFoundOrForbiddenError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/me/media", response_model=VendorMediaResponse, status_code=status.HTTP_201_CREATED)
async def upload_vendor_photo(
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(require_role("vendor")),
    db: Session = Depends(get_db),
) -> VendorMediaResponse:
    """Ticket T-04: upload multipart direto (<= 5 MB, magic bytes JPEG/PNG/WebP, max 10 fotos)."""
    # Lê no máximo 5 MB + 1 byte para rejeitar payloads gigantes sem estourar memória.
    raw = await file.read(MAX_PHOTO_BYTES + 1)
    store = SqlAlchemyCatalogStore(db)
    storage = _get_media_storage()
    try:
        media = upload_vendor_photo_service(
            store=store,
            storage=storage,
            user_id=user.id,
            raw=raw,
            declared_content_type=file.content_type,
        )
    except VendorNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PhotoTooLargeError as exc:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)) from exc
    except InvalidPhotoFormatError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except PhotoLimitExceededError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return _to_media_response(media)


@router.delete("/me/media/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vendor_photo(
    media_id: int,
    user: AuthenticatedUser = Depends(require_role("vendor")),
    db: Session = Depends(get_db),
) -> None:
    store = SqlAlchemyCatalogStore(db)
    storage = _get_media_storage()
    try:
        remove_vendor_photo(store=store, storage=storage, user_id=user.id, media_id=media_id)
    except (VendorNotFoundError, MediaNotFoundOrForbiddenError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{vendor_id}", response_model=VendorShowcaseResponse)
def get_vendor_public_profile(
    vendor_id: int,
    viewer: AuthenticatedUser | None = Depends(_optional_viewer),
    db: Session = Depends(get_db),
) -> VendorShowcaseResponse:
    store = SqlAlchemyCatalogStore(db)
    try:
        vendor, services = get_public_vendor_showcase(store, vendor_id, viewer=viewer)
    except VendorNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    media = store.list_vendor_media(vendor.id)
    return VendorShowcaseResponse(
        vendor=_to_profile_response(vendor),
        services=[_to_service_response(s) for s in services],
        media=[_to_media_response(m) for m in media],
    )
