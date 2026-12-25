"""Add scoped RBAC accounts and member drafts."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision='0002_rbac_accounts'
down_revision='0001_initial'
branch_labels=None
depends_on=None

def upgrade():
    bind=op.get_bind()
    inspector=inspect(bind)
    tables=set(inspector.get_table_names())
    if 'rbac_accounts' not in tables:
        op.create_table(
            'rbac_accounts',
            sa.Column('id',sa.Integer(),primary_key=True),
            sa.Column('username',sa.String(length=80),nullable=False),
            sa.Column('role',sa.String(length=16),nullable=False),
            sa.Column('password_salt',sa.String(length=32),nullable=False),
            sa.Column('password_digest',sa.String(length=64),nullable=False),
            sa.Column('active',sa.Boolean(),nullable=False),
            sa.Column('permissions',sa.JSON(),nullable=False),
            sa.Column('created_by',sa.String(length=80),nullable=False),
            sa.Column('created_at',sa.DateTime(timezone=True),nullable=False),
            sa.Column('updated_at',sa.DateTime(timezone=True),nullable=False),
        )
        op.create_index('ix_rbac_accounts_username','rbac_accounts',['username'],unique=True)
        op.create_index('ix_rbac_accounts_role','rbac_accounts',['role'],unique=False)
        op.create_index('ix_rbac_accounts_active','rbac_accounts',['active'],unique=False)
    if 'member_drafts' not in tables:
        op.create_table(
            'member_drafts',
            sa.Column('id',sa.Integer(),primary_key=True),
            sa.Column('owner_id',sa.Integer(),sa.ForeignKey('rbac_accounts.id'),nullable=False),
            sa.Column('title',sa.String(length=160),nullable=False),
            sa.Column('payload',sa.JSON(),nullable=False),
            sa.Column('created_at',sa.DateTime(timezone=True),nullable=False),
            sa.Column('updated_at',sa.DateTime(timezone=True),nullable=False),
        )
        op.create_index('ix_member_drafts_owner_id','member_drafts',['owner_id'],unique=False)
    if 'admin_sessions' in tables:
        columns={column['name'] for column in inspect(bind).get_columns('admin_sessions')}
        if 'account_id' not in columns:
            with op.batch_alter_table('admin_sessions') as batch:
                batch.add_column(sa.Column('account_id',sa.Integer(),nullable=True))
                batch.create_foreign_key('fk_admin_sessions_account_id_rbac_accounts','rbac_accounts',['account_id'],['id'])
                batch.create_index('ix_admin_sessions_account_id',['account_id'],unique=False)

def downgrade():
    raise RuntimeError('Automatic downgrade is disabled to protect account and session data.')