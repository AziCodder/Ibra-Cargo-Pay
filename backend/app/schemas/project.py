from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.schemas.category import MAX_CATEGORIES_PER_PROJECT, CategoryBrief


def _validate_category_ids(v: list[int] | None) -> list[int] | None:
    if v is None:
        return v
    if len(set(v)) != len(v):
        raise ValueError("Категории не должны повторяться")
    if len(v) > MAX_CATEGORIES_PER_PROJECT:
        raise ValueError(
            f"У проекта может быть не более {MAX_CATEGORIES_PER_PROJECT} категорий"
        )
    return v


class ProjectReorderIn(BaseModel):
    """Новый порядок проектов: список id в нужном порядке."""

    project_ids: list[int] = Field(..., min_length=1)


class ProjectCreate(BaseModel):
    name: str
    description: str | None = None
    status: str = "active"
    category_ids: list[int] = Field(default_factory=list)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        if v not in ("active", "closed"):
            raise ValueError("Статус должен быть 'active' или 'closed'")
        return v

    @field_validator("category_ids")
    @classmethod
    def validate_category_ids(cls, v: list[int]) -> list[int]:
        return _validate_category_ids(v) or []


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    status: str | None = None
    # None — не менять категории; [] — снять все категории
    category_ids: list[int] | None = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str | None) -> str | None:
        if v is not None and v not in ("active", "closed"):
            raise ValueError("Статус должен быть 'active' или 'closed'")
        return v

    @field_validator("category_ids")
    @classmethod
    def validate_category_ids(cls, v: list[int] | None) -> list[int] | None:
        return _validate_category_ids(v)


class UserBrief(BaseModel):
    id: int
    full_name: str
    login: str

    model_config = {"from_attributes": True}


class ProjectOut(BaseModel):
    id: int
    project_number: int
    name: str
    description: str | None = None
    client_id: int | None = None
    client: UserBrief | None = None
    status: str
    categories: list[CategoryBrief] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProjectListOut(BaseModel):
    items: list[ProjectOut]
    total: int


class CurrencySummary(BaseModel):
    currency: str
    total: Decimal
    invoiced: Decimal = Decimal("0")   # выставлено счетов (сумма по заявкам)
    paid: Decimal
    remaining: Decimal
    commission: Decimal | None = None


class ProjectSummary(BaseModel):
    currencies: list[CurrencySummary]
