from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import case, delete as sa_delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.permissions import ensure_project_access
from app.models.payment import Payment
from app.models.payment_request import PaymentRequest
from app.models.category import Category
from app.models.payment_request_item import PaymentRequestItem
from app.models.project import Project
from app.models.project_item import ProjectItem
from app.models.project_order import ProjectOrder
from app.schemas.project import (
    CurrencySummary,
    ProjectCreate,
    ProjectListOut,
    ProjectOut,
    ProjectReorderIn,
    ProjectSummary,
    ProjectUpdate,
)
from app.services import audit_service, export_service

router = APIRouter(prefix="/api/projects", tags=["projects"])


async def _load_categories(category_ids: list[int], db: AsyncSession) -> list[Category]:
    """Загрузить категории по id; 400, если какой-то из них не существует."""
    if not category_ids:
        return []
    result = await db.execute(select(Category).where(Category.id.in_(category_ids)))
    found = {c.id: c for c in result.scalars().all()}
    missing = [cid for cid in category_ids if cid not in found]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Категории не найдены: {sorted(missing)}",
        )
    return [found[cid] for cid in category_ids]


def _project_snapshot(project: Project) -> dict:
    """Снимок проекта для журнала: поля + названия категорий."""
    snap = audit_service.entity_snapshot(project)
    snap["categories"] = sorted(c.name for c in project.categories)
    return snap


@router.get("", response_model=ProjectListOut)
async def list_projects(
    status: str | None = None,
    category_id: int | None = None,
    uncategorized: bool = False,
    sort_by: Literal["name", "created_at", "manual"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    page: int = 1,
    page_size: int = 50,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectListOut:
    query = select(Project).options(selectinload(Project.client))

    if status in ("active", "closed"):
        query = query.where(Project.status == status)

    if uncategorized and category_id is not None:
        # `status` в этой функции — параметр запроса и затеняет модуль fastapi.status
        raise HTTPException(
            status_code=400,
            detail="Фильтры category_id и uncategorized взаимоисключающие",
        )
    if category_id is not None:
        query = query.where(Project.categories.any(Category.id == category_id))
    elif uncategorized:
        query = query.where(~Project.categories.any())

    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()

    if sort_by == "manual":
        # Ручной порядок ПЕРСОНАЛЬНЫЙ: позиция текущего пользователя.
        # Непереставленные проекты идут после — по глобальному sort_order.
        ordered = query.outerjoin(
            ProjectOrder,
            (ProjectOrder.project_id == Project.id)
            & (ProjectOrder.user_id == current_user.id),
        ).order_by(
            case((ProjectOrder.position.is_(None), 1), else_=0),
            ProjectOrder.position.asc(),
            Project.sort_order.asc(),
            Project.id.asc(),
        )
    else:
        sort_col = Project.name if sort_by == "name" else Project.created_at
        order = sort_col.asc() if sort_order == "asc" else sort_col.desc()
        ordered = query.order_by(order)

    offset = (page - 1) * page_size
    result = await db.execute(ordered.offset(offset).limit(page_size))
    projects = result.scalars().all()

    return ProjectListOut(
        items=[ProjectOut.model_validate(p) for p in projects],
        total=total,
    )


@router.post("/reorder", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def reorder_projects(
    data: ProjectReorderIn,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Применить ручной порядок проектов.

    Принимает список id проектов (обычно — текущий видимый список) в нужном
    порядке и проставляет sort_order = индекс. Не сериализует ответ: после
    commit ORM-объекты протухают (MissingGreenlet), фронтенд перезапрашивает список.
    """
    result = await db.execute(
        select(Project).where(Project.id.in_(data.project_ids))
    )
    projects_by_id = {p.id: p for p in result.scalars().all()}

    missing = set(data.project_ids) - set(projects_by_id.keys())
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Проекты не найдены: {sorted(missing)}",
        )

    # Порядок персональный: пишем позиции только текущему пользователю.
    await db.execute(
        sa_delete(ProjectOrder).where(
            ProjectOrder.user_id == current_user.id,
            ProjectOrder.project_id.in_(data.project_ids),
        )
    )
    for index, project_id in enumerate(data.project_ids):
        db.add(
            ProjectOrder(
                user_id=current_user.id,
                project_id=project_id,
                position=index,
            )
        )

    await db.flush()
    await audit_service.log_action(
        db,
        user_id=current_user.id,
        action="updated",
        entity_type="project",
        entity_id=0,
        after={"reordered": data.project_ids},
    )
    await db.commit()


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_project(
    data: ProjectCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectOut:
    categories = await _load_categories(data.category_ids, db)
    project = Project(
        name=data.name,
        description=data.description,
        status=data.status,
        categories=categories,
    )
    db.add(project)
    await db.flush()

    await audit_service.log_action(
        db,
        user_id=current_user.id,
        action="created",
        entity_type="project",
        entity_id=project.id,
        after=_project_snapshot(project),
    )

    await db.commit()
    await db.refresh(project)

    result = await db.execute(
        select(Project)
        .where(Project.id == project.id)
        .options(selectinload(Project.client))
    )
    return ProjectOut.model_validate(result.scalar_one())


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(
    project_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectOut:
    project = await ensure_project_access(project_id, current_user, db)
    result = await db.execute(
        select(Project)
        .where(Project.id == project.id)
        .options(selectinload(Project.client))
    )
    return ProjectOut.model_validate(result.scalar_one())


@router.put("/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: int,
    data: ProjectUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectOut:
    project = await ensure_project_access(project_id, current_user, db)
    before = _project_snapshot(project)

    if data.name is not None:
        project.name = data.name
    if data.description is not None:
        project.description = data.description
    if data.status is not None:
        project.status = data.status
    if data.category_ids is not None:
        project.categories = await _load_categories(data.category_ids, db)

    await db.flush()
    after = _project_snapshot(project)

    await audit_service.log_action(
        db,
        user_id=current_user.id,
        action="updated",
        entity_type="project",
        entity_id=project.id,
        before=before,
        after=after,
    )

    await db.commit()

    result = await db.execute(
        select(Project)
        .where(Project.id == project_id)
        .options(selectinload(Project.client))
    )
    return ProjectOut.model_validate(result.scalar_one())


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_project(
    project_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    project = await ensure_project_access(project_id, current_user, db)

    req_count = await db.execute(
        select(func.count()).where(PaymentRequest.project_id == project_id)
    )
    if req_count.scalar_one() > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Нельзя удалить проект: у него есть заявки на оплату",
        )

    before = audit_service.entity_snapshot(project)
    project_id_snapshot = project.id
    await db.delete(project)

    await audit_service.log_action(
        db,
        user_id=current_user.id,
        action="deleted",
        entity_type="project",
        entity_id=project_id_snapshot,
        before=before,
    )

    await db.commit()


@router.get("/{project_id}/summary", response_model=ProjectSummary)
async def get_project_summary(
    project_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProjectSummary:
    await ensure_project_access(project_id, current_user, db)

    items_query = select(
        ProjectItem.currency,
        func.sum(ProjectItem.price * ProjectItem.quantity).label("total"),
        func.sum(
            ProjectItem.price * (ProjectItem.commission / 100) * ProjectItem.quantity
        ).label("commission"),
    ).where(ProjectItem.project_id == project_id).group_by(ProjectItem.currency)

    items_result = await db.execute(items_query)
    items_rows = items_result.all()

    paid_query = select(
        Payment.currency,
        func.sum(Payment.amount).label("paid"),
    ).join(
        PaymentRequest, Payment.payment_request_id == PaymentRequest.id
    ).where(
        PaymentRequest.project_id == project_id,
        Payment.status == "confirmed",
    ).group_by(Payment.currency)

    paid_result = await db.execute(paid_query)
    paid_rows = paid_result.all()
    paid_by_currency: dict[str, Decimal] = {
        row.currency: Decimal(str(row.paid)) for row in paid_rows
    }

    invoiced_query = (
        select(
            PaymentRequest.currency,
            func.coalesce(func.sum(PaymentRequestItem.amount), 0).label("invoiced"),
        )
        .join(PaymentRequestItem, PaymentRequestItem.payment_request_id == PaymentRequest.id)
        .where(PaymentRequest.project_id == project_id)
        .group_by(PaymentRequest.currency)
    )
    invoiced_result = await db.execute(invoiced_query)
    invoiced_by_currency: dict[str, Decimal] = {
        row.currency: Decimal(str(row.invoiced)) for row in invoiced_result.all()
    }

    currencies: list[CurrencySummary] = []
    for row in items_rows:
        currency = row.currency
        total = Decimal(str(row.total)) if row.total else Decimal("0")
        commission_val = Decimal(str(row.commission)) if row.commission else Decimal("0")
        paid = paid_by_currency.get(currency, Decimal("0"))
        invoiced = invoiced_by_currency.get(currency, Decimal("0"))
        remaining = total - paid

        summary = CurrencySummary(
            currency=currency,
            total=total,
            invoiced=invoiced,
            paid=paid,
            remaining=remaining,
            commission=commission_val,
        )
        currencies.append(summary)

    return ProjectSummary(currencies=currencies)


@router.get("/{project_id}/export")
async def export_project_excel(
    project_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    from io import BytesIO

    await ensure_project_access(project_id, current_user, db)

    is_admin = current_user.role == "admin"
    file_bytes = await export_service.generate_project_excel(
        db, project_id, is_admin=is_admin
    )

    project = await db.get(Project, project_id)
    filename = f"project_{project.project_number}.xlsx"
    return StreamingResponse(
        BytesIO(file_bytes),
        media_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
