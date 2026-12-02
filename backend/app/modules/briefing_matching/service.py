"""Motor de Matching Determinístico Explicável da V1 (Ticket T-06).

Implementado como lógica pura (stdlib Python) para ser 100% auditável,
rápido e testável independentemente de banco de dados ou framework web.

Distribuição dos 100 pontos:
- Localização / área de atendimento: 30 pts
- Capacidade de convidados:          25 pts
- Faixa de preço vs. orçamento:      25 pts
- Aderência às prioridades do cliente: 20 pts
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from app.modules.catalog.service import VALID_CATEGORY_SLUGS
from app.modules.identity.service import AuthenticatedUser


class BriefingError(Exception):
    """Erro base de domínio do módulo briefing_matching."""


class BriefingValidationError(BriefingError):
    pass


class ProjectNotFoundOrForbiddenError(BriefingError):
    pass


@dataclass(frozen=True)
class EventProjectInput:
    title: str
    event_type: str
    city: str
    state: str
    event_date: date | None
    guest_count: int
    total_budget_cents: int
    category_slugs: tuple[str, ...]
    priorities: tuple[str, ...] = ()


@dataclass(frozen=True)
class EventProjectRecord:
    id: int
    client_id: int
    title: str
    event_type: str
    city: str
    state: str
    event_date: date | None
    guest_count: int
    total_budget_cents: int
    category_slugs: tuple[str, ...]
    priorities: tuple[str, ...]


class ProjectMatchingStore(Protocol):
    def create_project(self, client_id: int, data: EventProjectInput) -> EventProjectRecord: ...
    def list_projects_by_client(self, client_id: int) -> list[EventProjectRecord]: ...
    def get_project_by_id(self, project_id: int) -> EventProjectRecord | None: ...
    def list_approved_vendor_candidates(self, category_slug: str) -> list[VendorCandidate]: ...


@dataclass(frozen=True)
class BriefingInput:
    city: str
    state: str
    guest_count: int
    category_slug: str
    category_budget_cents: int
    priorities: tuple[str, ...] = ()


@dataclass(frozen=True)
class VendorCandidate:
    vendor_id: int
    company_name: str
    approval_status: str
    city: str
    state: str
    service_cities: tuple[str, ...]
    category_slugs: tuple[str, ...]
    min_guests: int
    max_guests: int
    price_min_cents: int | None
    price_max_cents: int | None
    is_quote_only: bool = False
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class MatchResult:
    vendor_id: int
    company_name: str
    score: int
    match_reasons: tuple[str, ...] = field(default_factory=tuple)
    mismatch_warnings: tuple[str, ...] = field(default_factory=tuple)


def _norm(value: str) -> str:
    return value.strip().casefold()


def score_vendor(briefing: BriefingInput, vendor: VendorCandidate) -> MatchResult | None:
    """Calcula score (0–100) + motivos objetivos. Retorna None se falhar hard filters."""
    if vendor.approval_status != "approved":
        return None
    if _norm(briefing.category_slug) not in {_norm(c) for c in vendor.category_slugs}:
        return None

    score = 0
    reasons: list[str] = []
    warnings: list[str] = []

    # 1. Localização (30 pts)
    target_city = _norm(briefing.city)
    target_state = _norm(briefing.state)
    served_cities = {_norm(vendor.city), *(_norm(c) for c in vendor.service_cities)}

    if target_city in served_cities and _norm(vendor.state) == target_state:
        score += 30
        reasons.append(f"Atende {briefing.city}/{briefing.state.upper()}")
    elif _norm(vendor.state) == target_state:
        score += 12
        warnings.append(f"Base em {vendor.city}/{vendor.state.upper()} (fora da cidade informada)")
    else:
        warnings.append(f"Fora do estado solicitado ({vendor.city}/{vendor.state.upper()})")

    # 2. Capacidade de convidados (25 pts)
    guests = briefing.guest_count
    if vendor.min_guests <= guests <= vendor.max_guests:
        score += 25
        reasons.append(f"Comporta {guests} convidados ({vendor.min_guests}–{vendor.max_guests})")
    else:
        # Tolerância leve (até 20% fora da faixa) recebe pontuação parcial com aviso explícito.
        lower_ok = guests >= int(vendor.min_guests * 0.8)
        upper_ok = guests <= int(vendor.max_guests * 1.2)
        if lower_ok and upper_ok:
            score += 10
            warnings.append(
                f"Capacidade próxima do limite ({vendor.min_guests}–{vendor.max_guests} convidados)"
            )
        else:
            warnings.append(
                f"Capacidade incompatível ({vendor.min_guests}–{vendor.max_guests} para {guests} convidados)"
            )

    # 3. Orçamento (25 pts)
    budget = briefing.category_budget_cents
    if vendor.is_quote_only or (vendor.price_min_cents is None and vendor.price_max_cents is None):
        score += 15
        warnings.append("Preço sob consulta (pendente de cotação)")
    else:
        p_min = vendor.price_min_cents if vendor.price_min_cents is not None else 0
        p_max = vendor.price_max_cents if vendor.price_max_cents is not None else p_min
        if p_max <= budget:
            score += 25
            reasons.append("Faixa estimada dentro do orçamento")
        elif p_min <= budget:
            score += 18
            reasons.append("Valor inicial dentro do orçamento (pode variar conforme escopo)")
        elif p_min <= int(budget * 1.15):
            score += 8
            warnings.append("Estimativa até 15% acima do orçamento previsto")
        else:
            warnings.append("Faixa estimada acima do orçamento previsto")

    # 4. Prioridades do briefing (20 pts)
    req_priorities = {_norm(p) for p in briefing.priorities if p.strip()}
    if not req_priorities:
        score += 20
    else:
        vendor_tags = {_norm(t) for t in vendor.tags}
        matched = sorted(req_priorities & vendor_tags)
        missing = sorted(req_priorities - vendor_tags)
        ratio = len(matched) / len(req_priorities)
        score += round(20 * ratio)
        if matched:
            reasons.append(f"Atende prioridades: {', '.join(matched)}")
        if missing:
            warnings.append(f"Prioridades não confirmadas no perfil: {', '.join(missing)}")

    return MatchResult(
        vendor_id=vendor.vendor_id,
        company_name=vendor.company_name,
        score=min(100, max(0, score)),
        match_reasons=tuple(reasons),
        mismatch_warnings=tuple(warnings),
    )


def rank_vendors(
    briefing: BriefingInput, candidates: list[VendorCandidate]
) -> list[MatchResult]:
    """Filtra fornecedores elegíveis e ordena por score decrescente (desempate por nome)."""
    scored = [
        result
        for candidate in candidates
        if (result := score_vendor(briefing, candidate)) is not None
    ]
    return sorted(scored, key=lambda r: (-r.score, r.company_name.casefold(), r.vendor_id))


def validate_event_project(data: EventProjectInput) -> EventProjectInput:
    title = data.title.strip()
    event_type = data.event_type.strip()
    city = data.city.strip()
    state = data.state.strip().upper()
    if len(title) < 3 or len(title) > 160:
        raise BriefingValidationError("Título do projeto deve ter entre 3 e 160 caracteres.")
    if len(event_type) < 2 or len(event_type) > 80:
        raise BriefingValidationError("Tipo de evento inválido.")
    if len(city) < 2 or len(city) > 100:
        raise BriefingValidationError("Cidade inválida.")
    if len(state) != 2 or not state.isalpha():
        raise BriefingValidationError("UF deve conter 2 letras (ex.: SP).")
    if data.guest_count < 1:
        raise BriefingValidationError("Número de convidados deve ser >= 1.")
    if data.total_budget_cents < 0:
        raise BriefingValidationError("Orçamento total não pode ser negativo.")

    clean_categories: list[str] = []
    for raw in data.category_slugs:
        slug = raw.strip().lower()
        if slug not in VALID_CATEGORY_SLUGS:
            raise BriefingValidationError(f"Categoria inválida no briefing: {slug!r}.")
        if slug not in clean_categories:
            clean_categories.append(slug)
    if not clean_categories:
        raise BriefingValidationError("Selecione ao menos 1 categoria no briefing.")

    clean_priorities = tuple(
        dict.fromkeys(p.strip().lower() for p in data.priorities if p.strip())
    )
    return EventProjectInput(
        title=title,
        event_type=event_type,
        city=city,
        state=state,
        event_date=data.event_date,
        guest_count=data.guest_count,
        total_budget_cents=data.total_budget_cents,
        category_slugs=tuple(clean_categories),
        priorities=clean_priorities,
    )


def create_event_project(
    store: ProjectMatchingStore, client_id: int, data: EventProjectInput
) -> EventProjectRecord:
    clean = validate_event_project(data)
    return store.create_project(client_id=client_id, data=clean)


def get_project_matches(
    store: ProjectMatchingStore,
    project_id: int,
    viewer: AuthenticatedUser,
    category_filter: str | None = None,
) -> tuple[EventProjectRecord, dict[str, list[MatchResult]]]:
    """Retorna ranking explicável por categoria validando ownership do contratante (anti-IDOR)."""
    project = store.get_project_by_id(project_id)
    if project is None:
        raise ProjectNotFoundOrForbiddenError("Projeto não encontrado.")
    if viewer.role != "admin" and project.client_id != viewer.id:
        raise ProjectNotFoundOrForbiddenError("Projeto não encontrado.")

    target_categories = project.category_slugs
    if category_filter is not None:
        clean_filter = category_filter.strip().lower()
        if clean_filter not in project.category_slugs:
            raise BriefingValidationError("Categoria filtrada não pertence a este briefing.")
        target_categories = (clean_filter,)

    # Orçamento de referência por categoria na V1: divisão igualitária do orçamento total.
    per_category_budget = project.total_budget_cents // max(1, len(project.category_slugs))
    matches_by_category: dict[str, list[MatchResult]] = {}

    for slug in target_categories:
        briefing_input = BriefingInput(
            city=project.city,
            state=project.state,
            guest_count=project.guest_count,
            category_slug=slug,
            category_budget_cents=per_category_budget,
            priorities=project.priorities,
        )
        candidates = store.list_approved_vendor_candidates(slug)
        matches_by_category[slug] = rank_vendors(briefing_input, candidates)

    return project, matches_by_category
