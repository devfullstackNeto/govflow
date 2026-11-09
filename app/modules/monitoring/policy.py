"""Institutional calendar, activity criteria and versioned policy."""

from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from hashlib import sha256
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.identity import DemoRole
from app.modules.redmine.application.pds_status import canonical_status, load_status_aliases

TERMINAL = frozenset({"Encerrada", "Cancelada", "Rejeitada", "Duplicada"})


@lru_cache(maxsize=1)
def status_macros() -> dict[str, str]:
    return {state: name for name, aliases in load_status_aliases().items() for state in aliases}


class RuleOverride(BaseModel):
    model_config = ConfigDict(extra="forbid")
    first_days: int | None = Field(None, ge=1, le=365)
    repeat_days: int | None = Field(None, ge=1, le=365)
    excluded: bool | None = None


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = False
    first_days: int = Field(3, ge=1, le=365)
    repeat_days: int = Field(2, ge=1, le=365)
    max_alerts: int = Field(4, ge=1, le=30)
    business_days: bool = True
    holidays: frozenset[date] = frozenset()
    timezone: str = "America/Cuiaba"
    schedule_after: time = time(8)
    interval_minutes: int = Field(30, ge=1, le=1440)
    escalation_after: int | None = Field(None, ge=1, le=30)
    escalation_role: DemoRole = DemoRole.GESTOR
    internal: bool = True
    email: bool = False
    excluded_states: frozenset[str] = frozenset({"Suspensa"})
    unassigned: Literal["record", "manager"] = "record"
    project_rules: dict[int, RuleOverride] = Field(default_factory=dict)
    state_rules: dict[str, RuleOverride] = Field(default_factory=dict)
    specific_rules: dict[int, dict[str, RuleOverride]] = Field(default_factory=dict)
    relevant_field_ids: frozenset[int] = frozenset()
    scan_limit: int = Field(100, ge=1, le=1000)
    alert_limit: int = Field(20, ge=1, le=200)
    recipient_daily_limit: int = Field(3, ge=1, le=30)
    retention_days: int = Field(180, ge=30, le=730)

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError) as error:
            raise ValueError("Fuso IANA indisponível. Verifique a base tzdata.") from error
        return value

    @field_validator("schedule_after")
    @classmethod
    def local_schedule(cls, value: time) -> time:
        if value.tzinfo is not None:
            raise ValueError("Use hora local sem deslocamento UTC.")
        return value

    def rule(self, project: int, state: str) -> tuple[int, int, bool]:
        canonical = canonical_status(state)
        macro = status_macros().get(state, state)
        result = {
            "first_days": self.first_days,
            "repeat_days": self.repeat_days,
            "excluded": bool({state, canonical, macro} & self.excluded_states),
        }
        for override in (
            self.state_rules.get(macro),
            self.state_rules.get(canonical),
            self.state_rules.get(state),
            self.project_rules.get(project),
            self.specific_rules.get(project, {}).get(macro),
            self.specific_rules.get(project, {}).get(canonical),
            self.specific_rules.get(project, {}).get(state),
        ):
            if override:
                result.update(override.model_dump(exclude_none=True))
        return result["first_days"], result["repeat_days"], result["excluded"]

    def day_count(self, start: datetime, now: datetime) -> int:
        zone = ZoneInfo(self.timezone)
        first, last = start.astimezone(zone).date(), now.astimezone(zone).date()
        length = max(0, (last - first).days)
        if not self.business_days:
            return length
        weeks, rest = divmod(length, 7)
        return (
            weeks * 5
            + sum((first.weekday() + day) % 7 < 5 for day in range(1, rest + 1))
            - sum(first < day <= last and day.weekday() < 5 for day in self.holidays)
        )

    def due_date(self, start: datetime, days: int) -> date:
        day = start.astimezone(ZoneInfo(self.timezone)).date()
        while days > 0:
            day += timedelta(days=1)
            if not self.business_days or (day.weekday() < 5 and day not in self.holidays):
                days -= 1
        return day


def timestamp(value: str | None) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value or "")
    except ValueError:
        return None
    return parsed.astimezone(UTC) if parsed.tzinfo else None


def nested_id(value) -> int:
    identifier = value.get("id") if isinstance(value, dict) else None
    return identifier if type(identifier) is int and identifier > 0 else 0


def activity(issue, policy: Policy) -> datetime | None:
    """Use official creation and material journal changes, never updated_on."""
    if issue.journals is None:
        return None
    selected_fields = {str(key) for key in policy.relevant_field_ids}
    relevant = [timestamp(issue.created_on)]
    for journal in issue.journals or []:
        if journal.get("private_notes"):
            continue
        if any(
            detail.get("old_value") != detail.get("new_value")
            and (
                (detail.get("property"), detail.get("name")) == ("attr", "status_id")
                or (detail.get("property") == "cf" and str(detail.get("name")) in selected_fields)
            )
            for detail in journal.get("details") or []
        ):
            relevant.append(timestamp(journal.get("created_on")))
    return max((value for value in relevant if value is not None), default=None)


def episode(issue, revision: int, last: datetime) -> str:
    identity = (
        issue.id,
        nested_id(issue.project),
        nested_id(issue.assigned_to),
        canonical_status(str(issue.status.get("name") or "")),
        revision,
        last.isoformat(),
    )
    return sha256(repr(identity).encode()).hexdigest()


def monitored_state(issue) -> str | None:
    raw = str(issue.status.get("name") or "")
    state = canonical_status(raw)
    if state in TERMINAL or issue.status.get("is_closed"):
        return None
    return state if raw in status_macros() else None
