"""notifications.emailed_at: bildirim e-postasi gonderildi mi (izleme turu gonderir)

Revision ID: 5b2d9e7f3a18
Revises: 8e1b4d7a2c90
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5b2d9e7f3a18"
down_revision: str | None = "8e1b4d7a2c90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Bos: gonderilmedi. Eski bildirimler e-posta penceresinin (1 gun) disinda kalir, gonderilmez
    op.add_column(
        "notifications", sa.Column("emailed_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("notifications", "emailed_at")
