from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.category import Category, project_categories
from app.schemas.category import CategoryCreate, CategoryOut
from app.services import audit_service

router = APIRouter(prefix="/api/categories", tags=["categories"])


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
            status_code=status.HTTP_409_CONFLICT,
            detail="Категория с таким названием уже существует",
        )

    category = Category(name=data.name)
    db.add(category)
    try:
        await db.flush()
    except IntegrityError:
        # Гонка двух одновременных создателей: сработал уникальный индекс
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Категория с таким названием уже существует",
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
