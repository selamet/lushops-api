from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.modules.auth.dependencies import CurrentUser, get_current_user
from app.modules.metrics import service
from app.modules.metrics.schemas import MetricIngest, MetricOut

# Authorization is by organization membership (enforced in the service layer).
router = APIRouter(tags=["metrics"], dependencies=[Depends(get_current_user)])

DbSession = Annotated[AsyncSession, Depends(get_session)]


@router.get("/containers/{container_id}/metrics", response_model=list[MetricOut])
async def list_metrics(
    container_id: str, db: DbSession, user: CurrentUser, limit: Annotated[int, Query(ge=1, le=500)] = 40
):
    return await service.list_samples(db, container_id, limit, user.id)


@router.post(
    "/containers/{container_id}/metrics",
    response_model=MetricOut,
    status_code=status.HTTP_201_CREATED,
)
async def ingest_metric(container_id: str, payload: MetricIngest, db: DbSession, user: CurrentUser):
    return await service.ingest_sample(db, container_id, payload, user.id)
