"""Allow encoded Argon2id account password hashes."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision='0003_argon2id_password_hashes'
down_revision='0002_rbac_accounts'
branch_labels=None
depends_on=None

def upgrade():
    bind=op.get_bind()
    if 'rbac_accounts' in inspect(bind).get_table_names():
        columns={column['name']:column for column in inspect(bind).get_columns('rbac_accounts')}
        if 'password_digest' in columns and (getattr(columns['password_digest']['type'],'length',None) or 0)<255:
            with op.batch_alter_table('rbac_accounts') as batch:
                batch.alter_column('password_digest',existing_type=sa.String(length=64),type_=sa.String(length=255),existing_nullable=False)

def downgrade():
    raise RuntimeError('Automatic downgrade is disabled to protect account password hashes.')