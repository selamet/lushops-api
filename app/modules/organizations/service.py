import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.organizations.models import Organization, OrganizationMember, OrgRole
from app.modules.organizations.schemas import OrganizationCreate


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "org"


async def _unique_slug(db: AsyncSession, base: str) -> str:
    """Append a numeric suffix until the slug is free."""
    candidate = base
    suffix = 2
    while await db.scalar(select(Organization.id).where(Organization.slug == candidate)):
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


async def create_organization(db: AsyncSession, user_id: str, payload: OrganizationCreate) -> Organization:
    base = _slugify(payload.slug or payload.name)
    if payload.slug and await db.scalar(select(Organization.id).where(Organization.slug == base)):
        raise ConflictError("An organization with this slug already exists")
    slug = base if payload.slug else await _unique_slug(db, base)

    org = Organization(name=payload.name, slug=slug)
    db.add(org)
    await db.flush()
    db.add(OrganizationMember(organization_id=org.id, user_id=user_id, role=OrgRole.owner))
    await db.commit()
    await db.refresh(org)
    return org


async def create_personal_organization(db: AsyncSession, user_id: str, full_name: str) -> Organization:
    """Give a freshly registered user an organization so they can start adding apps."""
    name = f"{full_name}'s Organization" if full_name else "My Organization"
    org = Organization(name=name, slug=await _unique_slug(db, _slugify(name)))
    db.add(org)
    await db.flush()
    db.add(OrganizationMember(organization_id=org.id, user_id=user_id, role=OrgRole.owner))
    return org


async def list_for_user(db: AsyncSession, user_id: str) -> list[tuple[Organization, OrgRole]]:
    result = await db.execute(
        select(Organization, OrganizationMember.role)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .where(OrganizationMember.user_id == user_id)
        .order_by(Organization.name)
    )
    return [(org, role) for org, role in result.all()]


async def get_role(db: AsyncSession, user_id: str, org_id: str) -> OrgRole | None:
    return await db.scalar(
        select(OrganizationMember.role).where(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == user_id,
        )
    )


async def require_member(db: AsyncSession, user_id: str, org_id: str) -> OrgRole:
    role = await get_role(db, user_id, org_id)
    if role is None:
        # Hide existence of organizations the user cannot see.
        raise NotFoundError("Organization not found")
    return role


async def get_for_user(db: AsyncSession, user_id: str, org_id: str) -> tuple[Organization, OrgRole]:
    role = await require_member(db, user_id, org_id)
    org = await db.get(Organization, org_id)
    if org is None:
        raise NotFoundError("Organization not found")
    return org, role
