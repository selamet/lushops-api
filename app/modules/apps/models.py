import enum
from typing import TYPE_CHECKING

from sqlalchemy import Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, IdMixin, TimestampMixin

if TYPE_CHECKING:
    from app.modules.containers.models import Container


class Environment(enum.StrEnum):
    prod = "prod"
    staging = "staging"
    dev = "dev"


class AppHealth(enum.StrEnum):
    ok = "ok"
    warn = "warn"
    crit = "crit"


class CloudProvider(enum.StrEnum):
    gcp = "gcp"
    aws = "aws"
    azure = "azure"
    other = "other"


class AuthMethod(enum.StrEnum):
    sa = "sa"  # GCP service account
    iam = "iam"  # AWS IAM role / access key
    sp = "sp"  # Azure service principal
    ssh = "ssh"
    iap = "iap"
    key = "key"  # generic API key / token


class App(IdMixin, TimestampMixin, Base):
    __tablename__ = "apps"

    organization_id: Mapped[str] = mapped_column(
        "organizationId", ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    env: Mapped[Environment] = mapped_column(Enum(Environment), default=Environment.prod)
    description: Mapped[str] = mapped_column(Text, default="")
    health: Mapped[AppHealth] = mapped_column(Enum(AppHealth), default=AppHealth.ok)

    compose_path: Mapped[str] = mapped_column("composePath", String(255))
    provider: Mapped[CloudProvider] = mapped_column(Enum(CloudProvider), default=CloudProvider.gcp)
    project: Mapped[str] = mapped_column(String(120))
    auth_method: Mapped[AuthMethod] = mapped_column("authMethod", Enum(AuthMethod), default=AuthMethod.sa)
    collect_interval: Mapped[int] = mapped_column("collectInterval", Integer, default=30)
    credential_ref: Mapped[str | None] = mapped_column("credentialRef", String(255), default=None)

    vm_instance: Mapped[str] = mapped_column("vmInstance", String(120))
    vm_zone: Mapped[str] = mapped_column("vmZone", String(60))
    vm_machine: Mapped[str | None] = mapped_column("vmMachine", String(60), default=None)
    vm_ip: Mapped[str | None] = mapped_column("vmIp", String(45), default=None)
    vm_os: Mapped[str | None] = mapped_column("vmOs", String(80), default=None)

    containers: Mapped[list["Container"]] = relationship(
        back_populates="app", cascade="all, delete-orphan", passive_deletes=True
    )

    @property
    def vm(self) -> dict:
        return {
            "instance": self.vm_instance,
            "zone": self.vm_zone,
            "machine": self.vm_machine,
            "ip": self.vm_ip,
            "os": self.vm_os,
        }
