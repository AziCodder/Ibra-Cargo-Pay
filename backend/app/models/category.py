from __future__ import annotations

from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Index, String, Table, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

# Связь проект ↔ категории (many-to-many). Лимит «до 3 категорий на проект»
# проверяется в API, не в БД.
project_categories = Table(
    "project_categories",
    Base.metadata,
    Column(
        "project_id",
        ForeignKey("projects.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "category_id",
        ForeignKey("categories.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Index("idx_project_categories_category_id", "category_id"),
)


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        # Уникальность названия без учёта регистра
        Index("uq_categories_name_lower", text("lower(name)"), unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
