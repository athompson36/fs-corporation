"""Investment portfolios, real-time price ticks, snapshots, learning journal, and broker/wallet connectors."""
from alembic import op

revision = "0033_investments"
down_revision = "0032_worker_sprite_images"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS investment_portfolios(
          id TEXT PRIMARY KEY,
          name TEXT NOT NULL,
          mode TEXT NOT NULL DEFAULT 'paper' CHECK(mode IN ('paper','live')),
          status TEXT NOT NULL DEFAULT 'proposed' CHECK(status IN ('proposed','active','paused','archived')),
          strategy_thesis TEXT NOT NULL DEFAULT '',
          risk_profile TEXT NOT NULL DEFAULT 'balanced',
          base_currency TEXT NOT NULL DEFAULT 'USD',
          starting_cash_cents INTEGER NOT NULL DEFAULT 10000000,
          cash_cents INTEGER NOT NULL DEFAULT 10000000,
          proposed_by_department TEXT NOT NULL DEFAULT 'portfolio',
          proposal_source TEXT NOT NULL DEFAULT 'starter_template',
          research_summary TEXT NOT NULL DEFAULT '',
          risk_review_status TEXT NOT NULL DEFAULT 'pending',
          risk_review_notes TEXT NOT NULL DEFAULT '',
          qc_status TEXT NOT NULL DEFAULT 'pending',
          qc_notes TEXT NOT NULL DEFAULT '',
          poc_status TEXT NOT NULL DEFAULT 'learning' CHECK(poc_status IN ('learning','eligible','approved_for_live')),
          poc_criteria_json TEXT NOT NULL DEFAULT '{}',
          broker_connector_id TEXT,
          approved_by TEXT,
          approved_at TEXT,
          created_by TEXT NOT NULL,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL)
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS investment_positions(
          id TEXT PRIMARY KEY,
          portfolio_id TEXT NOT NULL REFERENCES investment_portfolios(id),
          symbol TEXT NOT NULL,
          asset_class TEXT NOT NULL DEFAULT 'stock',
          target_weight_bps INTEGER NOT NULL DEFAULT 0,
          quantity_micros INTEGER NOT NULL DEFAULT 0,
          avg_cost_cents INTEGER NOT NULL DEFAULT 0,
          last_price_cents INTEGER NOT NULL DEFAULT 0,
          last_price_at TEXT,
          last_price_source TEXT NOT NULL DEFAULT 'unpriced',
          rationale TEXT NOT NULL DEFAULT '',
          updated_at TEXT NOT NULL,
          UNIQUE(portfolio_id, symbol))
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS investment_trades(
          id TEXT PRIMARY KEY,
          portfolio_id TEXT NOT NULL REFERENCES investment_portfolios(id),
          mode TEXT NOT NULL DEFAULT 'paper' CHECK(mode IN ('paper','live')),
          symbol TEXT NOT NULL,
          asset_class TEXT NOT NULL DEFAULT 'stock',
          side TEXT NOT NULL CHECK(side IN ('buy','sell')),
          quantity_micros INTEGER NOT NULL,
          price_cents INTEGER NOT NULL,
          notional_cents INTEGER NOT NULL,
          fee_cents INTEGER NOT NULL DEFAULT 0,
          status TEXT NOT NULL,
          connector_id TEXT,
          rationale TEXT NOT NULL DEFAULT '',
          approved_by TEXT,
          created_by TEXT NOT NULL,
          created_at TEXT NOT NULL,
          executed_at TEXT)
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS investment_price_ticks(
          id TEXT PRIMARY KEY,
          symbol TEXT NOT NULL,
          asset_class TEXT NOT NULL DEFAULT 'stock',
          price_cents INTEGER NOT NULL,
          change_bps INTEGER NOT NULL DEFAULT 0,
          source TEXT NOT NULL,
          source_url TEXT NOT NULL DEFAULT '',
          observed_at TEXT NOT NULL,
          recorded_at TEXT NOT NULL)
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_inv_ticks_sym_time
          ON investment_price_ticks(symbol, recorded_at)
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS investment_snapshots(
          id TEXT PRIMARY KEY,
          portfolio_id TEXT NOT NULL REFERENCES investment_portfolios(id),
          mode TEXT NOT NULL DEFAULT 'paper',
          total_value_cents INTEGER NOT NULL,
          cash_cents INTEGER NOT NULL,
          holdings_value_cents INTEGER NOT NULL,
          unrealized_pnl_cents INTEGER NOT NULL,
          return_bps INTEGER NOT NULL DEFAULT 0,
          max_drawdown_bps INTEGER NOT NULL DEFAULT 0,
          source TEXT NOT NULL DEFAULT 'paper',
          recorded_at TEXT NOT NULL)
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_inv_snap_port_time
          ON investment_snapshots(portfolio_id, recorded_at)
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS investment_learnings(
          id TEXT PRIMARY KEY,
          portfolio_id TEXT NOT NULL REFERENCES investment_portfolios(id),
          department_id TEXT NOT NULL,
          title TEXT NOT NULL,
          observation TEXT NOT NULL,
          adjustment TEXT NOT NULL,
          outcome_bps INTEGER NOT NULL DEFAULT 0,
          confidence_score INTEGER NOT NULL DEFAULT 70,
          created_by TEXT NOT NULL,
          created_at TEXT NOT NULL)
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS investment_connectors(
          id TEXT PRIMARY KEY,
          kind TEXT NOT NULL,
          display_name TEXT NOT NULL,
          environment TEXT NOT NULL DEFAULT 'sandbox' CHECK(environment IN ('sandbox','live')),
          enabled INTEGER NOT NULL DEFAULT 0,
          poc_verified INTEGER NOT NULL DEFAULT 0,
          max_order_cents INTEGER NOT NULL DEFAULT 10000,
          daily_limit_cents INTEGER NOT NULL DEFAULT 50000,
          config_json TEXT NOT NULL DEFAULT '{}',
          updated_by TEXT NOT NULL,
          updated_at TEXT NOT NULL)
        """
    )


def downgrade():
    raise NotImplementedError("Forward-only migrations; restore from backup instead")
