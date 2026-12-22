import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def new_id() -> str:
    return uuid.uuid4().hex


def now() -> datetime:
    return datetime.now(timezone.utc)


def user_fk() -> Mapped[str]:
    return mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)


def plan_fk() -> Mapped[int]:
    return mapped_column(ForeignKey("study_plans.id", ondelete="CASCADE"), nullable=False)


def timestamp() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), default=now, nullable=False)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(Text)
    google_sub: Mapped[str | None] = mapped_column(String(64), unique=True)
    # Raising this number signs the user out everywhere.
    token_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    coins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = timestamp()


class StudyPlan(Base):
    __tablename__ = "study_plans"
    __table_args__ = (Index("ix_study_plans_user", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = user_fk()
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    exam_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    daily_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    topics: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    days: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = timestamp()


class MaterialChunk(Base):
    """A searchable passage from a syllabus, notes, or an earlier academic chat."""

    __tablename__ = "material_chunks"
    __table_args__ = (Index("ix_material_chunks_plan", "plan_id", "kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = user_fk()
    plan_id: Mapped[int] = plan_fk()
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = timestamp()


Index(
    "ix_material_chunks_search",
    func.to_tsvector(text("'english'"), MaterialChunk.content),
    postgresql_using="gin",
).ddl_if(dialect="postgresql")


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"
    __table_args__ = (Index("ix_quiz_questions_pool", "plan_id", "topic", "subtopic", "served"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = user_fk()
    plan_id: Mapped[int] = plan_fk()
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    subtopic: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(8), nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False)
    correct_answer: Mapped[str] = mapped_column(String(1), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    # "checked": a second model solved it and agreed. "unchecked": the check could not run. "bank": hand-written.
    source: Mapped[str] = mapped_column(String(12), nullable=False)
    # Questions are generated in batches; the unserved ones make the next quiz instant.
    served: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = timestamp()


class QuizRun(Base):
    __tablename__ = "quiz_runs"
    __table_args__ = (Index("ix_quiz_runs_plan", "plan_id", "kind", "finished_at"), Index("ix_quiz_runs_user", "user_id"))

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = user_fk()
    plan_id: Mapped[int] = plan_fk()
    kind: Mapped[str] = mapped_column(String(10), nullable=False)  # daily | revision
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    subtopic: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    total: Mapped[int] = mapped_column(Integer, nullable=False)
    correct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    score: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    coins_earned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = timestamp()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class QuizAnswer(Base):
    """One question inside one run. The answer stays empty until the learner commits to it."""

    __tablename__ = "quiz_answers"
    __table_args__ = (UniqueConstraint("run_id", "question_id"), Index("ix_quiz_answers_plan", "plan_id", "answered_at"))

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("quiz_runs.id", ondelete="CASCADE"), nullable=False)
    question_id: Mapped[str] = mapped_column(ForeignKey("quiz_questions.id", ondelete="CASCADE"), index=True, nullable=False)
    plan_id: Mapped[int] = plan_fk()
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    selected: Mapped[str | None] = mapped_column(String(1))
    is_correct: Mapped[bool | None] = mapped_column(Boolean)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReviewCard(Base):
    """Spaced repetition for a question the learner has missed at least once."""

    __tablename__ = "review_cards"
    __table_args__ = (UniqueConstraint("plan_id", "question_id"), Index("ix_review_cards_due", "plan_id", "due_on"))

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = plan_fk()
    question_id: Mapped[str] = mapped_column(ForeignKey("quiz_questions.id", ondelete="CASCADE"), index=True, nullable=False)
    box: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    misses: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    due_on: Mapped[date | None] = mapped_column(Date)  # empty once mastered


class TaskCompletion(Base):
    __tablename__ = "task_completions"
    __table_args__ = (UniqueConstraint("plan_id", "task_date", "task_type"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = plan_fk()
    task_date: Mapped[date] = mapped_column(Date, nullable=False)
    task_type: Mapped[str] = mapped_column(String(10), nullable=False)


class StreakRecovery(Base):
    __tablename__ = "streak_recoveries"
    __table_args__ = (UniqueConstraint("plan_id", "recovered_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = plan_fk()
    recovered_date: Mapped[date] = mapped_column(Date, nullable=False)


class ChatThread(Base):
    __tablename__ = "chat_threads"
    __table_args__ = (Index("ix_chat_threads_user", "user_id", "updated_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = user_fk()
    mode: Mapped[str] = mapped_column(String(10), nullable=False)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = timestamp()
    updated_at: Mapped[datetime] = timestamp()


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (Index("ix_chat_messages_thread", "thread_id", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    thread_id: Mapped[str] = mapped_column(ForeignKey("chat_threads.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    attachments: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = timestamp()
