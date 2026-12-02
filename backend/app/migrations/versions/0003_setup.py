"""Add roster and tournament setup tables.

Revision ID: 0003_setup
Revises: 0002_dummy
"""

from alembic import op
import sqlalchemy as sa

revision = "0003_setup"
down_revision = "0002_dummy"
branch_labels = None
depends_on = None

INITIAL_SKILL_LEVELS = (
    ("beginner", "Beginner", 1),
    ("novice", "Novice", 2),
    ("low_intermediate", "Low Intermediate", 3),
    ("intermediate", "Intermediate", 4),
    ("advanced", "Advanced", 5),
)


def upgrade() -> None:
    op.create_table(
        "skill_level",
        sa.Column("key", sa.Text(), primary_key=True),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
    )
    op.bulk_insert(
        sa.table(
            "skill_level",
            sa.column("key", sa.Text()),
            sa.column("label", sa.Text()),
            sa.column("sort_order", sa.Integer()),
        ),
        [
            {"key": key, "label": label, "sort_order": order}
            for key, label, order in INITIAL_SKILL_LEVELS
        ],
    )
    op.create_table(
        "player",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("first_name", sa.Text(), nullable=False),
        sa.Column("last_name", sa.Text(), nullable=False),
        sa.Column("nickname", sa.Text()),
        sa.Column(
            "gender",
            sa.Text(),
            sa.CheckConstraint(
                "gender IN ('male', 'female')", name="ck_player_gender"
            ),
            nullable=False,
        ),
        sa.Column(
            "skill_level",
            sa.Text(),
            sa.ForeignKey(
                "skill_level.key", onupdate="CASCADE", ondelete="RESTRICT"
            ),
            nullable=False,
        ),
        sa.Column("phone", sa.Text()),
        sa.Column("birth_year", sa.Integer()),
        sa.Column("notes", sa.Text()),
        sa.Column("is_anonymized", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("anonymized_at", sa.Text()),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
    )
    op.create_index("ix_player_last_first", "player", ["last_name", "first_name"])

    op.create_table(
        "tournament",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("start_date", sa.Text()),
        sa.Column("end_date", sa.Text()),
        sa.Column(
            "status",
            sa.Text(),
            sa.CheckConstraint(
                "status IN ('draft', 'registration', 'locked', 'in_progress', "
                "'completed', 'archived')",
                name="ck_tournament_status",
            ),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("rest_minutes", sa.Integer(), nullable=False),
        sa.Column("match_minutes", sa.Integer(), nullable=False),
        sa.Column("changeover_minutes", sa.Integer(), nullable=False),
        sa.Column("closing_time", sa.Text()),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
    )
    op.create_index(
        "uq_tournament_is_active",
        "tournament",
        ["is_active"],
        unique=True,
        sqlite_where=sa.text("is_active = 1"),
    )
    op.create_table(
        "court",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "tournament_id",
            sa.Integer(),
            sa.ForeignKey("tournament.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_available", sa.Boolean(), nullable=False, server_default="1"),
        sa.UniqueConstraint("tournament_id", "name"),
    )
    op.create_table(
        "division",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "tournament_id",
            sa.Integer(),
            sa.ForeignKey("tournament.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column(
            "gender_group",
            sa.Text(),
            sa.CheckConstraint(
                "gender_group IN ('men', 'women', 'mixed')",
                name="ck_division_gender_group",
            ),
            nullable=False,
        ),
        sa.Column(
            "skill_level",
            sa.Text(),
            sa.ForeignKey(
                "skill_level.key", onupdate="CASCADE", ondelete="RESTRICT"
            ),
            nullable=False,
        ),
        sa.Column("age_min", sa.Integer()),
        sa.Column("age_max", sa.Integer()),
        sa.Column(
            "format",
            sa.Text(),
            sa.CheckConstraint(
                "format IN ('round_robin', 'pools_knockout')",
                name="ck_division_format",
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Text(),
            sa.CheckConstraint(
                "status IN ('setup', 'locked', 'pool_play', 'knockout', 'completed')",
                name="ck_division_status",
            ),
            nullable=False,
        ),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("advance_per_pool", sa.Integer(), nullable=False, server_default="2"),
        sa.Column(
            "third_place_match", sa.Boolean(), nullable=False, server_default="0"
        ),
        sa.Column("points_to_win", sa.Integer(), nullable=False, server_default="11"),
        sa.Column("win_by", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("best_of", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("diff_cap", sa.Integer()),
        sa.Column(
            "forfeit_score_winner", sa.Integer(), nullable=False, server_default="11"
        ),
        sa.Column(
            "forfeit_score_loser", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
        sa.CheckConstraint("best_of IN (1, 3)", name="ck_division_best_of"),
        sa.UniqueConstraint("tournament_id", "name"),
    )
    op.create_table(
        "division_round_rule",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "division_id",
            sa.Integer(),
            sa.ForeignKey("division.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "stage",
            sa.Text(),
            sa.CheckConstraint(
                "stage IN ('pool', 'knockout', 'third_place')",
                name="ck_division_round_rule_stage",
            ),
            nullable=False,
        ),
        sa.Column("round_number", sa.Integer()),
        sa.Column("is_final", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("points_to_win", sa.Integer(), nullable=False),
        sa.Column("win_by", sa.Integer(), nullable=False),
        sa.Column("best_of", sa.Integer(), nullable=False),
        sa.CheckConstraint("best_of IN (1, 3)", name="ck_division_round_rule_best_of"),
        sa.UniqueConstraint("division_id", "stage", "round_number", "is_final"),
    )
    op.create_table(
        "entry",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "division_id",
            sa.Integer(),
            sa.ForeignKey("division.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("paid", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column(
            "status",
            sa.Text(),
            sa.CheckConstraint(
                "status IN ('active', 'withdrawn', 'disqualified')",
                name="ck_entry_status",
            ),
            nullable=False,
        ),
        sa.Column("withdrawn_at", sa.Text()),
        sa.Column("random_tiebreak", sa.Float()),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
    )
    op.create_table(
        "entry_player",
        sa.Column(
            "entry_id",
            sa.Integer(),
            sa.ForeignKey("entry.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("slot", sa.Integer(), primary_key=True),
        sa.Column(
            "player_id",
            sa.Integer(),
            sa.ForeignKey("player.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.UniqueConstraint("entry_id", "player_id"),
        sa.CheckConstraint("slot IN (1, 2)", name="ck_entry_player_slot"),
    )
    op.create_index("ix_entry_player_player_id", "entry_player", ["player_id"])

    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("occurred_at", sa.Text(), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.Text()),
        sa.Column("entity_id", sa.Integer()),
        sa.Column("tournament_id", sa.Integer()),
        sa.Column("before_json", sa.Text()),
        sa.Column("after_json", sa.Text()),
        sa.Column("note", sa.Text()),
    )
    op.execute(
        sa.text("UPDATE app_meta SET value = '3' WHERE key = 'schema_version'")
    )


def downgrade() -> None:
    raise RuntimeError(
        "The setup schema cannot be downgraded without risking user data."
    )
