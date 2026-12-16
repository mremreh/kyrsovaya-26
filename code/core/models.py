from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import List, Optional

WEEKDAY_NAMES = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


class DayStatus(Enum):
    NONE = "none"           # Нет запланированных обработок
    ALL_DONE = "all_done"   # Зеленый: все обработки выполнены
    PARTIAL = "partial"     # Оранжевый: выполнено частично
    MISSED = "missed"       # Красный: просрочено / пропущено
    PLANNED = "planned"     # Синий: запланировано


class TreatmentCategory(Enum):
    VET = "vet"   # Ветеринарный препарат (животноводство)
    SZR = "szr"   # Средство защиты растений (растениеводство)


class RecurrenceType(Enum):
    ONCE = "once"           # Однократная обработка
    DAILY = "daily"         # Ежедневно
    INTERVAL = "interval"   # Каждые N дней
    WEEKLY = "weekly"       # По дням недели


CATEGORY_LABELS = {
    TreatmentCategory.VET: "Ветеринария",
    TreatmentCategory.SZR: "СЗР (Растения)",
}

CATEGORY_SHORT_LABELS = {
    TreatmentCategory.VET: "ВЕТ",
    TreatmentCategory.SZR: "СЗР",
}

VET_UNITS = ["мл", "мл/гол", "мг/кг", "г", "г/л", "доза", "ЕД"]
SZR_UNITS = ["л/га", "кг/га", "мл/10л", "г/10л", "л", "кг"]
ALL_UNITS = VET_UNITS + [u for u in SZR_UNITS if u not in VET_UNITS]

VET_FORMS = [
    "Инъекция",
    "Суспензия",
    "Порошок (с кормом)",
    "Вакцина",
    "Спрей / Наружное",
    "Таблетки / Болюс",
]
SZR_FORMS = [
    "Гербицид",
    "Фунгицид",
    "Инсектицид",
    "Протравитель",
    "Регулятор роста",
    "Биопрепарат",
]
ALL_FORMS = VET_FORMS + SZR_FORMS


def get_units_for_category(category: TreatmentCategory) -> List[str]:
    """Возвращает список единиц дозировки/расхода для выбранного направления."""
    return VET_UNITS if category == TreatmentCategory.VET else SZR_UNITS


def get_forms_for_category(category: TreatmentCategory) -> List[str]:
    """Возвращает список форм/типов препаратов для выбранного направления."""
    return VET_FORMS if category == TreatmentCategory.VET else SZR_FORMS


@dataclass
class AgroPreparation:
    """Схема применения ветеринарного препарата или средства защиты растений (СЗР)."""

    id: Optional[int]
    name: str
    category: TreatmentCategory
    target_object: str        # Объект обработки: группа животных или поле/культура
    dosage: float
    unit: str
    form: str                 # Форма выпуска или класс СЗР
    withdrawal_days: int = 0  # Срок ожидания (каренция / дней до сбора урожая)
    responsible: str = ""     # Ответственный ветврач или агроном
    note: str = ""
    rule_type: RecurrenceType = RecurrenceType.DAILY
    interval_days: int = 1
    weekdays: List[int] = field(default_factory=list)   # 0=Пн ... 6=Вс
    treatment_times: List[str] = field(default_factory=lambda: ["08:00"])
    start_date: date = field(default_factory=date.today)
    end_date: Optional[date] = None
    is_paused: bool = False
    is_deleted: bool = False

    def matches_date(self, target_date: date) -> bool:
        """Проверяет, запланирована ли обработка по данному правилу на target_date."""
        if target_date < self.start_date:
            return False
        if self.end_date and target_date > self.end_date:
            return False

        if self.rule_type == RecurrenceType.ONCE:
            return target_date == self.start_date
        if self.rule_type == RecurrenceType.DAILY:
            return True
        if self.rule_type == RecurrenceType.INTERVAL:
            delta = (target_date - self.start_date).days
            return delta % max(1, self.interval_days) == 0
        if self.rule_type == RecurrenceType.WEEKLY:
            return target_date.weekday() in self.weekdays
        return False

    def format_dosage(self) -> str:
        val = int(self.dosage) if self.dosage.is_integer() else self.dosage
        return f"{val} {self.unit} ({self.form})"

    def format_schedule(self) -> str:
        times = ", ".join(self.treatment_times)
        if self.rule_type == RecurrenceType.ONCE:
            rule_str = f"Однократно ({self.start_date.strftime('%d.%m.%Y')})"
        elif self.rule_type == RecurrenceType.DAILY:
            rule_str = "Ежедневно"
        elif self.rule_type == RecurrenceType.INTERVAL:
            rule_str = f"Каждые {self.interval_days} дн."
        else:
            days = ", ".join(WEEKDAY_NAMES[d] for d in sorted(self.weekdays))
            rule_str = f"По дням: {days or 'не выбраны'}"
        return f"{rule_str} • {times}"

    def format_withdrawal(self) -> str:
        if self.withdrawal_days <= 0:
            return "Без срока ожидания"
        prefix = "Каренция" if self.category == TreatmentCategory.VET else "До уборки"
        return f"{prefix}: {self.withdrawal_days} дн."


@dataclass
class DailyTreatmentItem:
    """Элемент чеклиста обработок на конкретную дату и время."""

    prep_id: int
    treatment_date: date
    time_str: str
    prep_name: str
    category: TreatmentCategory
    target_object: str
    dosage_info: str
    withdrawal_days: int
    responsible: str
    note: str
    is_done: bool


@dataclass
class WithdrawalAlert:
    """Активный период ожидания (каренция в животноводстве или срок до уборки в растениеводстве)."""

    prep_id: int
    prep_name: str
    category: TreatmentCategory
    target_object: str
    last_treatment_date: date
    withdrawal_days: int
    safe_date: date
    days_remaining: int


@dataclass
class CalendarDay:
    """Ячейка календарной сетки месяца."""

    date: Optional[date]
    day_number: Optional[int]
    status: DayStatus
    is_today: bool = False
    total_count: int = 0
    done_count: int = 0
