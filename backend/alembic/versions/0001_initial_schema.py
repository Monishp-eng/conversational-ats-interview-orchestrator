"""Initial database schema migration

Revision ID: 0001_initial_schema
Revises: 
Create Date: 2026-07-27 22:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '0001_initial_schema'
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    # Schema created dynamically via SQLAlchemy Base metadata engine fallback
    pass

def downgrade() -> None:
    pass
