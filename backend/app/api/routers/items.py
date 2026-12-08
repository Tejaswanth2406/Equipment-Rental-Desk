from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies import ApiServices, get_services
from app.api.schemas import (
    API_ERROR_RESPONSES,
    CheckoutRequest,
    ItemCreate,
    ItemRead,
    ItemUpdate,
    LoanRead,
    ReservationRequest,
)

router = APIRouter(prefix="/items", tags=["items"], responses=API_ERROR_RESPONSES)
ServicesDependency = Annotated[ApiServices, Depends(get_services)]


@router.post("", response_model=ItemRead, status_code=status.HTTP_201_CREATED)
def create_item(payload: ItemCreate, services: ServicesDependency) -> ItemRead:
    return services.rentals.create_item(
        name=payload.name,
        category=payload.category,
        replacement_value_paise=payload.replacement_value_paise,
        condition_note=payload.condition_note,
    )


@router.get("", response_model=list[ItemRead])
def list_items(
    services: ServicesDependency,
    search: str | None = None,
    category: str | None = None,
    available_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ItemRead]:
    return services.rentals.list_items(
        search=search,
        category=category,
        available_only=available_only,
        limit=limit,
        offset=offset,
    )


@router.get("/{item_id}", response_model=ItemRead)
def get_item(item_id: UUID, services: ServicesDependency) -> ItemRead:
    return services.rentals.get_item(item_id)


@router.patch("/{item_id}", response_model=ItemRead)
def update_item(
    item_id: UUID,
    payload: ItemUpdate,
    services: ServicesDependency,
) -> ItemRead:
    changes = payload.model_dump(exclude_unset=True)
    return services.rentals.update_item(item_id, changes)


@router.post(
    "/{item_id}/reserve",
    response_model=LoanRead,
    status_code=status.HTTP_201_CREATED,
)
def reserve_item(
    item_id: UUID,
    payload: ReservationRequest,
    services: ServicesDependency,
) -> LoanRead:
    return services.rentals.reserve(payload.member_id, item_id)


@router.post("/{item_id}/checkout", response_model=LoanRead)
def checkout_item(
    item_id: UUID,
    payload: CheckoutRequest,
    services: ServicesDependency,
) -> LoanRead:
    return services.rentals.checkout_item(payload.member_id, item_id)


@router.post("/{item_id}/maintenance", response_model=ItemRead)
def place_under_maintenance(item_id: UUID, services: ServicesDependency) -> ItemRead:
    return services.maintenance.place_under_maintenance(item_id)


@router.delete("/{item_id}/maintenance", response_model=ItemRead)
def release_maintenance(item_id: UUID, services: ServicesDependency) -> ItemRead:
    return services.maintenance.release_maintenance(item_id)
