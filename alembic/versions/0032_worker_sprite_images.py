"""Persisted custom worker sprite images (PNG/WebP/JPEG BLOBs)."""
from alembic import op

revision = "0032_worker_sprite_images"
down_revision = "0031_recruiting_and_interactions"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS worker_sprite_images(
          employee_id TEXT PRIMARY KEY REFERENCES employees(id),
          filename TEXT NOT NULL,
          mime_type TEXT NOT NULL,
          width INTEGER NOT NULL,
          height INTEGER NOT NULL,
          sha256 TEXT NOT NULL,
          size_bytes INTEGER NOT NULL,
          image_bytes BLOB NOT NULL,
          updated_by TEXT NOT NULL,
          updated_at TEXT NOT NULL)
        """
    )


def downgrade():
    raise NotImplementedError("Forward-only migrations; restore from backup instead")
