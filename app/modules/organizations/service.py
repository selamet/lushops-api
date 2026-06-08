import re

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.modules.auth.models import User
from app.modules.organizations.models import Organization, OrganizationMember, OrgRole
from app.modules.organizations.schemas import MemberAdd, OrganizationCreate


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


async def require_owner(db: AsyncSession, user_id: str, org_id: str) -> None:
    role = await require_member(db, user_id, org_id)
    if role != OrgRole.owner:
        raise ForbiddenError("Only organization owners can manage members")


async def _owner_count(db: AsyncSession, org_id: str) -> int:
    return await db.scalar(
        select(func.count())
        .select_from(OrganizationMember)
        .where(OrganizationMember.organization_id == org_id, OrganizationMember.role == OrgRole.owner)
    )


async def list_members(db: AsyncSession, org_id: str, user_id: str) -> list[tuple[OrganizationMember, User]]:
    await require_member(db, user_id, org_id)
    result = await db.execute(
        select(OrganizationMember, User)
        .join(User, User.id == OrganizationMember.user_id)
        .where(OrganizationMember.organization_id == org_id)
        .order_by(User.full_name)
    )
    return [(member, user) for member, user in result.all()]


async def add_member(db: AsyncSession, org_id: str, actor_id: str, payload: MemberAdd) -> tuple[OrganizationMember, User]:
    await require_owner(db, actor_id, org_id)
    user = await db.scalar(select(User).where(User.email == payload.email))
    if user is None:
        raise NotFoundError("No user with that email; they must register first")
    if await get_role(db, user.id, org_id) is not None:
        raise ConflictError("User is already a member of this organization")
    member = OrganizationMember(organization_id=org_id, user_id=user.id, role=payload.role)
    db.add(member)
    await db.commit()
    await db.refresh(member)
    return member, user


async def _get_member(db: AsyncSession, org_id: str, member_id: str) -> OrganizationMember:
    member = await db.get(OrganizationMember, member_id)
    if member is None or member.organization_id != org_id:
        raise NotFoundError("Member not found")
    return member


async def update_member_role(
    db: AsyncSession, org_id: str, actor_id: str, member_id: str, role: OrgRole
) -> tuple[OrganizationMember, User]:
    await require_owner(db, actor_id, org_id)
    member = await _get_member(db, org_id, member_id)
    if member.role == OrgRole.owner and role != OrgRole.owner and await _owner_count(db, org_id) <= 1:
        raise ConflictError("An organization must keep at least one owner")
    member.role = role
    await db.commit()
    await db.refresh(member)
    user = await db.get(User, member.user_id)
    return member, user


async def remove_member(db: AsyncSession, org_id: str, actor_id: str, member_id: str) -> None:
    await require_owner(db, actor_id, org_id)
    member = await _get_member(db, org_id, member_id)
    if member.role == OrgRole.owner and await _owner_count(db, org_id) <= 1:
        raise ConflictError("An organization must keep at least one owner")
    await db.delete(member)
    await db.commit()
