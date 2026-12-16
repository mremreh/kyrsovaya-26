import calendar
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple
from .database import Database
from .models import (
    AgroPreparation,
    CalendarDay,
    DailyTreatmentItem,
    DayStatus,
    TreatmentCategory,
    WithdrawalAlert,
)


class AgroService:
    """Бизнес-логика учета применения ветеринарных препаратов и СЗР в АПК."""

    def __init__(self, db: Database):
        self.db = db

    # --- Управление препаратами и схемами обработки ---

    def list_preparations(
        self, category_filter: Optional[TreatmentCategory] = None
    ) -> List[AgroPreparation]:
        return self.db.get_all_preparations(
            include_deleted=False, category_filter=category_filter
        )

    def add_preparation(self, prep: AgroPreparation) -> int:
        prep.treatment_times = self._normalize_times(prep.treatment_times)
        return self.db.insert_preparation(prep)

    def edit_preparation(self, updated_prep: AgroPreparation):
        """Изменяет схему обработки с сегодняшнего дня, сохраняя прошлую историю."""
        old_prep = self.db.get_preparation(updated_prep.id)
        if not old_prep:
            return

        today = date.today()
        # 1. Фиксируем все невыполненные прошлые обработки по старому правилу до вчерашнего дня
        self._freeze_past_logs(old_prep, until_date=today - timedelta(days=1))

        # 2. Удаляем невыполненные логи начиная с сегодня, чтобы перестроить расписание
        with self.db.conn:
            self.db.conn.execute(
                "DELETE FROM treatment_logs WHERE prep_id = ? AND treatment_date >= ? AND is_done = 0",
                (old_prep.id, today.isoformat()),
            )

        # 3. Если дата начала была в прошлом, переносим старт нового правила на сегодня
        if updated_prep.start_date < today:
            updated_prep.start_date = today

        updated_prep.treatment_times = self._normalize_times(updated_prep.treatment_times)
        self.db.update_preparation(updated_prep)

    def toggle_pause(self, prep_id: int):
        """Приостанавливает или возобновляет схему обработки без потери истории."""
        prep = self.db.get_preparation(prep_id)
        if not prep:
            return

        today = date.today()
        if not prep.is_paused:
            self._freeze_past_logs(prep, until_date=today - timedelta(days=1))
            with self.db.conn:
                self.db.conn.execute(
                    "DELETE FROM treatment_logs WHERE prep_id = ? AND treatment_date >= ? AND is_done = 0",
                    (prep.id, today.isoformat()),
                )
            prep.is_paused = True
        else:
            if prep.start_date < today:
                prep.start_date = today
            prep.is_paused = False

        self.db.update_preparation(prep)

    def delete_preparation(self, prep_id: int):
        """Мягкое удаление: скрывает схему из списка и будущих дней, сохраняя журнал в истории."""
        prep = self.db.get_preparation(prep_id)
        if not prep:
            return

        today = date.today()
        self._freeze_past_logs(prep, until_date=today - timedelta(days=1))
        with self.db.conn:
            self.db.conn.execute(
                "DELETE FROM treatment_logs WHERE prep_id = ? AND treatment_date >= ? AND is_done = 0",
                (prep.id, today.isoformat()),
            )
            self.db.conn.execute(
                "UPDATE preparations SET is_deleted = 1 WHERE id = ?",
                (prep_id,),
            )

    def _freeze_past_logs(self, prep: AgroPreparation, until_date: date):
        if prep.is_paused or prep.is_deleted or until_date < prep.start_date:
            return

        end_limit = min(until_date, prep.end_date) if prep.end_date else until_date
        cur_date = prep.start_date
        with self.db.conn:
            while cur_date <= end_limit:
                if prep.matches_date(cur_date):
                    for t in prep.treatment_times:
                        self.db.conn.execute(
                            """
                            INSERT OR IGNORE INTO treatment_logs
                            (prep_id, treatment_date, treatment_time, prep_name, category,
                             target_object, dosage_info, withdrawal_days, responsible, note, is_done)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                            """,
                            (
                                prep.id,
                                cur_date.isoformat(),
                                t,
                                prep.name,
                                prep.category.value,
                                prep.target_object,
                                prep.format_dosage(),
                                prep.withdrawal_days,
                                prep.responsible,
                                prep.note,
                            ),
                        )
                cur_date += timedelta(days=1)

    @staticmethod
    def _normalize_times(times: List[str]) -> List[str]:
        cleaned = []
        for t in times:
            parts = t.strip().split(":")
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                h, m = int(parts[0]), int(parts[1])
                if 0 <= h <= 23 and 0 <= m <= 59:
                    cleaned.append(f"{h:02d}:{m:02d}")
        return sorted(set(cleaned)) or ["08:00"]

    # --- Чеклист обработок дня ---

    def get_day_treatments(
        self,
        target_date: date,
        category_filter: Optional[TreatmentCategory] = None,
    ) -> List[DailyTreatmentItem]:
        date_str = target_date.isoformat()
        items_map: Dict[Tuple[int, str], DailyTreatmentItem] = {}

        # 1. Сохраненные записи журнала (история + выполненные/зафиксированные отметки)
        query = "SELECT * FROM treatment_logs WHERE treatment_date = ?"
        params: List[str] = [date_str]
        if category_filter is not None:
            query += " AND category = ?"
            params.append(category_filter.value)

        rows = self.db.conn.execute(query, params).fetchall()
        for r in rows:
            key = (r["prep_id"], r["treatment_time"])
            items_map[key] = DailyTreatmentItem(
                prep_id=r["prep_id"],
                treatment_date=target_date,
                time_str=r["treatment_time"],
                prep_name=r["prep_name"],
                category=TreatmentCategory(r["category"]),
                target_object=r["target_object"],
                dosage_info=r["dosage_info"],
                withdrawal_days=int(r["withdrawal_days"] or 0),
                responsible=r["responsible"] or "",
                note=r["note"] or "",
                is_done=bool(r["is_done"]),
            )

        # 2. Виртуальные плановые обработки из активных (не на паузе) схем
        active_preps = [
            p
            for p in self.db.get_all_preparations(category_filter=category_filter)
            if not p.is_paused
        ]
        for prep in active_preps:
            if prep.matches_date(target_date):
                for t in prep.treatment_times:
                    key = (prep.id, t)
                    if key not in items_map:
                        items_map[key] = DailyTreatmentItem(
                            prep_id=prep.id,
                            treatment_date=target_date,
                            time_str=t,
                            prep_name=prep.name,
                            category=prep.category,
                            target_object=prep.target_object,
                            dosage_info=prep.format_dosage(),
                            withdrawal_days=prep.withdrawal_days,
                            responsible=prep.responsible,
                            note=prep.note,
                            is_done=False,
                        )

        return sorted(items_map.values(), key=lambda x: (x.time_str, x.prep_name))

    def set_treatment_status(self, item: DailyTreatmentItem, is_done: bool):
        with self.db.conn:
            self.db.conn.execute(
                """
                INSERT INTO treatment_logs
                (prep_id, treatment_date, treatment_time, prep_name, category,
                 target_object, dosage_info, withdrawal_days, responsible, note, is_done)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(prep_id, treatment_date, treatment_time)
                DO UPDATE SET is_done = excluded.is_done
                """,
                (
                    item.prep_id,
                    item.treatment_date.isoformat(),
                    item.time_str,
                    item.prep_name,
                    item.category.value,
                    item.target_object,
                    item.dosage_info,
                    item.withdrawal_days,
                    item.responsible,
                    item.note,
                    1 if is_done else 0,
                ),
            )

    # --- Календарь месяца и аналитика ---

    def get_month_grid(
        self,
        year: int,
        month: int,
        category_filter: Optional[TreatmentCategory] = None,
    ) -> List[List[CalendarDay]]:
        cal = calendar.Calendar(firstweekday=0)
        month_weeks = cal.monthdatescalendar(year, month)
        today = date.today()

        grid: List[List[CalendarDay]] = []
        for week in month_weeks:
            row: List[CalendarDay] = []
            for d in week:
                if d.month != month:
                    row.append(CalendarDay(date=None, day_number=None, status=DayStatus.NONE))
                else:
                    treatments = self.get_day_treatments(d, category_filter=category_filter)
                    status = self._calc_day_status(d, today, treatments)
                    done_count = sum(1 for t in treatments if t.is_done)
                    row.append(
                        CalendarDay(
                            date=d,
                            day_number=d.day,
                            status=status,
                            is_today=(d == today),
                            total_count=len(treatments),
                            done_count=done_count,
                        )
                    )
            grid.append(row)
        return grid

    @staticmethod
    def _calc_day_status(
        d: date, today: date, treatments: List[DailyTreatmentItem]
    ) -> DayStatus:
        if not treatments:
            return DayStatus.NONE
        total = len(treatments)
        done = sum(1 for item in treatments if item.is_done)

        if done == total:
            return DayStatus.ALL_DONE
        if done > 0:
            return DayStatus.PARTIAL
        if d >= today:
            return DayStatus.PLANNED
        return DayStatus.MISSED

    def get_active_withdrawals(
        self,
        reference_date: Optional[date] = None,
        category_filter: Optional[TreatmentCategory] = None,
    ) -> List[WithdrawalAlert]:
        """Возвращает действующие сроки ожидания (каренция / до сбора урожая) по выполненным обработкам."""
        ref_date = reference_date or date.today()
        query = """
            SELECT
                prep_id,
                prep_name,
                category,
                target_object,
                MAX(treatment_date) AS last_date,
                MAX(withdrawal_days) AS w_days
            FROM treatment_logs
            WHERE is_done = 1 AND withdrawal_days > 0
        """
        params: List[str] = []
        if category_filter is not None:
            query += " AND category = ?"
            params.append(category_filter.value)
        query += " GROUP BY prep_id, target_object"

        rows = self.db.conn.execute(query, params).fetchall()
        alerts: List[WithdrawalAlert] = []
        for r in rows:
            last_d = date.fromisoformat(r["last_date"])
            w_days = int(r["w_days"])
            safe_d = last_d + timedelta(days=w_days)
            remaining = (safe_d - ref_date).days
            if remaining > 0:
                alerts.append(
                    WithdrawalAlert(
                        prep_id=r["prep_id"],
                        prep_name=r["prep_name"],
                        category=TreatmentCategory(r["category"]),
                        target_object=r["target_object"],
                        last_treatment_date=last_d,
                        withdrawal_days=w_days,
                        safe_date=safe_d,
                        days_remaining=remaining,
                    )
                )

        alerts.sort(key=lambda a: a.days_remaining)
        return alerts

    def get_month_summary(
        self,
        year: int,
        month: int,
        category_filter: Optional[TreatmentCategory] = None,
    ) -> Dict[str, int]:
        """Сводка по обработкам за выбранный месяц."""
        grid = self.get_month_grid(year, month, category_filter=category_filter)
        today = date.today()
        total = 0
        done = 0
        missed = 0
        for week in grid:
            for cell in week:
                if cell.date is None:
                    continue
                total += cell.total_count
                done += cell.done_count
                if cell.date < today:
                    missed += cell.total_count - cell.done_count
        active_w = len(self.get_active_withdrawals(today, category_filter=category_filter))
        pct = int(round((done / total) * 100)) if total > 0 else 0
        return {
            "total": total,
            "done": done,
            "missed": missed,
            "pct": pct,
            "active_withdrawals": active_w,
        }
