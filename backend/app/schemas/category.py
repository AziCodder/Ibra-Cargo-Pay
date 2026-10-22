from pydantic import BaseModel, field_validator

# Максимум категорий у одного проекта (требование заказчика)
MAX_CATEGORIES_PER_PROJECT = 3


class CategoryCreate(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Название категории не может быть пустым")
        if len(v) > 100:
            raise ValueError("Название категории не длиннее 100 символов")
        return v


class CategoryUpdate(CategoryCreate):
    """Переименование: те же правила для названия, что и при создании."""


class UncategorizedOut(BaseModel):
    """Сколько проектов не имеют ни одной категории (вкладка «Без категорий»)."""

    project_count: int = 0


class CategoryBrief(BaseModel):
    id: int
    name: str

    model_config = {"from_attributes": True}


class CategoryOut(CategoryBrief):
    project_count: int = 0
