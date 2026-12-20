"""create import_batch, transaction and pending_import

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-20 00:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "import_batch",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("file_names", sa.JSON(), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("imported_count", sa.Integer(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "transaction",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("original_date", sa.Date(), nullable=False),
        sa.Column("original_amount_minor", sa.Integer(), nullable=False),
        sa.Column("original_description", sa.String(length=512), nullable=False),
        sa.Column("original_type", sa.String(length=16), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("amount_minor", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=16), nullable=False),
        sa.Column("merchant", sa.String(length=255), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("edited", sa.Boolean(), nullable=False),
        sa.Column("categorised_by", sa.String(length=16), nullable=False),
        sa.Column("reviewed", sa.Boolean(), nullable=False),
        sa.Column("import_batch_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["category.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["import_batch_id"], ["import_batch.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_transaction_date", "transaction", ["date"])
    op.create_index("ix_transaction_merchant", "transaction", ["merchant"])
    op.create_index("ix_transaction_category_id_date", "transaction", ["category_id", "date"])
    op.create_index(
        "ix_transaction_original",
        "transaction",
        ["original_date", "original_amount_minor", "original_description"],
    )
    op.create_table(
        "pending_import",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pending_import_expires_at", "pending_import", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_pending_import_expires_at", table_name="pending_import")
    op.drop_table("pending_import")
    op.drop_index("ix_transaction_original", table_name="transaction")
    op.drop_index("ix_transaction_category_id_date", table_name="transaction")
    op.drop_index("ix_transaction_merchant", table_name="transaction")
    op.drop_index("ix_transaction_date", table_name="transaction")
    op.drop_table("transaction")
    op.drop_table("import_batch")
