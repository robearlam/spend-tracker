"""create statement_layout

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-20 00:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "statement_layout",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("signature", sa.String(length=512), nullable=False),
        sa.Column("date_choice", sa.String(length=8), nullable=True),
        sa.Column("has_balance_column", sa.Boolean(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("signature"),
    )


def downgrade() -> None:
    op.drop_table("statement_layout")
