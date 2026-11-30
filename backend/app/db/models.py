from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    DateTime,
    Date,
    Text,
    JSON,
    ForeignKey,
)
from backend.app.db.session import Base


class Learner(Base):
    __tablename__ = "learners"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class Account(Base):
    __tablename__ = "accounts"

    learner_id = Column(Integer, ForeignKey("learners.id"), primary_key=True)
    username = Column(String(32), nullable=False, unique=True)
    display_name = Column(String(60), nullable=False)
    password_hash = Column(String(161), nullable=False)


class LoginSession(Base):
    __tablename__ = "login_sessions"

    token_hash = Column(String(64), primary_key=True)
    learner_id = Column(Integer, ForeignKey("accounts.learner_id"), nullable=False, index=True)
    expires_at = Column(DateTime, nullable=False, index=True)


class LearnerCategoryRating(Base):
    __tablename__ = "learner_category_ratings"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    learner_id = Column(Integer, ForeignKey("learners.id"), nullable=False, index=True)
    category = Column(String, nullable=False, index=True)
    r = Column(Float, default=1500.0, nullable=False)
    rd = Column(Float, default=350.0, nullable=False)
    sigma = Column(Float, default=0.06, nullable=False)
    last_period_date = Column(Date, nullable=True)


class ItemRating(Base):
    __tablename__ = "item_ratings"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    item_id = Column(String, unique=True, nullable=False, index=True)
    r = Column(Float, default=1500.0, nullable=False)
    rd = Column(Float, default=350.0, nullable=False)
    sigma = Column(Float, default=0.06, nullable=False)
    last_period_date = Column(Date, nullable=True)


class Attempt(Base):
    __tablename__ = "attempts"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    learner_id = Column(Integer, ForeignKey("learners.id"), nullable=False, index=True)
    item_id = Column(String, nullable=False, index=True)
    option_id = Column(String, nullable=False)
    correct = Column(Boolean, nullable=False)
    error_category = Column(String, nullable=True)
    ts = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    processed = Column(Boolean, default=False, nullable=False, index=True)


class LessonProgress(Base):
    __tablename__ = "lesson_progress"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    learner_id = Column(Integer, ForeignKey("learners.id"), nullable=False, index=True)
    lesson_id = Column(String, nullable=False, index=True)
    completed = Column(Boolean, default=False, nullable=False)
    completed_at = Column(DateTime, nullable=True)


class Concept(Base):
    __tablename__ = "concepts"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    domain = Column(String, default="grammar", nullable=False)
    jlpt_level = Column(Integer, default=5, nullable=False)
    prerequisites = Column(JSON, default=list, nullable=False)
    error_categories = Column(JSON, default=list, nullable=False)


class Lesson(Base):
    __tablename__ = "lessons"

    id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    examples = Column(JSON, default=list, nullable=False)
    concept_ids = Column(JSON, default=list, nullable=False)
    order = Column(Integer, default=0, nullable=False, index=True)


class Item(Base):
    __tablename__ = "items"

    id = Column(String, primary_key=True, index=True)
    lesson_id = Column(String, nullable=False, index=True)
    concept_id = Column(String, nullable=False, index=True)
    primary_error_category = Column(String, nullable=False)
    question_type = Column(String, default="mcq", nullable=False)
    prompt = Column(Text, nullable=False)
    options = Column(JSON, nullable=False)
    correct_option_id = Column(String, nullable=False)
    explanation = Column(Text, nullable=False)
    est_seconds = Column(Integer, default=30, nullable=False)
    template_id = Column(String, nullable=False, index=True)
