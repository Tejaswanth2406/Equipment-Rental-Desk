from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.api.dependencies import ApiServices, get_services
from app.api.schemas import (
    API_ERROR_RESPONSES,
    PaymentCreate,
    PaymentRead,
    WalletTopUpCreate,
)

router = APIRouter(prefix="/members", tags=["payments"], responses=API_ERROR_RESPONSES)
ServicesDependency = Annotated[ApiServices, Depends(get_services)]


@router.post(
    "/{member_id}/payments",
    response_model=PaymentRead,
    status_code=status.HTTP_201_CREATED,
)
def record_payment(
    member_id: UUID,
    payload: PaymentCreate,
    services: ServicesDependency,
) -> PaymentRead:
    return services.payments.record_payment(
        member_id,
        payload.amount_paise,
        payload.note,
    )


@router.post(
    "/{member_id}/wallet/top-ups",
    response_model=PaymentRead,
    status_code=status.HTTP_201_CREATED,
)
def add_wallet_funds(
    member_id: UUID,
    payload: WalletTopUpCreate,
    services: ServicesDependency,
) -> PaymentRead:
    return services.payments.add_wallet_funds(
        member_id,
        payload.amount_paise,
        payload.note,
    )
