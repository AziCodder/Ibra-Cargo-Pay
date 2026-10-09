from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.payment import Payment
from app.models.payment_request import PaymentRequest
from app.models.payment_request_item import PaymentRequestItem
from app.schemas.open_payment import OpenPaymentListOut, OpenPaymentOut

router = APIRouter(prefix="/api/open-payments", tags=["open-payments"])


@router.get("", response_model=OpenPaymentListOut)
async def list_open_payments(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OpenPaymentListOut:
    """Все заявки на оплату, которые ещё не закрыты (оплачено < к оплате).

    Оплачено считается только по confirmed платежам — так же, как остаток
    в payment_requests._compute_remaining.
    """
    paid_sq = (
        select(
            Payment.payment_request_id.label("req_id"),
            func.coalesce(func.sum(Payment.amount), 0).label("paid_total"),
        )
        .where(Payment.status == "confirmed")
        .group_by(Payment.payment_request_id)
        .subquery()
    )
    paid_col = func.coalesce(paid_sq.c.paid_total, 0)

    result = await db.execute(
        select(PaymentRequest, paid_col.label("paid"))
        .outerjoin(paid_sq, PaymentRequest.id == paid_sq.c.req_id)
        .where(PaymentRequest.total_amount - paid_col > 0)
        .options(
            selectinload(PaymentRequest.project),
            selectinload(PaymentRequest.items).selectinload(
                PaymentRequestItem.project_item
            ),
        )
        # Сначала срочные и с ближайшим сроком, затем новые
        .order_by(
            PaymentRequest.due_date.asc().nulls_last(),
            PaymentRequest.created_at.desc(),
        )
    )

    items: list[OpenPaymentOut] = []
    for req, paid in result.all():
        paid_amount = Decimal(str(paid))
        items.append(
            OpenPaymentOut(
                id=req.id,
                project_id=req.project_id,
                project_number=req.project.project_number,
                project_name=req.project.name,
                item_names=[
                    pri.project_item.name
                    if pri.project_item
                    else f"#{pri.project_item_id}"
                    for pri in req.items
                ],
                currency=req.currency,
                total_amount=req.total_amount,
                paid_amount=paid_amount,
                remaining_amount=req.total_amount - paid_amount,
                due_date=req.due_date,
                priority=req.priority,
                created_at=req.created_at,
            )
        )
    return OpenPaymentListOut(items=items, total=len(items))
