"""Rotas HTTP do módulo briefing_matching — Briefing Corporativo & Ranking Explicável (Ticket T-06)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Category, EventProject, Vendor, VendorService
from app.modules.briefing_matching.service import (
    BriefingValidationError,
    EventProjectInput,
    EventProjectRecord,
    MatchResult,
    ProjectNotFoundOrForbiddenError,
    VendorCandidate,
    create_event_project,
    get_project_matches,
)
from app.modules.identity.router import require_role
from app.modules.identity.service import AuthenticatedUser

router = APIRouter()


class EventProjectPayload(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    event_type: str = Field(min_length=2, max_length=80)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=2)
    event_date: date | None = None
    guest_count: int = Field(ge=1)
    total_budget_cents: int = Field(ge=0)
    category_slugs: list[str] = Field(min_length=1)
    priorities: list[str] = Field(default_factory=list)


class EventProjectResponse(BaseModel):
    id: int
    title: str
    event_type: str
    city: str
    state: str
    event_date: date | None
    guest_count: int
    total_budget_cents: int
    category_slugs: list[str]
    priorities: list[str]


class MatchItemResponse(BaseModel):
    vendor_id: int
    company_name: str
    score: int
    match_reasons: list[str]
    mismatch_warnings: list[str]


class ProjectMatchesResponse(BaseModel):
    project: EventProjectResponse
    matches_by_category: dict[str, list[MatchItemResponse]]


class SqlAlchemyProjectMatchingStore:
    def __init__(self, db: Session) -> None:
        self._db = db

    @staticmethod
    def _to_project_record(p: EventProject | None) -> EventProjectRecord | None:
        if p is None:
            return None
        return EventProjectRecord(
            id=p.id,
            client_id=p.client_id,
            title=p.title,
            event_type=p.event_type,
            city=p.city,
            state=p.state,
            event_date=p.event_date,
            guest_count=p.guest_count,
            total_budget_cents=p.total_budget_cents,
            category_slugs=tuple(p.category_slugs or ()),
            priorities=tuple(p.priorities or ()),
        )

    def create_project(self, client_id: int, data: EventProjectInput) -> EventProjectRecord:
        project = EventProject(
            client_id=client_id,
            title=data.title,
            event_type=data.event_type,
            city=data.city,
            state=data.state,
            event_date=data.event_date,
            guest_count=data.guest_count,
            total_budget_cents=data.total_budget_cents,
            category_slugs=list(data.category_slugs),
            priorities=list(data.priorities),
        )
        self._db.add(project)
        self._db.commit()
        self._db.refresh(project)
        rec = self._to_project_record(project)
        assert rec is not None
        return rec

    def list_projects_by_client(self, client_id: int) -> list[EventProjectRecord]:
        rows = self._db.scalars(
            select(EventProject)
            .where(EventProject.client_id == client_id)
            .order_by(EventProject.created_at.desc())
        ).all()
        return [rec for row in rows if (rec := self._to_project_record(row)) is not None]

    def get_project_by_id(self, project_id: int) -> EventProjectRecord | None:
        return self._to_project_record(self._db.get(EventProject, project_id))

    def list_approved_vendor_candidates(self, category_slug: str) -> list[VendorCandidate]:
        """Consulta única (sem N+1) agregando preços de serviços por fornecedor aprovado na categoria."""
        rows = self._db.execute(
            select(Vendor, VendorService)
            .join(VendorService, VendorService.vendor_id == Vendor.id)
            .join(Category, Category.id == VendorService.category_id)
            .where(
                Vendor.approval_status == "approved",
                Category.slug == category_slug,
            )
        ).all()

        grouped: dict[int, tuple[Vendor, list[VendorService]]] = {}
        for vendor, service in rows:
            if vendor.id not in grouped:
                grouped[vendor.id] = (vendor, [])
            grouped[vendor.id][1].append(service)

        candidates: list[VendorCandidate] = []
        for vendor, services in grouped.values():
            priced = [s for s in services if not s.is_quote_only and s.price_min_cents is not None]
            if priced:
                p_min = min(s.price_min_cents for s in priced if s.price_min_cents is not None)
                p_max_vals = [
                    s.price_max_cents if s.price_max_cents is not None else s.price_min_cents
                    for s in priced
                ]
                p_max = max(v for v in p_max_vals if v is not None)
                is_quote_only = False
            else:
                p_min = None
                p_max = None
                is_quote_only = True

            candidates.append(
                VendorCandidate(
                    vendor_id=vendor.id,
                    company_name=vendor.company_name,
                    approval_status=vendor.approval_status,
                    city=vendor.city,
                    state=vendor.state,
                    service_cities=tuple(vendor.service_cities or ()),
                    category_slugs=(category_slug,),
                    min_guests=vendor.min_guests,
                    max_guests=vendor.max_guests,
                    price_min_cents=p_min,
                    price_max_cents=p_max,
                    is_quote_only=is_quote_only,
                    tags=tuple(vendor.tags or ()),
                )
            )
        return candidates


def _to_project_response(p: EventProjectRecord) -> EventProjectResponse:
    return EventProjectResponse(
        id=p.id,
        title=p.title,
        event_type=p.event_type,
        city=p.city,
        state=p.state,
        event_date=p.event_date,
        guest_count=p.guest_count,
        total_budget_cents=p.total_budget_cents,
        category_slugs=list(p.category_slugs),
        priorities=list(p.priorities),
    )


def _to_match_response(m: MatchResult) -> MatchItemResponse:
    return MatchItemResponse(
        vendor_id=m.vendor_id,
        company_name=m.company_name,
        score=m.score,
        match_reasons=list(m.match_reasons),
        mismatch_warnings=list(m.mismatch_warnings),
    )


@router.post("", response_model=EventProjectResponse, status_code=status.HTTP_201_CREATED)
def post_project_briefing(
    payload: EventProjectPayload,
    user: AuthenticatedUser = Depends(require_role("client")),
    db: Session = Depends(get_db),
) -> EventProjectResponse:
    store = SqlAlchemyProjectMatchingStore(db)
    try:
        project = create_event_project(
            store,
            client_id=user.id,
            data=EventProjectInput(
                title=payload.title,
                event_type=payload.event_type,
                city=payload.city,
                state=payload.state,
                event_date=payload.event_date,
                guest_count=payload.guest_count,
                total_budget_cents=payload.total_budget_cents,
                category_slugs=tuple(payload.category_slugs),
                priorities=tuple(payload.priorities),
            ),
        )
    except BriefingValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return _to_project_response(project)


@router.get("", response_model=list[EventProjectResponse])
def list_my_projects(
    user: AuthenticatedUser = Depends(require_role("client")),
    db: Session = Depends(get_db),
) -> list[EventProjectResponse]:
    store = SqlAlchemyProjectMatchingStore(db)
    return [_to_project_response(p) for p in store.list_projects_by_client(user.id)]


@router.get("/{project_id}/matches", response_model=ProjectMatchesResponse)
def get_project_matches_endpoint(
    project_id: int,
    category: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(require_role("client", "admin")),
    db: Session = Depends(get_db),
) -> ProjectMatchesResponse:
    store = SqlAlchemyProjectMatchingStore(db)
    try:
        project, matches = get_project_matches(
            store, project_id=project_id, viewer=user, category_filter=category
        )
    except ProjectNotFoundOrForbiddenError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except BriefingValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return ProjectMatchesResponse(
        project=_to_project_response(project),
        matches_by_category={
            slug: [_to_match_response(item) for item in items]
            for slug, items in matches.items()
        },
    )
