from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel


class OpenPaymentOut(BaseModel):
    """Незакрытая заявка на оплату (оплачено меньше, чем к оплате)."""

    id: int
    project_id: int
    project_number: int
    project_name: str
    item_names: list[str]
    currency: str
    total_amount: Decimal  # сумма к оплате
    paid_amount: Decimal  # фактически оплачено (confirmed)
    remaining_amount: Decimal
    due_date: date | None = None
    priority: str
    created_at: datetime


class OpenPaymentListOut(BaseModel):
    items: list[OpenPaymentOut]
    total: int
