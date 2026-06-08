"""add organizations and scope apps

Revision ID: aa1460606a21
Revises: f1e635f0c508
Create Date: 2026-06-08 19:12:34.126888
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = 'aa1460606a21'
down_revision: str | None = 'f1e635f0c508'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Fixed id used to backfill any pre-existing apps onto a default organization.
_DEFAULT_ORG_ID = '00000000000000000000000000000001'
_org_role = sa.Enum('owner', 'member', name='orgrole')


def upgrade() -> None:
    op.create_table(
        'organizations',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('slug', sa.String(length=80), nullable=False),
        sa.Column('createdAt', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updatedAt', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug'),
    )
    op.create_index(op.f('ix_organizations_slug'), 'organizations', ['slug'], unique=True)

    op.create_table(
        'organization_members',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('organizationId', sa.String(length=32), nullable=False),
        sa.Column('userId', sa.String(length=32), nullable=False),
        sa.Column('role', _org_role, nullable=False),
        sa.Column('createdAt', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updatedAt', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['organizationId'], ['organizations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['userId'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('organizationId', 'userId', name='uq_org_member'),
    )
    op.create_index(op.f('ix_organization_members_organizationId'), 'organization_members', ['organizationId'])
    op.create_index(op.f('ix_organization_members_userId'), 'organization_members', ['userId'])

    # Backfill: park any existing apps under a default organization. Only create
    # that organization when there is actually data to migrate, so fresh installs
    # stay clean.
    conn = op.get_bind()
    if conn.execute(sa.text('SELECT COUNT(*) FROM apps')).scalar():
        orgs = sa.table('organizations', sa.column('id', sa.String), sa.column('name', sa.String), sa.column('slug', sa.String))
        op.execute(orgs.insert().values(id=_DEFAULT_ORG_ID, name='Default', slug='default'))

    with op.batch_alter_table('apps', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('organizationId', sa.String(length=32), nullable=False, server_default=_DEFAULT_ORG_ID)
        )
        batch_op.create_foreign_key('fk_apps_organization', 'organizations', ['organizationId'], ['id'], ondelete='CASCADE')
        batch_op.create_index(op.f('ix_apps_organizationId'), ['organizationId'])

    with op.batch_alter_table('apps', schema=None) as batch_op:
        batch_op.alter_column('organizationId', server_default=None)


def downgrade() -> None:
    with op.batch_alter_table('apps', schema=None) as batch_op:
        batch_op.drop_index(op.f('ix_apps_organizationId'))
        batch_op.drop_constraint('fk_apps_organization', type_='foreignkey')
        batch_op.drop_column('organizationId')

    op.drop_index(op.f('ix_organization_members_userId'), table_name='organization_members')
    op.drop_index(op.f('ix_organization_members_organizationId'), table_name='organization_members')
    op.drop_table('organization_members')
    op.drop_index(op.f('ix_organizations_slug'), table_name='organizations')
    op.drop_table('organizations')
