import sqlite3
from datetime import date, timedelta
from typing import List, Optional
from .models import AgroPreparation, RecurrenceType, TreatmentCategory


class Database:
    """Слой работы с SQLite для хранения схем обработок и журнала выполнения в АПК."""

    def __init__(self, db_path: str = "agro_tracker.db"):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.create_tables()

    def close(self):
        """Закрывает соединение с базой данных."""
        self.conn.close()

    def create_tables(self):
        with self.conn:
            # Проверка актуальности схемы журнала (при изменении структуры старой версии)
            cursor = self.conn.execute("PRAGMA table_info(treatment_logs)")
            cols = [row["name"] for row in cursor.fetchall()]
            if cols and ("prep_id" not in cols or "category" not in cols):
                self.conn.execute("DROP TABLE treatment_logs")

            cursor_prep = self.conn.execute("PRAGMA table_info(preparations)")
            prep_cols = [row["name"] for row in cursor_prep.fetchall()]
            if prep_cols and "target_object" not in prep_cols:
                self.conn.execute("DROP TABLE preparations")

            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS preparations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    target_object TEXT NOT NULL,
                    dosage REAL NOT NULL,
                    unit TEXT NOT NULL,
                    form TEXT NOT NULL,
                    withdrawal_days INTEGER DEFAULT 0,
                    responsible TEXT DEFAULT '',
                    note TEXT DEFAULT '',
                    rule_type TEXT NOT NULL,
                    interval_days INTEGER DEFAULT 1,
                    weekdays TEXT DEFAULT '',
                    treatment_times TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT,
                    is_paused INTEGER DEFAULT 0,
                    is_deleted INTEGER DEFAULT 0
                )
            """)

            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS treatment_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prep_id INTEGER NOT NULL,
                    treatment_date TEXT NOT NULL,
                    treatment_time TEXT NOT NULL,
                    prep_name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    target_object TEXT NOT NULL,
                    dosage_info TEXT NOT NULL,
                    withdrawal_days INTEGER DEFAULT 0,
                    responsible TEXT DEFAULT '',
                    note TEXT DEFAULT '',
                    is_done INTEGER DEFAULT 0,
                    UNIQUE(prep_id, treatment_date, treatment_time)
                )
            """)

    def seed_demo_data(self):
        """Добавляет демонстрационные схемы ветеринарных и СЗР обработок при первом запуске."""
        cur = self.conn.execute("SELECT COUNT(*) as cnt FROM preparations")
        if cur.fetchone()["cnt"] > 0:
            return

        today = date.today()
        d4 = today - timedelta(days=4)
        d3 = today - timedelta(days=3)
        d2 = today - timedelta(days=2)

        prep_vet_once = AgroPreparation(
            id=None,
            name="Ивермек 1%",
            category=TreatmentCategory.VET,
            target_object="КРС — молодняк, Секция №2 (45 гол.)",
            dosage=8.0,
            unit="мл/гол",
            form="Инъекция",
            withdrawal_days=28,
            responsible="Ветврач Соколов А.И.",
            note="Подкожно в область шеи, однократно против паразитов",
            rule_type=RecurrenceType.ONCE,
            treatment_times=["08:00"],
            start_date=d3,
        )

        prep_vet_daily = AgroPreparation(
            id=None,
            name="Мастиет Форте",
            category=TreatmentCategory.VET,
            target_object="КРС — дойное стадо, Группа Б (12 гол.)",
            dosage=1.0,
            unit="доза",
            form="Суспензия",
            withdrawal_days=4,
            responsible="Ветврач Соколов А.И.",
            note="Интрацистернально после утреннего и вечернего доения",
            rule_type=RecurrenceType.DAILY,
            treatment_times=["07:00", "19:00"],
            start_date=d4,
            end_date=today + timedelta(days=2),
        )

        prep_szr_interval = AgroPreparation(
            id=None,
            name="Абига-Пик",
            category=TreatmentCategory.SZR,
            target_object="Яблоневый сад — Квартал №3 (18 га)",
            dosage=4.8,
            unit="л/га",
            form="Фунгицид",
            withdrawal_days=20,
            responsible="Агроном Петрова Е.В.",
            note="Опрыскивание в безветренную погоду, расход жидкости 800 л/га",
            rule_type=RecurrenceType.INTERVAL,
            interval_days=10,
            treatment_times=["06:00"],
            start_date=d2,
        )

        prep_szr_weekly = AgroPreparation(
            id=None,
            name="Битоксибациллин",
            category=TreatmentCategory.SZR,
            target_object="Теплица №1 — Томаты (1.2 га)",
            dosage=3.0,
            unit="кг/га",
            form="Биопрепарат",
            withdrawal_days=5,
            responsible="Агроном Петрова Е.В.",
            note="Биозащита против совки и клеща, температура 18–26 °C",
            rule_type=RecurrenceType.WEEKLY,
            weekdays=[0, 3],
            treatment_times=["08:30"],
            start_date=d4,
        )

        id1 = self.insert_preparation(prep_vet_once)
        id2 = self.insert_preparation(prep_vet_daily)
        id3 = self.insert_preparation(prep_szr_interval)
        self.insert_preparation(prep_szr_weekly)

        # Прошлые отметки для наглядной индикации календаря и активных сроков ожидания
        with self.conn:
            # 4 дня назад — утренний и вечерний приемы выполнены полностью
            self.conn.execute(
                """
                INSERT INTO treatment_logs
                (prep_id, treatment_date, treatment_time, prep_name, category, target_object,
                 dosage_info, withdrawal_days, responsible, note, is_done)
                VALUES (?, ?, '07:00', ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    id2, d4.isoformat(), prep_vet_daily.name, prep_vet_daily.category.value,
                    prep_vet_daily.target_object, prep_vet_daily.format_dosage(),
                    prep_vet_daily.withdrawal_days, prep_vet_daily.responsible, prep_vet_daily.note,
                ),
            )
            self.conn.execute(
                """
                INSERT INTO treatment_logs
                (prep_id, treatment_date, treatment_time, prep_name, category, target_object,
                 dosage_info, withdrawal_days, responsible, note, is_done)
                VALUES (?, ?, '19:00', ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    id2, d4.isoformat(), prep_vet_daily.name, prep_vet_daily.category.value,
                    prep_vet_daily.target_object, prep_vet_daily.format_dosage(),
                    prep_vet_daily.withdrawal_days, prep_vet_daily.responsible, prep_vet_daily.note,
                ),
            )
            # 3 дня назад — разовая инъекция Ивермека выполнена (запускает каренцию 28 дн.)
            self.conn.execute(
                """
                INSERT INTO treatment_logs
                (prep_id, treatment_date, treatment_time, prep_name, category, target_object,
                 dosage_info, withdrawal_days, responsible, note, is_done)
                VALUES (?, ?, '08:00', ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    id1, d3.isoformat(), prep_vet_once.name, prep_vet_once.category.value,
                    prep_vet_once.target_object, prep_vet_once.format_dosage(),
                    prep_vet_once.withdrawal_days, prep_vet_once.responsible, prep_vet_once.note,
                ),
            )
            # 2 дня назад — опрыскивание СЗР Абига-Пик выполнено (запускает срок до уборки 20 дн.)
            self.conn.execute(
                """
                INSERT INTO treatment_logs
                (prep_id, treatment_date, treatment_time, prep_name, category, target_object,
                 dosage_info, withdrawal_days, responsible, note, is_done)
                VALUES (?, ?, '06:00', ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    id3, d2.isoformat(), prep_szr_interval.name, prep_szr_interval.category.value,
                    prep_szr_interval.target_object, prep_szr_interval.format_dosage(),
                    prep_szr_interval.withdrawal_days, prep_szr_interval.responsible, prep_szr_interval.note,
                ),
            )

    def insert_preparation(self, prep: AgroPreparation) -> int:
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO preparations (
                    name, category, target_object, dosage, unit, form,
                    withdrawal_days, responsible, note, rule_type, interval_days,
                    weekdays, treatment_times, start_date, end_date, is_paused, is_deleted
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    prep.name,
                    prep.category.value,
                    prep.target_object,
                    prep.dosage,
                    prep.unit,
                    prep.form,
                    prep.withdrawal_days,
                    prep.responsible,
                    prep.note,
                    prep.rule_type.value,
                    prep.interval_days,
                    ",".join(str(d) for d in prep.weekdays),
                    ",".join(prep.treatment_times),
                    prep.start_date.isoformat(),
                    prep.end_date.isoformat() if prep.end_date else None,
                    1 if prep.is_paused else 0,
                ),
            )
            return cur.lastrowid

    def update_preparation(self, prep: AgroPreparation):
        with self.conn:
            self.conn.execute(
                """
                UPDATE preparations SET
                    name = ?, category = ?, target_object = ?, dosage = ?, unit = ?,
                    form = ?, withdrawal_days = ?, responsible = ?, note = ?,
                    rule_type = ?, interval_days = ?, weekdays = ?,
                    treatment_times = ?, start_date = ?, end_date = ?, is_paused = ?
                WHERE id = ?
                """,
                (
                    prep.name,
                    prep.category.value,
                    prep.target_object,
                    prep.dosage,
                    prep.unit,
                    prep.form,
                    prep.withdrawal_days,
                    prep.responsible,
                    prep.note,
                    prep.rule_type.value,
                    prep.interval_days,
                    ",".join(str(d) for d in prep.weekdays),
                    ",".join(prep.treatment_times),
                    prep.start_date.isoformat(),
                    prep.end_date.isoformat() if prep.end_date else None,
                    1 if prep.is_paused else 0,
                    prep.id,
                ),
            )

    def get_all_preparations(
        self,
        include_deleted: bool = False,
        category_filter: Optional[TreatmentCategory] = None,
    ) -> List[AgroPreparation]:
        conditions = []
        params = []
        if not include_deleted:
            conditions.append("is_deleted = 0")
        if category_filter is not None:
            conditions.append("category = ?")
            params.append(category_filter.value)

        query = "SELECT * FROM preparations"
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY is_paused ASC, id DESC"

        rows = self.conn.execute(query, params).fetchall()
        return [self._row_to_prep(r) for r in rows]

    def get_preparation(self, prep_id: int) -> Optional[AgroPreparation]:
        row = self.conn.execute("SELECT * FROM preparations WHERE id = ?", (prep_id,)).fetchone()
        return self._row_to_prep(row) if row else None

    @staticmethod
    def _row_to_prep(row: sqlite3.Row) -> AgroPreparation:
        weekdays = [int(x) for x in row["weekdays"].split(",") if x != ""]
        times = [x.strip() for x in row["treatment_times"].split(",") if x.strip()]
        return AgroPreparation(
            id=row["id"],
            name=row["name"],
            category=TreatmentCategory(row["category"]),
            target_object=row["target_object"],
            dosage=float(row["dosage"]),
            unit=row["unit"],
            form=row["form"],
            withdrawal_days=int(row["withdrawal_days"] or 0),
            responsible=row["responsible"] or "",
            note=row["note"] or "",
            rule_type=RecurrenceType(row["rule_type"]),
            interval_days=row["interval_days"] or 1,
            weekdays=weekdays,
            treatment_times=times,
            start_date=date.fromisoformat(row["start_date"]),
            end_date=date.fromisoformat(row["end_date"]) if row["end_date"] else None,
            is_paused=bool(row["is_paused"]),
            is_deleted=bool(row["is_deleted"]),
        )
