from alembic import op
import sqlalchemy as sa

revision = 'guest_admin'
down_revision = 'studio_recovery'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('gd_users', sa.Column('is_admin', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.alter_column('gd_documents', 'user_id', nullable=True)


def downgrade():
    op.execute("DELETE FROM gd_jobs WHERE document_id IN (SELECT id FROM gd_documents WHERE user_id IS NULL)")
    op.execute("DELETE FROM gd_documents WHERE user_id IS NULL")
    op.alter_column('gd_documents', 'user_id', nullable=False)
    op.drop_column('gd_users', 'is_admin')
