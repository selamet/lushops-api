"""generalize app cloud provider

Revision ID: f1e635f0c508
Revises: 28338f606740
Create Date: 2026-06-08 19:05:51.280553
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = 'f1e635f0c508'
down_revision: str | None = '28338f606740'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_old_auth = sa.Enum('sa', 'ssh', 'iap', name='authmethod')
_new_auth = sa.Enum('sa', 'iam', 'sp', 'ssh', 'iap', 'key', name='authmethod')
_provider = sa.Enum('gcp', 'aws', 'azure', 'other', name='cloudprovider')


def upgrade() -> None:
    with op.batch_alter_table('apps', schema=None) as batch_op:
        # New cloud provider column; existing rows are GCP. Drop the server
        # default afterwards so inserts rely on the ORM default instead.
        batch_op.add_column(sa.Column('provider', _provider, nullable=False, server_default='gcp'))
        # Rename the GCP-specific project column to a provider-agnostic one,
        # preserving existing values.
        batch_op.alter_column('gcpProject', new_column_name='project', existing_type=sa.String(length=120))
        # Broaden the auth method enum (adds iam/sp/key for AWS/Azure/generic).
        batch_op.alter_column('authMethod', existing_type=_old_auth, type_=_new_auth)

    with op.batch_alter_table('apps', schema=None) as batch_op:
        batch_op.alter_column('provider', server_default=None)


def downgrade() -> None:
    with op.batch_alter_table('apps', schema=None) as batch_op:
        batch_op.alter_column('authMethod', existing_type=_new_auth, type_=_old_auth)
        batch_op.alter_column('project', new_column_name='gcpProject', existing_type=sa.String(length=120))
        batch_op.drop_column('provider')
