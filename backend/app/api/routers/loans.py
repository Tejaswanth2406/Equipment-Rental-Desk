from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.dependencies import ApiServices, get_services
from app.api.schemas import API_ERROR_RESPONSES, CancellationRequest, LoanRead

router = APIRouter(prefix="/loans", tags=["loans"], responses=API_ERROR_RESPONSES)
ServicesDependency = Annotated[ApiServices, Depends(get_services)]


@router.post("/{loan_id}/return", response_model=LoanRead)
def return_loan(loan_id: UUID, services: ServicesDependency) -> LoanRead:
    return services.rentals.return_loan(loan_id)


@router.post("/{loan_id}/cancel", response_model=LoanRead)
def cancel_reservation(
    loan_id: UUID,
    payload: CancellationRequest,
    services: ServicesDependency,
) -> LoanRead:
    return services.rentals.cancel_reservation(payload.member_id, loan_id)


@router.get("/overdue", response_model=list[LoanRead])
def list_overdue_loans(services: ServicesDependency) -> list[LoanRead]:
    return services.rentals.overdue_loans()
