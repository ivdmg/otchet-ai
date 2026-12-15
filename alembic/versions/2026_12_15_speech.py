"""speech plan: separate DOCX for presentations."""
from alembic import op
import sqlalchemy as sa

revision = 'speech_plan'
down_revision = 'guest_admin'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('gd_documents', sa.Column('speech_path', sa.Text(), nullable=True))
    op.add_column('gd_documents', sa.Column('speech_bytes', sa.LargeBinary(), nullable=True))
    op.add_column('gd_documents', sa.Column('speech_hash', sa.String(length=64), nullable=True))


def downgrade():
    op.drop_column('gd_documents', 'speech_hash')
    op.drop_column('gd_documents', 'speech_bytes')
    op.drop_column('gd_documents', 'speech_path')
