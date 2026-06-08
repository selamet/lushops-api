from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.modules.apps import service
from app.modules.apps.schemas import AppCreate, AppOut, AppUpdate
from app.modules.auth.dependencies import CurrentUser, get_current_user

# Authorization for apps is by organization membership (enforced in the service
# layer): any member can create/update apps in their org, only owners can delete.
router = APIRouter(prefix="/apps", tags=["apps"], dependencies=[Depends(get_current_user)])

DbSession = Annotated[AsyncSession, Depends(get_session)]


@router.get("", response_model=list[AppOut])
async def list_apps(db: DbSession, user: CurrentUser):
    return await service.list_apps(db, user.id)


@router.post("", response_model=AppOut, status_code=status.HTTP_201_CREATED)
async def create_app(payload: AppCreate, db: DbSession, user: CurrentUser):
    return await service.create_app(db, payload, user.id)


@router.get("/{app_id}", response_model=AppOut)
async def get_app(app_id: str, db: DbSession, user: CurrentUser):
    return await service.get_app(db, app_id, user.id)


@router.patch("/{app_id}", response_model=AppOut)
async def update_app(app_id: str, payload: AppUpdate, db: DbSession, user: CurrentUser):
    return await service.update_app(db, app_id, payload, user.id)


@router.delete("/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_app(app_id: str, db: DbSession, user: CurrentUser):
    await service.delete_app(db, app_id, user.id)
