"""student education actual dates

Revision ID: 20261219_171659
Revises: 0004
Create Date: 2026-12-19T17:16:59
""" 
from alembic import op
import sqlalchemy as sa

revision = "20261219_171659"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("student_education", sa.Column("start_date", sa.Date(), nullable=True))
    op.add_column("student_education", sa.Column("end_date", sa.Date(), nullable=True))
    op.execute("""UPDATE student_education SET start_date = make_date(start_year, 1, 1) WHERE start_date IS NULL AND start_year IS NOT NULL""")
    op.execute("""UPDATE student_education SET end_date = make_date(end_year, 1, 1) WHERE end_date IS NULL AND end_year IS NOT NULL""")
    op.alter_column("student_education", "start_year", existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    op.alter_column("student_education", "start_year", existing_type=sa.Integer(), nullable=False)
    op.drop_column("student_education", "end_date")
    op.drop_column("student_education", "start_date")
