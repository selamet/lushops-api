"""Single import surface for Alembic and metadata creation.

As each module is added, import its models here so they register on `Base.metadata`.
"""

from app.core.database import Base
from app.modules.alarms.models import Alarm, TimelineEvent
from app.modules.apps.models import App
from app.modules.auth.models import User
from app.modules.containers.models import Container, ContainerAction, LogEntry
from app.modules.metrics.models import MetricSample
from app.modules.notifications.models import NotificationChannel
from app.modules.organizations.models import Organization, OrganizationMember
from app.modules.rules.models import AlarmRule, RemediationRule
from app.modules.settings.models import Setting

__all__ = [
    "Base",
    "User",
    "Organization",
    "OrganizationMember",
    "App",
    "Container",
    "ContainerAction",
    "LogEntry",
    "MetricSample",
    "Alarm",
    "TimelineEvent",
    "AlarmRule",
    "RemediationRule",
    "NotificationChannel",
    "Setting",
]
