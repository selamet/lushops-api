from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.modules.auth.dependencies import CurrentUser
from app.modules.organizations import service
from app.modules.organizations.schemas import (
    MemberAdd,
    MemberOut,
    MemberRoleUpdate,
    OrganizationCreate,
    OrganizationOut,
)

router = APIRouter(prefix="/organizations", tags=["organizations"])

DbSession = Annotated[AsyncSession, Depends(get_session)]


def _to_out(org, role) -> OrganizationOut:
    return OrganizationOut.model_validate({**org.__dict__, "role": role})


def _member_out(member, user) -> MemberOut:
    return MemberOut.model_validate(
        {
            "id": member.id,
            "userId": user.id,
            "email": user.email,
            "fullName": user.full_name,
            "role": member.role,
            "createdAt": member.created_at,
        }
    )


@router.get("", response_model=list[OrganizationOut])
async def list_organizations(db: DbSession, user: CurrentUser):
    return [_to_out(org, role) for org, role in await service.list_for_user(db, user.id)]


@router.post("", response_model=OrganizationOut, status_code=status.HTTP_201_CREATED)
async def create_organization(payload: OrganizationCreate, db: DbSession, user: CurrentUser):
    org = await service.create_organization(db, user.id, payload)
    return _to_out(org, await service.get_role(db, user.id, org.id))


@router.get("/{org_id}", response_model=OrganizationOut)
async def get_organization(org_id: str, db: DbSession, user: CurrentUser):
    org, role = await service.get_for_user(db, user.id, org_id)
    return _to_out(org, role)


@router.get("/{org_id}/members", response_model=list[MemberOut])
async def list_members(org_id: str, db: DbSession, user: CurrentUser):
    return [_member_out(m, u) for m, u in await service.list_members(db, org_id, user.id)]


@router.post("/{org_id}/members", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
async def add_member(org_id: str, payload: MemberAdd, db: DbSession, user: CurrentUser):
    member, member_user = await service.add_member(db, org_id, user.id, payload)
    return _member_out(member, member_user)


@router.patch("/{org_id}/members/{member_id}", response_model=MemberOut)
async def update_member(org_id: str, member_id: str, payload: MemberRoleUpdate, db: DbSession, user: CurrentUser):
    member, member_user = await service.update_member_role(db, org_id, user.id, member_id, payload.role)
    return _member_out(member, member_user)


@router.delete("/{org_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(org_id: str, member_id: str, db: DbSession, user: CurrentUser):
    await service.remove_member(db, org_id, user.id, member_id)
