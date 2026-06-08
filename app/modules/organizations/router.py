from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.modules.auth.dependencies import CurrentUser
from app.modules.organizations import service
from app.modules.organizations.schemas import OrganizationCreate, OrganizationOut

router = APIRouter(prefix="/organizations", tags=["organizations"])

DbSession = Annotated[AsyncSession, Depends(get_session)]


def _to_out(org, role) -> OrganizationOut:
    return OrganizationOut.model_validate({**org.__dict__, "role": role})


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
