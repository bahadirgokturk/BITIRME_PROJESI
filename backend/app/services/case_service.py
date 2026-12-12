"""Bildirim olusturma ve gorme (E3-1). Durum degisiklikleri WorkflowService uzerinden gecer.

Yeni bildirim NEW olarak kaydedilir ve hemen ANALYZING'e gecer; agent hatti (FAZ 5) buradan
devam eder. Tur, birim ve oncelik kullanicidan alinmaz.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.analytics.scope import TURKEY
from app.core.clock import Clock
from app.core.constants import (
    CASE_NUMBER_DIGITS,
    CASE_NUMBER_PREFIX,
    CASE_TITLE_FROM_DESCRIPTION_LENGTH,
)
from app.core.errors import IdempotencyKeyReusedError, NotFoundError
from app.models import Case, CaseEvent, User
from app.models.case import IDEMPOTENCY_CONSTRAINT
from app.models.enums import ActorType, CaseEventType, CaseStatus, UserRole
from app.repositories import (
    agent_decision_repository,
    case_repository,
    case_type_repository,
    location_repository,
)
from app.repositories.case_repository import CaseFilter, CaseScope
from app.schemas.case import AgentDecisionRead, CaseCreate, CaseEventRead, CaseRead, CaseSearch
from app.schemas.common import Page, PageParams
from app.services import demo_visitor
from app.services.authorization import ensure_can_view_case, ensure_same_organization
from app.services.case_view import case_read
from app.services.decision_labels import AGENT_LABELS, decision_label
from app.services.merge import CaseMerger
from app.services.workflow import Transition, WorkflowService

# Zaman cizelgesinde baglama gerekcesi: kisi formda "ayni sorun" dedi
SUPPORT_REASON = "Bildiren aynı sorunu destekledi"

# Bildirim yapanin zaman cizelgesinde gordugu olaylar; agent kararlari, ic yorumlar ve SLA
# uyarilari yalniz yetkililere gorunur (docs/API.md "/cases/{id}/events")
REPORTER_VISIBLE_EVENTS = frozenset(
    {
        CaseEventType.CASE_CREATED,
        CaseEventType.ANALYSIS_STARTED,
        # "Incelendi" ve "birime yonlendirildi": adim gorunur, karar ayrintisi (metadata) gizli
        CaseEventType.AI_CLASSIFIED,
        CaseEventType.ROUTED,
        CaseEventType.INFO_REQUESTED,
        CaseEventType.INFO_PROVIDED,
        CaseEventType.CASE_MERGED,
        CaseEventType.TASK_CREATED,
        CaseEventType.WORK_STARTED,
        CaseEventType.WORK_COMPLETED,
        CaseEventType.CASE_CLOSED,
        CaseEventType.CASE_REOPENED,
        CaseEventType.CASE_REJECTED,
        CaseEventType.FEEDBACK_SUBMITTED,
    }
)

# Kisaltilmis basligin sonunda kalmamasi gereken karakterler
_TITLE_TRAILING = " ,;:.-"
_ELLIPSIS = "…"

_ANALYSIS_STARTED = Transition(
    event_type=CaseEventType.ANALYSIS_STARTED, actor_type=ActorType.SYSTEM
)


@dataclass(frozen=True)
class Creation:
    case: CaseRead
    # True: ayni anahtarla daha once olusan bildirim donduruldu, yeni kayit yok
    replayed: bool


def scope_for(user: User) -> CaseScope:
    """Liste kapsami; tekil kayit icin ayni kural services/authorization.py can_view_case."""
    if user.role in {UserRole.MANAGER, UserRole.ADMIN}:
        return CaseScope(organization_id=user.organization_id)
    if user.role is UserRole.STAFF:
        return CaseScope(
            organization_id=user.organization_id,
            reporter_id=user.id,
            department_id=user.department_id,
            assigned_staff_id=user.id,
        )
    return CaseScope(organization_id=user.organization_id, reporter_id=user.id)


def title_from(description: str) -> str:
    """Bos baslik icin aciklamanin basi; kelime ortasindan kesilmez, kisaltilinca ... eklenir."""
    text = " ".join(description.split())
    if len(text) <= CASE_TITLE_FROM_DESCRIPTION_LENGTH:
        return text
    # Bir sonraki karakter de alinir: tam sinirda bosluk varsa son kelime butun kalir
    window = text[: CASE_TITLE_FROM_DESCRIPTION_LENGTH + 1]
    head = window.rsplit(" ", 1)[0] if " " in window else text[:CASE_TITLE_FROM_DESCRIPTION_LENGTH]
    return head.rstrip(_TITLE_TRAILING) + _ELLIPSIS


class CaseService:
    def __init__(self, session: Session, actor: User, clock: Clock) -> None:
        self._session = session
        self._actor = actor
        self._clock = clock
        self._workflow = WorkflowService(session, clock)

    def create_once(self, data: CaseCreate, key: str) -> Creation:
        """Ayni bildirenin ayni anahtarli tekrar gonderimi ilk bildirimi dondurur."""
        existing = case_repository.find_by_idempotency_key(self._session, self._actor.id, key)
        if existing is not None:
            return self._replay(existing, data)
        try:
            return Creation(self.create(data, key), replayed=False)
        except IntegrityError as error:
            # Ayni anahtarla iki istek ayni anda geldi: ikincisi kisitlamaya takilir
            self._session.rollback()
            if IDEMPOTENCY_CONSTRAINT not in str(error.orig):
                raise
        winner = case_repository.find_by_idempotency_key(self._session, self._actor.id, key)
        if winner is None:
            raise NotFoundError()
        return self._replay(winner, data)

    def _replay(self, case: Case, data: CaseCreate) -> Creation:
        if (case.description, case.location_id) != (data.description, data.location_id):
            raise IdempotencyKeyReusedError()
        return Creation(self.get(case.id), replayed=True)

    def create(self, data: CaseCreate, idempotency_key: str | None = None) -> CaseRead:
        case = self._open(data, idempotency_key)
        self._session.commit()
        return self.get(case.id)

    def support(self, data: CaseCreate, parent: Case) -> CaseRead:
        """Kisinin kendi kaydi acilir ve ayni sorunu bildiren acik kayda baglanir (agent hatti
        calismaz: tur, birim ve oncelik ana kayittadir). Ana kayit kapaninca bildirim alir."""
        case = self._open(data, None)
        case.case_type_id, case.category = parent.case_type_id, parent.category
        case.department_id = parent.department_id
        supported = Transition(
            event_type=CaseEventType.CASE_MERGED,
            actor_type=ActorType.USER,
            actor_id=self._actor.id,
            metadata={"reason": SUPPORT_REASON, "supported": True},
        )
        CaseMerger(self._workflow, self._clock).merge(case, parent, supported)
        self._session.commit()
        return self.get(case.id)

    def _open(self, data: CaseCreate, idempotency_key: str | None) -> Case:
        demo_visitor.ensure_can_report(self._session, self._actor)
        self._ensure_active_location(data.location_id)
        number = case_repository.next_case_number(self._session)
        case = case_repository.add(
            self._session,
            Case(
                organization_id=self._actor.organization_id,
                case_number=f"{CASE_NUMBER_PREFIX}{number:0{CASE_NUMBER_DIGITS}d}",
                title=data.title or title_from(data.description),
                description=data.description,
                reporter_id=self._actor.id,
                location_id=data.location_id,
                status=CaseStatus.NEW,
                created_at=self._clock.now(),
                idempotency_key=idempotency_key,
            ),
        )
        created = Transition(
            event_type=CaseEventType.CASE_CREATED,
            actor_type=ActorType.USER,
            actor_id=self._actor.id,
        )
        self._workflow.record(case, created, self._clock.now())
        self._workflow.transition(case, CaseStatus.ANALYZING, _ANALYSIS_STARTED)
        return case

    def search(self, search: CaseSearch, paging: PageParams) -> Page[CaseRead]:
        return self._page(scope_for(self._actor), self._filters(search), paging)

    def list_mine(self, search: CaseSearch, paging: PageParams) -> Page[CaseRead]:
        """Kendi bildirimlerim: kapsam rolden bagimsiz, yalniz bildirenin kendisi."""
        scope = CaseScope(organization_id=self._actor.organization_id, reporter_id=self._actor.id)
        return self._page(scope, self._filters(search), paging)

    def _filters(self, search: CaseSearch) -> CaseFilter:
        return CaseFilter(
            now=self._clock.now(),
            statuses=search.statuses,
            priorities=search.priorities,
            breached_only=search.breached_only,
            text=search.text,
            order=search.order,
            department_id=search.department_id,
            categories=search.categories,
            location_path=self._location_path(search.location_id),
            created_from=_day_start(search.first_day),
            created_before=_day_start(search.last_day, next_day=True),
        )

    def _location_path(self, location_id: int | None) -> str | None:
        """Suzgecteki lokasyonun yolu; baska kurumun lokasyonu 404 (IDOR)."""
        if location_id is None:
            return None
        location = location_repository.get(self._session, location_id)
        if location is None:
            raise NotFoundError()
        ensure_same_organization(self._actor, resource_organization_id=location.organization_id)
        return location.path

    def get(self, case_id: int) -> CaseRead:
        return case_read(self._get(case_id), self._clock.now())

    def events(self, case_id: int) -> list[CaseEventRead]:
        case = self._get(case_id)
        events = case_repository.list_events(self._session, case.id)
        if self._actor.role is UserRole.REPORTER:
            return [
                _public(event) for event in events if event.event_type in REPORTER_VISIBLE_EVENTS
            ]
        return [CaseEventRead.model_validate(event, from_attributes=True) for event in events]

    def decisions(self, case_id: int) -> list[AgentDecisionRead]:
        case = self._get(case_id)
        decisions = agent_decision_repository.list_for_case(self._session, case.id)
        names = case_type_repository.names_by_code(self._session, case.organization_id)
        return [
            AgentDecisionRead.model_validate(d, from_attributes=True).model_copy(
                update={
                    "agent_label": AGENT_LABELS.get(d.agent_name),
                    "decision_label": decision_label(d.agent_name, d.decision, names),
                }
            )
            for d in decisions
        ]

    def _page(self, scope: CaseScope, filters: CaseFilter, paging: PageParams) -> Page[CaseRead]:
        items, total = case_repository.list_page(self._session, scope, filters, paging)
        return Page(
            items=[case_read(c, self._clock.now()) for c in items],
            total=total,
            page=paging.page,
        )

    def _get(self, case_id: int) -> Case:
        case = case_repository.get(self._session, case_id)
        if case is None:
            raise NotFoundError()
        ensure_can_view_case(self._actor, case)
        return case

    def _ensure_active_location(self, location_id: int) -> None:
        location = location_repository.get(self._session, location_id)
        if location is None or not location.is_active:
            raise NotFoundError()
        ensure_same_organization(self._actor, resource_organization_id=location.organization_id)


def _public(event: CaseEvent) -> CaseEventRead:
    # Bildirim yapan olay ayrintisini (karar kimlikleri, skorlar) gormez
    read = CaseEventRead.model_validate(event, from_attributes=True)
    return read.model_copy(update={"metadata": {}})


def _day_start(day: date | None, *, next_day: bool = False) -> datetime | None:
    """Turkiye saatiyle gunun basi; bitis gunu dahil olsun diye ertesi gunun basi kullanilir."""
    if day is None:
        return None
    return datetime.combine(day + timedelta(days=int(next_day)), time.min, TURKEY)
