from datetime import datetime

from pydantic import EmailStr, Field

from app.core.schema import CamelModel
from app.modules.organizations.models import OrgRole


class OrganizationCreate(CamelModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = Field(default=None, min_length=1, max_length=80)


class MemberAdd(CamelModel):
    email: EmailStr
    role: OrgRole = OrgRole.member


class MemberRoleUpdate(CamelModel):
    role: OrgRole


class MemberOut(CamelModel):
    id: str  # membership id
    user_id: str
    email: EmailStr
    full_name: str
    role: OrgRole
    created_at: datetime


class OrganizationOut(CamelModel):
    id: str
    name: str
    slug: str
    role: OrgRole  # the requesting user's role in this organization
    created_at: datetime
    updated_at: datetime
