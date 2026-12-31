"""Enforce per-owner document deduplication."""

from typing import Sequence, Union

from alembic import op

revision: str = "20261231_0002"
down_revision: Union[str, None] = "20261230_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint("uq_documents_owner_sha256", "documents", ["owner_id", "sha256"])


def downgrade() -> None:
    op.drop_constraint("uq_documents_owner_sha256", "documents", type_="unique")
