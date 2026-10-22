from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_admin
from app.models.category import Category, project_categories
from app.models.project import Project
from app.schemas.category import (
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
    UncategorizedOut,
)
from app.services import audit_service

router = APIRouter(prefix="/api/categories", tags=["categories"])

_DUPLICATE_DETAIL = "Категория с таким названием уже существует"


async def _project_count(category_id: int, db: AsyncSession) -> int:
    result = await db.execute(
        select(func.count()).where(project_categories.c.category_id == category_id)
    )
    return result.scalar_one()


async def _list_with_counts(db: AsyncSession) -> list[CategoryOut]:
    result = await db.execute(
        select(
            Category.id,
            Category.name,
            func.count(project_categories.c.project_id).label("project_count"),
        )
        .outerjoin(
            project_categories, project_categories.c.category_id == Category.id
        )
        .group_by(Category.id, Category.name)
        .order_by(func.lower(Category.name))
    )
    return [
        CategoryOut(id=r.id, name=r.name, project_count=r.project_count)
        for r in result.all()
    ]


@router.get("", response_model=list[CategoryOut])
async def list_categories(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[CategoryOut]:
    """Все категории с числом проектов в каждой (для левого меню)."""
    return await _list_with_counts(db)


@router.get("/uncategorized", response_model=UncategorizedOut)
async def count_uncategorized(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UncategorizedOut:
    """Число проектов без категорий (счётчик вкладки «Без категорий»)."""
    result = await db.execute(
        select(func.count()).select_from(Project).where(~Project.categories.any())
    )
    return UncategorizedOut(project_count=result.scalar_one())


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
async def create_category(
    data: CategoryCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CategoryOut:
    """Создать категорию. Доступно и админам, и клиентам."""
    exists = await db.execute(
        select(Category.id).where(func.lower(Category.name) == data.name.lower())
    )
    if exists.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=_DUPLICATE_DETAIL
        )

    category = Category(name=data.name)
    db.add(category)
    try:
        await db.flush()
    except IntegrityError:
        # Гонка двух одновременных создателей: сработал уникальный индекс
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=_DUPLICATE_DETAIL
        )

    await audit_service.log_action(
        db,
        user_id=current_user.id,
        action="created",
        entity_type="category",
        entity_id=category.id,
        after={"name": category.name},
    )
    await db.commit()
    return CategoryOut(id=category.id, name=category.name, project_count=0)


async def _get_or_404(category_id: int, db: AsyncSession) -> Category:
    category = await db.get(Category, category_id)
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Категория не найдена"
        )
    return category


@router.patch("/{category_id}", response_model=CategoryOut)
async def rename_category(
    category_id: int,
    data: CategoryUpdate,
    current_user=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> CategoryOut:
    """Переименовать категорию. Только админ.

    Проекты ссылаются на категорию по id, поэтому новое название сразу видно
    у всех проектов, где она выбрана.
    """
    category = await _get_or_404(category_id, db)

    clash = await db.execute(
        select(Category.id).where(
            func.lower(Category.name) == data.name.lower(),
            Category.id != category_id,
        )
    )
    if clash.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=_DUPLICATE_DETAIL
        )

    old_name = category.name
    category.name = data.name
    try:
        await db.flush()
    except IntegrityError:
        # Гонка с параллельным созданием/переименованием: сработал уникальный индекс
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=_DUPLICATE_DETAIL
        )

    await audit_service.log_action(
        db,
        user_id=current_user.id,
        action="updated",
        entity_type="category",
        entity_id=category_id,
        before={"name": old_name},
        after={"name": data.name},
    )
    project_count = await _project_count(category_id, db)
    await db.commit()
    return CategoryOut(id=category_id, name=data.name, project_count=project_count)


@router.delete(
    "/{category_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None
)
async def delete_category(
    category_id: int,
    current_user=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Удалить категорию. Только админ.

    Категория снимается со всех проектов (каскад по FK project_categories);
    сами проекты не затрагиваются.
    """
    category = await _get_or_404(category_id, db)
    before = {
        "name": category.name,
        "project_count": await _project_count(category_id, db),
    }

    await db.delete(category)
    await audit_service.log_action(
        db,
        user_id=current_user.id,
        action="deleted",
        entity_type="category",
        entity_id=category_id,
        before=before,
    )
    await db.commit()
