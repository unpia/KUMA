"""Репозиторий шаблонов регулярных операций."""

from sqlalchemy import select

from app.models.recurring_template import RecurringTemplate
from app.repositories.base import BaseRepository


class RecurringTemplateRepository(BaseRepository[RecurringTemplate]):
    """SQL-запросы по таблице recurring_templates."""

    model = RecurringTemplate

    def list(
        self,
        *,
        only_active: bool = False,
        account_id: int | None = None,
    ) -> list[RecurringTemplate]:
        stmt = select(RecurringTemplate)
        if only_active:
            stmt = stmt.where(RecurringTemplate.is_active.is_(True))
        if account_id is not None:
            stmt = stmt.where(RecurringTemplate.account_id == account_id)
        stmt = stmt.order_by(RecurringTemplate.next_run_date, RecurringTemplate.id)
        return list(self.db.execute(stmt).scalars().all())
