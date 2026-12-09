from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StringConstraints,
    model_validator,
)

from app.domain.policies import MAX_SAFE_PAISE
from app.models import ItemStatus, LoanStatus, MemberStatus, PaymentType

MemberName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
]
MemberPhone = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=7,
        max_length=16,
        pattern=r"^\+?[1-9][0-9]{6,14}$",
    ),
]
ItemName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=150),
]
ItemCategory = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=80),
]
PositivePaise = Annotated[StrictInt, Field(gt=0, le=MAX_SAFE_PAISE)]


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MemberCreate(RequestModel):
    name: MemberName
    phone: MemberPhone


class MemberUpdate(RequestModel):
    name: MemberName | None = None
    phone: MemberPhone | None = None

    @model_validator(mode="after")
    def require_editable_field(self) -> "MemberUpdate":
        if not self.model_fields_set or any(
            getattr(self, field) is None for field in self.model_fields_set
        ):
            raise ValueError("Provide at least one non-null member profile field")
        return self


class ItemCreate(RequestModel):
    name: ItemName
    category: ItemCategory
    replacement_value_paise: PositivePaise
    condition_note: str | None = None


class ItemUpdate(RequestModel):
    name: ItemName | None = None
    category: ItemCategory | None = None
    replacement_value_paise: PositivePaise | None = None
    condition_note: str | None = None

    @model_validator(mode="after")
    def require_editable_field(self) -> "ItemUpdate":
        if not self.model_fields_set:
            raise ValueError("Provide at least one item profile field")
        for field in ("name", "category", "replacement_value_paise"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ReservationRequest(RequestModel):
    member_id: UUID


class CheckoutRequest(RequestModel):
    member_id: UUID


class CancellationRequest(RequestModel):
    member_id: UUID


class PaymentCreate(RequestModel):
    amount_paise: PositivePaise
    note: str | None = None


class WalletTopUpCreate(RequestModel):
    amount_paise: PositivePaise
    note: str | None = None


class MemberRead(ResponseModel):
    id: UUID
    name: str
    phone: str
    joined_at: datetime
    status: MemberStatus
    fee_balance_paise: int
    wallet_balance_paise: int


class ItemRead(ResponseModel):
    id: UUID
    name: str
    category: str
    replacement_value_paise: int
    condition_note: str | None
    status: ItemStatus


class LoanRead(ResponseModel):
    id: UUID
    member_id: UUID
    item_id: UUID
    status: LoanStatus
    reserved_at: datetime
    checked_out_at: datetime | None
    due_at: datetime | None
    returned_at: datetime | None
    fee_charged_paise: int


class PaymentRead(ResponseModel):
    id: UUID
    member_id: UUID
    amount_paise: int
    transaction_type: PaymentType
    paid_at: datetime
    note: str | None


class LoanStatementRead(ResponseModel):
    loan: LoanRead
    item: ItemRead
    overdue: bool


class MemberStatementRead(ResponseModel):
    member: MemberRead
    loans: list[LoanStatementRead]
    payments: list[PaymentRead]
    eligibility_reasons: list[str]


class ErrorPayload(ResponseModel):
    code: str
    message: str
    details: dict[str, Any] | list[Any] | None = None


class ErrorResponse(ResponseModel):
    error: ErrorPayload


API_ERROR_RESPONSES = {
    400: {"model": ErrorResponse, "description": "Domain request error"},
    403: {"model": ErrorResponse, "description": "Operation is not permitted"},
    404: {"model": ErrorResponse, "description": "Resource not found"},
    409: {"model": ErrorResponse, "description": "Business conflict"},
    422: {"model": ErrorResponse, "description": "Request validation failed"},
    500: {"model": ErrorResponse, "description": "Unexpected server error"},
}
