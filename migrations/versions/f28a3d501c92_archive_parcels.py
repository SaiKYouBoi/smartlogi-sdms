"""Preserve parcel history when a manager deletes an erroneous request."""

from alembic import op
import sqlalchemy as sa

revision = "f28a3d501c92"
down_revision = "8f31c6d29a10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("parcels", sa.Column(
        "deleted_at", sa.DateTime(timezone=True), nullable=True,
    ))


def downgrade() -> None:
    op.drop_column("parcels", "deleted_at")
