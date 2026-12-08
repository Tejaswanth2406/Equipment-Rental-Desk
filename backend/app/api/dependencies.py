from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Header, HTTPException

from app.core.config import Settings, get_settings
from app.db.session import SessionLocal
from app.domain.clock import Clock, SystemClock
from app.domain.errors import InvalidTime
from app.domain.policies import to_utc
from app.services._shared import SessionFactory
from app.services.maintenance import MaintenanceService
from app.services.members import MemberService
from app.services.payments import PaymentService
from app.services.rentals import RentalService


@dataclass(frozen=True)
class RequestClock:
    instant: datetime

    def now_utc(self) -> datetime:
        return self.instant


@dataclass(frozen=True)
class ApiServices:
    members: MemberService
    rentals: RentalService
    payments: PaymentService
    maintenance: MaintenanceService


def get_session_factory() -> SessionFactory:
    return SessionLocal


def reject_test_clock_outside_nonproduction(
    settings: Annotated[Settings, Depends(get_settings)],
    x_test_clock: Annotated[str | None, Header(alias="X-Test-Clock")] = None,
) -> None:
    if x_test_clock is not None and settings.environment.casefold() not in {"development", "test"}:
        raise HTTPException(
            status_code=403,
            detail="X-Test-Clock is disabled outside development and test environments",
        )


def get_request_clock(
    settings: Annotated[Settings, Depends(get_settings)],
    x_test_clock: Annotated[str | None, Header(alias="X-Test-Clock")] = None,
) -> Clock:
    if x_test_clock is None:
        return SystemClock()
    reject_test_clock_outside_nonproduction(settings, x_test_clock)
    try:
        parsed = datetime.fromisoformat(x_test_clock.replace("Z", "+00:00"))
        instant = to_utc(parsed, name="X-Test-Clock")
    except (ValueError, InvalidTime) as error:
        raise InvalidTime("X-Test-Clock must be an ISO 8601 timestamp with a timezone") from error
    return RequestClock(instant.astimezone(UTC))


def get_services(
    session_factory: Annotated[SessionFactory, Depends(get_session_factory)],
    clock: Annotated[Clock, Depends(get_request_clock)],
) -> ApiServices:
    return ApiServices(
        members=MemberService(session_factory, clock),
        rentals=RentalService(session_factory, clock),
        payments=PaymentService(session_factory, clock),
        maintenance=MaintenanceService(session_factory, clock),
    )
