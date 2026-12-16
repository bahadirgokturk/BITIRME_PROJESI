"""reporter_kind: VISITOR (afisteki QR ile giren genel ziyaretci, yalniz ogrenci degil)

Revision ID: d7f3a9c1e284
Revises: c4e8a1f60b25
Create Date: 2026-12-15
"""

from collections.abc import Sequence

from alembic import op

revision: str = "d7f3a9c1e284"
down_revision: str | None = "c4e8a1f60b25"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TYPE reporter_kind ADD VALUE IF NOT EXISTS 'VISITOR'")


def downgrade() -> None:
    # PostgreSQL enum'dan deger silinemez: tip eski degerlerle yeniden kurulur, ziyaretciler ogrenciye doner
    op.execute("UPDATE users SET reporter_kind = 'STUDENT' WHERE reporter_kind = 'VISITOR'")
    op.execute("ALTER TYPE reporter_kind RENAME TO reporter_kind_old")
    op.execute("CREATE TYPE reporter_kind AS ENUM ('STUDENT', 'ACADEMIC', 'PERSONNEL')")
    op.execute(
        "ALTER TABLE users ALTER COLUMN reporter_kind TYPE reporter_kind "
        "USING reporter_kind::text::reporter_kind"
    )
    op.execute("DROP TYPE reporter_kind_old")
