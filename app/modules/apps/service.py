from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.apps.models import App
from app.modules.apps.schemas import AppCreate, AppUpdate
from app.modules.organizations import service as orgs
from app.modules.organizations.models import OrganizationMember


async def list_apps(db: AsyncSession, user_id: str) -> list[App]:
    """Only apps belonging to organizations the user is a member of."""
    result = await db.execute(
        select(App)
        .join(OrganizationMember, OrganizationMember.organization_id == App.organization_id)
        .where(OrganizationMember.user_id == user_id)
        .order_by(App.name)
    )
    return list(result.scalars().all())


async def get_app(db: AsyncSession, app_id: str, user_id: str) -> App:
    app = await db.get(App, app_id)
    if not app or await orgs.get_role(db, user_id, app.organization_id) is None:
        # Hide apps in organizations the user cannot see.
        raise NotFoundError("App not found")
    return app


async def create_app(db: AsyncSession, payload: AppCreate, user_id: str) -> App:
    await orgs.require_member(db, user_id, payload.organization_id)
    existing = await db.execute(select(App).where(App.name == payload.name))
    if existing.scalar_one_or_none():
        raise ConflictError("An app with this name already exists")
    app = App(
        organization_id=payload.organization_id,
        name=payload.name,
        description=payload.description,
        env=payload.env,
        compose_path=payload.compose_path,
        provider=payload.provider,
        project=payload.project,
        auth_method=payload.auth_method,
        collect_interval=payload.collect_interval,
        credential_ref=payload.credential_ref,
        vm_instance=payload.vm.instance,
        vm_zone=payload.vm.zone,
        vm_machine=payload.vm.machine,
        vm_ip=payload.vm.ip,
        vm_os=payload.vm.os,
    )
    db.add(app)
    await db.commit()
    await db.refresh(app)
    return app


async def update_app(db: AsyncSession, app_id: str, payload: AppUpdate, user_id: str) -> App:
    app = await get_app(db, app_id, user_id)
    data = payload.model_dump(exclude_unset=True)
    if "vm" in data:
        vm = data.pop("vm")
        app.vm_instance = vm["instance"]
        app.vm_zone = vm["zone"]
        app.vm_machine = vm["machine"]
        app.vm_ip = vm["ip"]
        app.vm_os = vm["os"]
    for field in ("description", "env", "health", "provider", "project", "auth_method", "compose_path", "collect_interval"):
        if field in data:
            setattr(app, field, data[field])
    await db.commit()
    await db.refresh(app)
    return app


async def delete_app(db: AsyncSession, app_id: str, user_id: str) -> None:
    app = await get_app(db, app_id, user_id)
    await orgs.require_owner(db, user_id, app.organization_id)
    await db.delete(app)
    await db.commit()
