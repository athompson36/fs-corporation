"""Recruiting Office candidates and persisted 3D employee interactions."""
from alembic import op

revision = "0031_recruiting_and_interactions"
down_revision = "0030_provider_invoices"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS recruiting_candidates(
          id TEXT PRIMARY KEY,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL,
          created_by TEXT NOT NULL,
          status TEXT NOT NULL,
          display_name TEXT NOT NULL,
          target_department_id TEXT,
          target_position_id TEXT,
          assign_as_head INTEGER NOT NULL DEFAULT 0,
          headline TEXT NOT NULL DEFAULT '',
          background TEXT NOT NULL DEFAULT '',
          viewpoint TEXT NOT NULL DEFAULT '',
          growth_focus TEXT NOT NULL DEFAULT '',
          communication_style TEXT NOT NULL DEFAULT '',
          work_style TEXT NOT NULL DEFAULT '',
          personality_json TEXT NOT NULL DEFAULT '[]',
          skills_json TEXT NOT NULL DEFAULT '[]',
          sprite_json TEXT NOT NULL DEFAULT '{}',
          generated_by_profile_id TEXT,
          generated_by_model TEXT,
          hired_employee_id TEXT)
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS employee_interactions(
          id TEXT PRIMARY KEY,
          employee_id TEXT NOT NULL REFERENCES employees(id),
          room_id TEXT,
          department_id TEXT,
          actor TEXT NOT NULL,
          prompt TEXT NOT NULL,
          response TEXT NOT NULL,
          profile_id TEXT,
          model TEXT,
          cost_cents INTEGER NOT NULL DEFAULT 0,
          usage_tokens INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL)
        """
    )


def downgrade():
    raise NotImplementedError("Forward-only migrations; restore from backup instead")
