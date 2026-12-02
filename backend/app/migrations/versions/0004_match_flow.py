"""Add pools, draws, matches, and games.

Revision ID: 0004_match_flow
Revises: 0003_setup
"""

from alembic import op
import sqlalchemy as sa

revision = "0004_match_flow"
down_revision = "0003_setup"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pool",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "division_id",
            sa.Integer(),
            sa.ForeignKey("division.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.UniqueConstraint("division_id", "name"),
        sa.UniqueConstraint("division_id", "sort_order"),
    )
    op.create_table(
        "pool_entry",
        sa.Column(
            "pool_id",
            sa.Integer(),
            sa.ForeignKey("pool.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "entry_id",
            sa.Integer(),
            sa.ForeignKey("entry.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.UniqueConstraint("entry_id"),
    )
    op.create_table(
        "draw_draft",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "division_id",
            sa.Integer(),
            sa.ForeignKey("division.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("seed", sa.Text(), nullable=False),
        sa.Column("pool_count", sa.Integer(), nullable=False),
        sa.Column("pool_sizes_json", sa.Text(), nullable=False),
        sa.Column("sequence_json", sa.Text(), nullable=False),
        sa.Column("revealed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("adjusted_pools_json", sa.Text()),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "status IN ('in_progress', 'complete', 'locked', 'discarded')",
            name="ck_draw_draft_status",
        ),
        sa.CheckConstraint(
            "pool_count >= 2 AND pool_count <= 4",
            name="ck_draw_pool_count",
        ),
        sa.CheckConstraint("revealed_count >= 0", name="ck_draw_revealed_count"),
    )
    op.create_index(
        "uq_draw_draft_open_division",
        "draw_draft",
        ["division_id"],
        unique=True,
        sqlite_where=sa.text("status IN ('in_progress', 'complete')"),
    )
    op.create_table(
        "match",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "division_id",
            sa.Integer(),
            sa.ForeignKey("division.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("stage", sa.Text(), nullable=False),
        sa.Column(
            "pool_id",
            sa.Integer(),
            sa.ForeignKey("pool.id", ondelete="SET NULL"),
        ),
        sa.Column("round_number", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "entry_a_id",
            sa.Integer(),
            sa.ForeignKey("entry.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "entry_b_id",
            sa.Integer(),
            sa.ForeignKey("entry.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "source_a_match_id",
            sa.Integer(),
            sa.ForeignKey("match.id", ondelete="CASCADE"),
        ),
        sa.Column("source_a_kind", sa.Text()),
        sa.Column(
            "source_b_match_id",
            sa.Integer(),
            sa.ForeignKey("match.id", ondelete="CASCADE"),
        ),
        sa.Column("source_b_kind", sa.Text()),
        sa.Column("is_bye", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("status", sa.Text(), nullable=False, server_default="pending"),
        sa.Column(
            "court_id",
            sa.Integer(),
            sa.ForeignKey("court.id", ondelete="SET NULL"),
        ),
        sa.Column("ready_at", sa.Text()),
        sa.Column("started_at", sa.Text()),
        sa.Column("completed_at", sa.Text()),
        sa.Column(
            "winner_entry_id",
            sa.Integer(),
            sa.ForeignKey("entry.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "forfeit_by_entry_id",
            sa.Integer(),
            sa.ForeignKey("entry.id", ondelete="SET NULL"),
        ),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "stage IN ('pool', 'knockout', 'third_place')",
            name="ck_match_stage",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'ready', 'in_progress', 'completed', 'forfeited')",
            name="ck_match_status",
        ),
        sa.CheckConstraint(
            "source_a_kind IS NULL OR source_a_kind IN ('winner', 'loser')",
            name="ck_match_source_a_kind",
        ),
        sa.CheckConstraint(
            "source_b_kind IS NULL OR source_b_kind IN ('winner', 'loser')",
            name="ck_match_source_b_kind",
        ),
    )
    op.create_index(
        "ix_match_division_stage_round",
        "match",
        ["division_id", "stage", "round_number"],
    )
    op.create_index("ix_match_status", "match", ["status"])
    op.create_index("ix_match_court", "match", ["court_id"])
    op.create_table(
        "game",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "match_id",
            sa.Integer(),
            sa.ForeignKey("match.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("game_number", sa.Integer(), nullable=False),
        sa.Column("score_a", sa.Integer(), nullable=False),
        sa.Column("score_b", sa.Integer(), nullable=False),
        sa.Column("is_forfeit", sa.Boolean(), nullable=False, server_default="0"),
        sa.CheckConstraint("game_number BETWEEN 1 AND 3", name="ck_game_number"),
        sa.CheckConstraint("score_a >= 0 AND score_b >= 0", name="ck_game_scores"),
        sa.UniqueConstraint("match_id", "game_number"),
    )
    op.execute(
        sa.text("UPDATE app_meta SET value = '4' WHERE key = 'schema_version'")
    )


def downgrade() -> None:
    op.drop_table("game")
    op.drop_index("ix_match_court", table_name="match")
    op.drop_index("ix_match_status", table_name="match")
    op.drop_index("ix_match_division_stage_round", table_name="match")
    op.drop_table("match")
    op.drop_index("uq_draw_draft_open_division", table_name="draw_draft")
    op.drop_table("draw_draft")
    op.drop_table("pool_entry")
    op.drop_table("pool")
    op.execute(
        sa.text("UPDATE app_meta SET value = '3' WHERE key = 'schema_version'")
    )
