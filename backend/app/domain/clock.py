from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol


class Clock(Protocol):
    def now_utc(self) -> datetime: ...


@dataclass(frozen=True)
class SystemClock:
    def now_utc(self) -> datetime:
        return datetime.now(UTC)
