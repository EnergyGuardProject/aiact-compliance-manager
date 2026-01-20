"""Initial database schema for AI Act compliance backend."""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "20240116_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "projects",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )

    op.create_table(
        "assessments",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_id", sa.dialects.postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("questionnaire_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.Enum("IN_PROGRESS", "COMPLETED", "OUT_OF_SCOPE", "EXCLUDED", name="assessmentstatus"), nullable=False),
        sa.Column("current_question_id", sa.String(length=200), nullable=True),
        sa.Column("routing_trace", sa.JSON(), nullable=True),
        sa.Column("summary", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )

    op.create_table(
        "answers",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("assessment_id", sa.dialects.postgresql.UUID(as_uuid=True), sa.ForeignKey("assessments.id"), nullable=False),
        sa.Column("question_id", sa.String(length=200), nullable=False),
        sa.Column("answer", sa.Enum("YES", "NO", "UNKNOWN", name="answervalue"), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("ai_act_references", sa.JSON(), nullable=True),
        sa.Column("evidence_required", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )

    op.create_table(
        "evidence_items",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("assessment_id", sa.dialects.postgresql.UUID(as_uuid=True), sa.ForeignKey("assessments.id"), nullable=False),
        sa.Column("question_id", sa.String(length=200), nullable=True),
        sa.Column("type_key", sa.String(length=100), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("filename", sa.String(length=255), nullable=True),
        sa.Column("storage_path", sa.String(length=500), nullable=True),
        sa.Column("status", sa.Enum("MISSING", "UPLOADED", "WAIVED", name="evidencestatus"), nullable=False),
        sa.Column("meta", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )

    op.create_table(
        "generated_artifacts",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("assessment_id", sa.dialects.postgresql.UUID(as_uuid=True), sa.ForeignKey("assessments.id"), nullable=False),
        sa.Column("kind", sa.Enum("COMPLIANCE_CARD_JSON", "COMPLIANCE_CARD_YAML", "SCORE_REPORT", name="artifactkind"), nullable=False),
        sa.Column("format", sa.String(length=50), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )


def downgrade():
    op.drop_table("generated_artifacts")
    op.drop_table("evidence_items")
    op.drop_table("answers")
    op.drop_table("assessments")
    op.drop_table("projects")
