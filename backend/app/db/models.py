import enum
import uuid
from sqlalchemy.types import TypeDecorator, CHAR
from datetime import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.db.base import Base


class AssessmentStatus(str, enum.Enum):
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    EXCLUDED = "EXCLUDED"


class AnswerValue(str, enum.Enum):
    YES = "YES"
    NO = "NO"
    UNKNOWN = "UNKNOWN"


class EvidenceStatus(str, enum.Enum):
    MISSING = "MISSING"
    UPLOADED = "UPLOADED"
    WAIVED = "WAIVED"


class ArtifactKind(str, enum.Enum):
    COMPLIANCE_CARD_JSON = "COMPLIANCE_CARD_JSON"
    COMPLIANCE_CARD_YAML = "COMPLIANCE_CARD_YAML"
    SCORE_REPORT = "SCORE_REPORT"


class GUID(TypeDecorator):
    """Platform-independent GUID/UUID type."""

    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(UUID(as_uuid=True))
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return value
        if isinstance(value, uuid.UUID):
            return str(value)
        return str(uuid.UUID(str(value)))

    def process_result_value(self, value, dialect):
        if value is None:
            return value
        return uuid.UUID(str(value))


class Project(Base):
    __tablename__ = "projects"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    assessments = relationship("Assessment", back_populates="project", cascade="all, delete-orphan")


class Assessment(Base):
    __tablename__ = "assessments"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    project_id = Column(GUID(), ForeignKey("projects.id"), nullable=False)
    questionnaire_type = Column(String(50), nullable=False)
    status = Column(Enum(AssessmentStatus), default=AssessmentStatus.IN_PROGRESS, nullable=False)
    current_question_id = Column(String(200), nullable=True)
    routing_trace = Column(JSON, default=list)
    summary = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    project = relationship("Project", back_populates="assessments")
    answers = relationship("Answer", back_populates="assessment", cascade="all, delete-orphan")
    evidence_items = relationship("EvidenceItem", back_populates="assessment", cascade="all, delete-orphan")
    artifacts = relationship("GeneratedArtifact", back_populates="assessment", cascade="all, delete-orphan")


class Answer(Base):
    __tablename__ = "answers"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    assessment_id = Column(GUID(), ForeignKey("assessments.id"), nullable=False)
    question_id = Column(String(200), nullable=False)
    answer = Column(Enum(AnswerValue), nullable=False)
    notes = Column(Text, nullable=True)
    ai_act_references = Column(JSON, default=list)
    evidence_required = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    assessment = relationship("Assessment", back_populates="answers")


class EvidenceItem(Base):
    __tablename__ = "evidence_items"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    assessment_id = Column(GUID(), ForeignKey("assessments.id"), nullable=False)
    question_id = Column(String(200), nullable=True)
    type_key = Column(String(100), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    filename = Column(String(255), nullable=True)
    storage_path = Column(String(500), nullable=True)
    status = Column(Enum(EvidenceStatus), default=EvidenceStatus.MISSING, nullable=False)
    meta = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    assessment = relationship("Assessment", back_populates="evidence_items")


class GeneratedArtifact(Base):
    __tablename__ = "generated_artifacts"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    assessment_id = Column(GUID(), ForeignKey("assessments.id"), nullable=False)
    kind = Column(Enum(ArtifactKind), nullable=False)
    format = Column(String(50), nullable=False)
    payload = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    assessment = relationship("Assessment", back_populates="artifacts")
