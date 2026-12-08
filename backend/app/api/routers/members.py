from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies import ApiServices, get_services
from app.api.schemas import (
    API_ERROR_RESPONSES,
    MemberCreate,
    MemberRead,
    MemberStatementRead,
    MemberUpdate,
)

router = APIRouter(prefix="/members", tags=["members"], responses=API_ERROR_RESPONSES)
ServicesDependency = Annotated[ApiServices, Depends(get_services)]


@router.post("", response_model=MemberRead, status_code=status.HTTP_201_CREATED)
def create_member(payload: MemberCreate, services: ServicesDependency) -> MemberRead:
    return services.members.create_member(name=payload.name, phone=payload.phone)


@router.get("", response_model=list[MemberRead])
def list_members(
    services: ServicesDependency,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[MemberRead]:
    return services.members.list_members(limit=limit, offset=offset)


@router.get("/{member_id}", response_model=MemberRead)
def get_member(member_id: UUID, services: ServicesDependency) -> MemberRead:
    return services.members.get_member(member_id)


@router.patch("/{member_id}", response_model=MemberRead)
def update_member(
    member_id: UUID,
    payload: MemberUpdate,
    services: ServicesDependency,
) -> MemberRead:
    changes = payload.model_dump(exclude_unset=True)
    return services.members.update_profile(member_id, changes)


@router.post("/{member_id}/suspend", response_model=MemberRead)
def suspend_member(member_id: UUID, services: ServicesDependency) -> MemberRead:
    return services.members.suspend(member_id)


@router.post("/{member_id}/reactivate", response_model=MemberRead)
def reactivate_member(member_id: UUID, services: ServicesDependency) -> MemberRead:
    return services.members.reactivate(member_id)


@router.get("/{member_id}/statement", response_model=MemberStatementRead)
def member_statement(
    member_id: UUID,
    services: ServicesDependency,
) -> MemberStatementRead:
    return services.members.get_statement(member_id)
