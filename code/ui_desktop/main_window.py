from datetime import date
from typing import Optional
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox,
    QDoubleSpinBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QPushButton, QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)
from core.agro_service import AgroService
from core.models import (
    AgroPreparation,
    CATEGORY_LABELS,
    CATEGORY_SHORT_LABELS,
    DayStatus,
    RecurrenceType,
    TreatmentCategory,
    WEEKDAY_NAMES,
    get_forms_for_category,
    get_units_for_category,
)

MONTH_NAMES_RU = [
    "", "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
]

STATUS_COLORS = {
    DayStatus.ALL_DONE: "#2E7D32",
    DayStatus.PARTIAL:  "#EF6C00",
    DayStatus.MISSED:   "#D32F2F",
    DayStatus.PLANNED:  "#1976D2",
    DayStatus.NONE:     "transparent",
}

LIGHT_STYLESHEET = """
QWidget {
    background-color: #F4F6F4;
    color: #111827;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}
QDialog {
    background-color: #FFFFFF;
    color: #111827;
}
QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox, QDateEdit {
    background-color: #FFFFFF;
    color: #111827;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 5px 8px;
    min-height: 24px;
}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QSpinBox:focus, QDateEdit:focus {
    border: 1px solid #2E7D32;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #111827;
    selection-background-color: #E8F5E9;
    selection-color: #111827;
}
QPushButton {
    background-color: #FFFFFF;
    color: #111827;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 12px;
}
QPushButton:hover {
    background-color: #F1F5F9;
}
QPushButton#primaryBtn {
    background-color: #2E7D32;
    color: #FFFFFF;
    border: none;
    font-weight: bold;
    padding: 8px 14px;
}
QPushButton#primaryBtn:hover {
    background-color: #1B5E20;
}
QTabWidget::pane {
    border: 1px solid #D1D5DB;
    background-color: #FFFFFF;
    border-radius: 8px;
}
QTabBar::tab {
    background-color: #E5E7EB;
    color: #111827;
    padding: 8px 14px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #1B5E20;
    border: 1px solid #D1D5DB;
    border-bottom: none;
}
QListWidget {
    background-color: #FFFFFF;
    color: #111827;
    border: 1px solid #E5E7EB;
    border-radius: 6px;
    padding: 4px;
}
QListWidget::item {
    background-color: transparent;
    color: #111827;
}
QCheckBox {
    color: #111827;
    spacing: 6px;
}
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border: 1px solid #9CA3AF;
    border-radius: 4px;
    background-color: #FFFFFF;
}
QCheckBox::indicator:checked {
    background-color: #2E7D32;
    border-color: #2E7D32;
}
QCalendarWidget QWidget {
    background-color: #FFFFFF;
    color: #111827;
}
"""


def apply_light_theme(app: QApplication):
    """Принудительно задает светлую палитру и черные шрифты независимо от темы ОС."""
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#F4F6F4"))
    palette.setColor(QPalette.WindowText, QColor("#111827"))
    palette.setColor(QPalette.Base, QColor("#FFFFFF"))
    palette.setColor(QPalette.AlternateBase, QColor("#F9FAFB"))
    palette.setColor(QPalette.Text, QColor("#111827"))
    palette.setColor(QPalette.Button, QColor("#FFFFFF"))
    palette.setColor(QPalette.ButtonText, QColor("#111827"))
    palette.setColor(QPalette.Highlight, QColor("#C8E6C9"))
    palette.setColor(QPalette.HighlightedText, QColor("#111827"))
    app.setPalette(palette)
    app.setStyleSheet(LIGHT_STYLESHEET)


class PreparationDialog(QDialog):
    """Диалог добавления и редактирования схемы применения ветпрепарата или СЗР."""

    def __init__(
        self,
        parent=None,
        prep: Optional[AgroPreparation] = None,
        default_date: Optional[date] = None,
    ):
        super().__init__(parent)
        self.prep = prep
        self.default_date = default_date or date.today()
        self.setWindowTitle("Редактировать обработку" if prep else "Новая обработка АПК")
        self.setMinimumWidth(470)
        self._build_ui()
        if prep:
            self._fill_data(prep)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(8)

        self.cmb_category = QComboBox()
        self.cmb_category.addItem(CATEGORY_LABELS[TreatmentCategory.VET], TreatmentCategory.VET)
        self.cmb_category.addItem(CATEGORY_LABELS[TreatmentCategory.SZR], TreatmentCategory.SZR)
        self.cmb_category.currentIndexChanged.connect(self._on_category_changed)
        form.addRow("Направление*:", self.cmb_category)

        self.inp_name = QLineEdit()
        self.inp_name.setPlaceholderText("Например: Ивермек 1% или Абига-Пик")
        form.addRow("Препарат*:", self.inp_name)

        self.inp_target = QLineEdit()
        form.addRow("Объект обработки*:", self.inp_target)

        dose_row = QHBoxLayout()
        self.inp_dosage = QDoubleSpinBox()
        self.inp_dosage.setRange(0.01, 100000.0)
        self.inp_dosage.setDecimals(2)
        self.inp_dosage.setValue(1.0)
        self.cmb_unit = QComboBox()
        dose_row.addWidget(self.inp_dosage, stretch=1)
        dose_row.addWidget(self.cmb_unit, stretch=1)
        form.addRow("Доза / норма расхода:", dose_row)

        self.cmb_form = QComboBox()
        form.addRow("Форма / класс:", self.cmb_form)

        self.inp_withdrawal = QSpinBox()
        self.inp_withdrawal.setRange(0, 365)
        self.inp_withdrawal.setValue(0)
        self.lbl_withdrawal = QLabel("Срок ожидания (дн.):")
        form.addRow(self.lbl_withdrawal, self.inp_withdrawal)

        self.inp_responsible = QLineEdit()
        self.inp_responsible.setPlaceholderText("Например: Ветврач Соколов А.И.")
        form.addRow("Ответственный:", self.inp_responsible)

        self.inp_note = QLineEdit()
        self.inp_note.setPlaceholderText("Регламент, погода, способ введения")
        form.addRow("Регламент / заметка:", self.inp_note)

        self.cmb_rule = QComboBox()
        self.cmb_rule.addItem("Однократно", RecurrenceType.ONCE)
        self.cmb_rule.addItem("Ежедневно", RecurrenceType.DAILY)
        self.cmb_rule.addItem("Каждые N дней", RecurrenceType.INTERVAL)
        self.cmb_rule.addItem("По дням недели", RecurrenceType.WEEKLY)
        self.cmb_rule.currentIndexChanged.connect(self._on_rule_changed)
        form.addRow("Периодичность:", self.cmb_rule)

        self.inp_interval = QSpinBox()
        self.inp_interval.setRange(2, 365)
        self.inp_interval.setValue(7)
        self.lbl_interval = QLabel("Интервал (дней):")
        form.addRow(self.lbl_interval, self.inp_interval)

        self.weekdays_widget = QWidget()
        self.weekdays_widget.setStyleSheet("background: transparent;")
        wd_layout = QHBoxLayout(self.weekdays_widget)
        wd_layout.setContentsMargins(0, 0, 0, 0)
        self.wd_checks = []
        for idx, name in enumerate(WEEKDAY_NAMES):
            cb = QCheckBox(name)
            if idx in (0, 3):
                cb.setChecked(True)
            wd_layout.addWidget(cb)
            self.wd_checks.append(cb)
        self.lbl_weekdays = QLabel("Дни недели:")
        form.addRow(self.lbl_weekdays, self.weekdays_widget)

        self.inp_times = QLineEdit("08:00")
        self.inp_times.setPlaceholderText("Через запятую, например: 07:00, 19:00")
        form.addRow("Время обработки:", self.inp_times)

        self.inp_start = QDateEdit(
            QDate(self.default_date.year, self.default_date.month, self.default_date.day)
        )
        self.inp_start.setCalendarPopup(True)
        form.addRow("Дата начала:", self.inp_start)

        self.end_widget = QWidget()
        self.end_widget.setStyleSheet("background: transparent;")
        end_row = QHBoxLayout(self.end_widget)
        end_row.setContentsMargins(0, 0, 0, 0)
        self.chk_infinite = QCheckBox("Бессрочно")
        self.chk_infinite.setChecked(True)
        self.inp_end = QDateEdit(QDate.currentDate().addDays(14))
        self.inp_end.setCalendarPopup(True)
        self.inp_end.setEnabled(False)
        self.chk_infinite.toggled.connect(lambda checked: self.inp_end.setEnabled(not checked))
        end_row.addWidget(self.chk_infinite)
        end_row.addWidget(self.inp_end)
        self.lbl_end = QLabel("Дата окончания:")
        form.addRow(self.lbl_end, self.end_widget)

        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._on_category_changed()
        self._on_rule_changed()

    def _on_category_changed(self):
        cat: TreatmentCategory = self.cmb_category.currentData()
        cur_unit = self.cmb_unit.currentText()
        cur_form = self.cmb_form.currentText()

        units = get_units_for_category(cat)
        forms = get_forms_for_category(cat)

        self.cmb_unit.clear()
        self.cmb_unit.addItems(units)
        if cur_unit in units:
            self.cmb_unit.setCurrentText(cur_unit)

        self.cmb_form.clear()
        self.cmb_form.addItems(forms)
        if cur_form in forms:
            self.cmb_form.setCurrentText(cur_form)

        if cat == TreatmentCategory.VET:
            self.inp_target.setPlaceholderText("Например: КРС — дойное стадо, Секция №1")
            self.lbl_withdrawal.setText("Каренция (дн.):")
        else:
            self.inp_target.setPlaceholderText("Например: Поле №4 — Озимая пшеница (120 га)")
            self.lbl_withdrawal.setText("До уборки (дн.):")

    def _on_rule_changed(self):
        rule = self.cmb_rule.currentData()
        self.lbl_interval.setVisible(rule == RecurrenceType.INTERVAL)
        self.inp_interval.setVisible(rule == RecurrenceType.INTERVAL)
        self.lbl_weekdays.setVisible(rule == RecurrenceType.WEEKLY)
        self.weekdays_widget.setVisible(rule == RecurrenceType.WEEKLY)
        is_once = rule == RecurrenceType.ONCE
        self.lbl_end.setVisible(not is_once)
        self.end_widget.setVisible(not is_once)

    def _fill_data(self, prep: AgroPreparation):
        cat_idx = self.cmb_category.findData(prep.category)
        if cat_idx >= 0:
            self.cmb_category.setCurrentIndex(cat_idx)
        self._on_category_changed()

        self.inp_name.setText(prep.name)
        self.inp_target.setText(prep.target_object)
        self.inp_dosage.setValue(prep.dosage)
        if self.cmb_unit.findText(prep.unit) >= 0:
            self.cmb_unit.setCurrentText(prep.unit)
        else:
            self.cmb_unit.addItem(prep.unit)
            self.cmb_unit.setCurrentText(prep.unit)

        if self.cmb_form.findText(prep.form) >= 0:
            self.cmb_form.setCurrentText(prep.form)
        else:
            self.cmb_form.addItem(prep.form)
            self.cmb_form.setCurrentText(prep.form)

        self.inp_withdrawal.setValue(prep.withdrawal_days)
        self.inp_responsible.setText(prep.responsible)
        self.inp_note.setText(prep.note)

        idx = self.cmb_rule.findData(prep.rule_type)
        if idx >= 0:
            self.cmb_rule.setCurrentIndex(idx)
        self.inp_interval.setValue(max(2, prep.interval_days))
        for i, cb in enumerate(self.wd_checks):
            cb.setChecked(i in prep.weekdays)

        self.inp_times.setText(", ".join(prep.treatment_times))
        self.inp_start.setDate(QDate(prep.start_date.year, prep.start_date.month, prep.start_date.day))
        if prep.end_date:
            self.chk_infinite.setChecked(False)
            self.inp_end.setDate(QDate(prep.end_date.year, prep.end_date.month, prep.end_date.day))
        self._on_rule_changed()

    def _validate_and_accept(self):
        if not self.inp_name.text().strip():
            QMessageBox.warning(self, "Проверка данных", "Введите название препарата.")
            return
        if not self.inp_target.text().strip():
            QMessageBox.warning(self, "Проверка данных", "Укажите объект обработки (группу животных или поле/культуру).")
            return
        self.accept()

    def get_preparation(self) -> AgroPreparation:
        q_start = self.inp_start.date()
        start_d = date(q_start.year(), q_start.month(), q_start.day())
        rule = self.cmb_rule.currentData()

        end_d = None
        if rule != RecurrenceType.ONCE and not self.chk_infinite.isChecked():
            q_end = self.inp_end.date()
            end_d = date(q_end.year(), q_end.month(), q_end.day())

        weekdays = [i for i, cb in enumerate(self.wd_checks) if cb.isChecked()]
        times = [t.strip() for t in self.inp_times.text().split(",") if t.strip()]

        return AgroPreparation(
            id=self.prep.id if self.prep else None,
            name=self.inp_name.text().strip(),
            category=self.cmb_category.currentData(),
            target_object=self.inp_target.text().strip(),
            dosage=self.inp_dosage.value(),
            unit=self.cmb_unit.currentText(),
            form=self.cmb_form.currentText(),
            withdrawal_days=int(self.inp_withdrawal.value()),
            responsible=self.inp_responsible.text().strip(),
            note=self.inp_note.text().strip(),
            rule_type=rule,
            interval_days=int(self.inp_interval.value()),
            weekdays=weekdays,
            treatment_times=times,
            start_date=start_d,
            end_date=end_d,
            is_paused=self.prep.is_paused if self.prep else False,
        )


class DesktopMainWindow(QWidget):
    """Главное окно настольной версии АПК-трекера (светлая тема, PySide6)."""

    def __init__(self, service: AgroService):
        super().__init__()
        self.service = service
        self.selected_date = date.today()
        self.view_year = self.selected_date.year
        self.view_month = self.selected_date.month
        self.category_filter: Optional[TreatmentCategory] = None

        self.setWindowTitle("АгроЖурнал — Учет ветпрепаратов и СЗР в АПК")
        self.resize(1060, 640)
        self._build_ui()
        self.refresh_all()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)

        # --- Верхняя панель ---
        header = QFrame()
        header.setStyleSheet(
            "QFrame { background-color: #FFFFFF; border: 1px solid #D1D5DB; border-radius: 8px; }"
        )
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(12, 8, 12, 8)

        title_lbl = QLabel("АгроЖурнал АПК: Ветпрепараты и СЗР")
        title_lbl.setStyleSheet("font-size: 16px; font-weight: bold; color: #1B5E20; border: none;")
        header_layout.addWidget(title_lbl)

        header_layout.addStretch(1)

        self.lbl_summary = QLabel()
        self.lbl_summary.setStyleSheet("color: #374151; font-size: 12px; border: none;")
        header_layout.addWidget(self.lbl_summary)

        filter_lbl = QLabel("Направление:")
        filter_lbl.setStyleSheet("color: #111827; font-weight: 600; border: none; margin-left: 10px;")
        header_layout.addWidget(filter_lbl)

        self.cmb_filter = QComboBox()
        self.cmb_filter.addItem("Все направления", None)
        self.cmb_filter.addItem("Ветеринария", TreatmentCategory.VET)
        self.cmb_filter.addItem("СЗР (Растения)", TreatmentCategory.SZR)
        self.cmb_filter.currentIndexChanged.connect(self._on_filter_changed)
        header_layout.addWidget(self.cmb_filter)

        btn_header_add = QPushButton("+ Добавить обработку")
        btn_header_add.setObjectName("primaryBtn")
        btn_header_add.clicked.connect(self._add_preparation)
        header_layout.addWidget(btn_header_add)

        outer.addWidget(header)

        # --- Основная рабочая область ---
        content = QHBoxLayout()
        content.setSpacing(12)

        # Левая панель: Календарь
        left_card = QFrame()
        left_card.setStyleSheet(
            "QFrame { background-color: #FFFFFF; border: 1px solid #D1D5DB; border-radius: 8px; }"
        )
        left_panel = QVBoxLayout(left_card)
        left_panel.setContentsMargins(12, 12, 12, 12)

        nav = QHBoxLayout()
        btn_prev = QPushButton("<")
        btn_prev.setFixedWidth(36)
        btn_prev.clicked.connect(self._prev_month)

        self.lbl_month = QLabel()
        self.lbl_month.setAlignment(Qt.AlignCenter)
        self.lbl_month.setStyleSheet("font-size: 15px; font-weight: bold; color: #111827; border: none;")

        btn_next = QPushButton(">")
        btn_next.setFixedWidth(36)
        btn_next.clicked.connect(self._next_month)

        btn_today = QPushButton("Сегодня")
        btn_today.clicked.connect(self._go_today)

        nav.addWidget(btn_prev)
        nav.addWidget(self.lbl_month, stretch=1)
        nav.addWidget(btn_next)
        nav.addWidget(btn_today)
        left_panel.addLayout(nav)

        self.grid_layout = QGridLayout()
        self.grid_layout.setSpacing(4)
        left_panel.addLayout(self.grid_layout, stretch=1)

        legend = QHBoxLayout()
        legend.setSpacing(10)
        for label_text, status in [
            ("Выполнено", DayStatus.ALL_DONE),
            ("Частично", DayStatus.PARTIAL),
            ("Пропущено", DayStatus.MISSED),
            ("План", DayStatus.PLANNED),
        ]:
            dot = QLabel()
            dot.setFixedSize(10, 10)
            dot.setStyleSheet(
                f"background-color: {STATUS_COLORS[status]}; border-radius: 5px; border: none;"
            )
            txt = QLabel(label_text)
            txt.setStyleSheet("color: #374151; font-size: 12px; border: none;")
            legend.addWidget(dot)
            legend.addWidget(txt)
        legend.addStretch(1)
        left_panel.addLayout(legend)

        content.addWidget(left_card, stretch=4)

        # Правая панель: Вкладки
        self.tabs = QTabWidget()

        # Вкладка 1: Журнал дня
        day_tab = QWidget()
        day_tab.setStyleSheet("background-color: #FFFFFF;")
        day_layout = QVBoxLayout(day_tab)
        day_layout.setContentsMargins(10, 10, 10, 10)
        self.lbl_selected_day = QLabel()
        self.lbl_selected_day.setStyleSheet("font-size: 15px; font-weight: bold; color: #111827;")
        day_layout.addWidget(self.lbl_selected_day)

        self.checklist_widget = QListWidget()
        day_layout.addWidget(self.checklist_widget)
        self.tabs.addTab(day_tab, "Журнал дня")

        # Вкладка 2: Реестр препаратов и схем
        preps_tab = QWidget()
        preps_tab.setStyleSheet("background-color: #FFFFFF;")
        preps_layout = QVBoxLayout(preps_tab)
        preps_layout.setContentsMargins(10, 10, 10, 10)

        btn_add = QPushButton("+ Добавить обработку")
        btn_add.setObjectName("primaryBtn")
        btn_add.clicked.connect(self._add_preparation)
        preps_layout.addWidget(btn_add)

        self.preps_list_widget = QListWidget()
        preps_layout.addWidget(self.preps_list_widget)
        self.tabs.addTab(preps_tab, "Препараты и схемы")

        # Вкладка 3: Сроки ожидания (каренция / до уборки)
        wait_tab = QWidget()
        wait_tab.setStyleSheet("background-color: #FFFFFF;")
        wait_layout = QVBoxLayout(wait_tab)
        wait_layout.setContentsMargins(10, 10, 10, 10)

        wait_hint = QLabel(
            "Контроль ограничений после выполненных обработок "
            "(каренция по молоку/мясу и срок до уборки урожая):"
        )
        wait_hint.setWordWrap(True)
        wait_hint.setStyleSheet("color: #374151; font-size: 12px;")
        wait_layout.addWidget(wait_hint)

        self.withdrawals_widget = QListWidget()
        wait_layout.addWidget(self.withdrawals_widget)
        self.tabs.addTab(wait_tab, "Сроки ожидания")

        content.addWidget(self.tabs, stretch=5)
        outer.addLayout(content, stretch=1)

    def refresh_all(self):
        self._render_summary()
        self._render_calendar()
        self._render_checklist()
        self._render_preparations()
        self._render_withdrawals()

    def _render_summary(self):
        stats = self.service.get_month_summary(
            self.view_year, self.view_month, category_filter=self.category_filter
        )
        self.lbl_summary.setText(
            f"За месяц: выполнено {stats['done']} из {stats['total']} ({stats['pct']}%)  •  "
            f"Активных ограничений: {stats['active_withdrawals']}"
        )

    def _render_calendar(self):
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self.lbl_month.setText(f"{MONTH_NAMES_RU[self.view_month]} {self.view_year}")

        for col, name in enumerate(WEEKDAY_NAMES):
            lbl = QLabel(name)
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("font-weight: bold; color: #4B5563; border: none;")
            self.grid_layout.addWidget(lbl, 0, col)

        grid = self.service.get_month_grid(
            self.view_year, self.view_month, category_filter=self.category_filter
        )
        for row_idx, week in enumerate(grid, start=1):
            for col_idx, day in enumerate(week):
                btn = QPushButton()
                btn.setMinimumHeight(54)
                if day.day_number is None:
                    btn.setEnabled(False)
                    btn.setStyleSheet("border: none; background: transparent;")
                else:
                    is_selected = day.date == self.selected_date
                    border = (
                        "2px solid #2E7D32"
                        if is_selected
                        else ("1.5px solid #66BB6A" if day.is_today else "1px solid #E5E7EB")
                    )
                    bg = "#E8F5E9" if is_selected else "#FFFFFF"
                    btn.setStyleSheet(
                        f"QPushButton {{ border: {border}; background-color: {bg}; border-radius: 6px; padding: 0; }}"
                        f"QPushButton:hover {{ background-color: #F1F8E9; }}"
                    )

                    cell_layout = QVBoxLayout(btn)
                    cell_layout.setContentsMargins(2, 4, 2, 4)
                    cell_layout.setSpacing(2)
                    cell_layout.setAlignment(Qt.AlignCenter)

                    num = QLabel(str(day.day_number))
                    num.setAlignment(Qt.AlignCenter)
                    num.setStyleSheet(
                        "border: none; background: transparent; font-weight: bold; color: #111827;"
                    )
                    cell_layout.addWidget(num)

                    dot = QLabel()
                    dot.setFixedSize(9, 9)
                    dot.setStyleSheet(
                        f"background-color: {STATUS_COLORS[day.status]}; border-radius: 4px; border: none;"
                    )
                    cell_layout.addWidget(dot, alignment=Qt.AlignCenter)

                    btn.clicked.connect(lambda _, d=day.date: self._select_day(d))

                self.grid_layout.addWidget(btn, row_idx, col_idx)

    def _render_checklist(self):
        self.lbl_selected_day.setText(
            f"Обработки на {self.selected_date.strftime('%d.%m.%Y')}"
        )
        self.checklist_widget.clear()

        items = self.service.get_day_treatments(
            self.selected_date, category_filter=self.category_filter
        )
        if not items:
            empty = QListWidgetItem("На выбранную дату обработок не запланировано.")
            empty.setFlags(Qt.NoItemFlags)
            self.checklist_widget.addItem(empty)
            return

        for item in items:
            row_widget = QFrame()
            row_widget.setStyleSheet(
                "QFrame { background-color: #FAFAFA; border: 1px solid #E5E7EB; border-radius: 6px; }"
            )
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(8, 6, 8, 6)

            chk = QCheckBox()
            chk.setChecked(item.is_done)
            chk.stateChanged.connect(
                lambda state, it=item: self._on_toggle_treatment(it, state == Qt.Checked.value)
            )

            badge_text = CATEGORY_SHORT_LABELS[item.category]
            badge_bg = "#E3F2FD" if item.category == TreatmentCategory.VET else "#E8F5E9"
            badge_fg = "#0D47A1" if item.category == TreatmentCategory.VET else "#1B5E20"

            details = [f"{item.target_object} • {item.dosage_info}"]
            if item.withdrawal_days > 0:
                w_label = "Каренция" if item.category == TreatmentCategory.VET else "До уборки"
                details.append(f"{w_label}: {item.withdrawal_days} дн.")
            if item.responsible:
                details.append(f"Отв.: {item.responsible}")
            if item.note:
                details.append(item.note)

            info_html = (
                f"<span style='background:{badge_bg}; color:{badge_fg}; font-weight:bold; "
                f"padding:1px 5px; border-radius:3px;'>[{badge_text}]</span> "
                f"<b>{item.time_str} — {item.prep_name}</b><br>"
                f"<span style='color:#374151; font-size:12px;'>" + "<br>".join(details) + "</span>"
            )
            lbl = QLabel(info_html)
            lbl.setWordWrap(True)
            lbl.setStyleSheet("border: none; background: transparent; color: #111827;")

            row_layout.addWidget(chk, alignment=Qt.AlignTop)
            row_layout.addWidget(lbl, stretch=1)

            list_item = QListWidgetItem()
            list_item.setSizeHint(row_widget.sizeHint())
            self.checklist_widget.addItem(list_item)
            self.checklist_widget.setItemWidget(list_item, row_widget)

    def _render_preparations(self):
        self.preps_list_widget.clear()
        preps = self.service.list_preparations(category_filter=self.category_filter)
        if not preps:
            empty = QListWidgetItem("Список препаратов пуст. Нажмите «+ Добавить обработку».")
            empty.setFlags(Qt.NoItemFlags)
            self.preps_list_widget.addItem(empty)
            return

        for prep in preps:
            card = QFrame()
            card.setStyleSheet(
                "QFrame { background-color: #FAFAFA; border: 1px solid #E5E7EB; border-radius: 6px; }"
            )
            card_layout = QHBoxLayout(card)
            card_layout.setContentsMargins(8, 8, 8, 8)

            badge = CATEGORY_SHORT_LABELS[prep.category]
            badge_fg = "#0D47A1" if prep.category == TreatmentCategory.VET else "#1B5E20"
            pause_badge = " <span style='color:#C62828; font-weight:bold;'>[ПАУЗА]</span>" if prep.is_paused else ""
            resp_str = f" • Отв.: {prep.responsible}" if prep.responsible else ""

            text = (
                f"<span style='color:{badge_fg}; font-weight:bold;'>[{badge}]</span> "
                f"<b>{prep.name}</b> — {prep.format_dosage()}{pause_badge}<br>"
                f"<span style='color:#111827; font-size:12px;'>Объект: {prep.target_object}</span><br>"
                f"<span style='color:#4B5563; font-size:12px;'>"
                f"{prep.format_schedule()} • {prep.format_withdrawal()}{resp_str}</span>"
            )
            lbl = QLabel(text)
            lbl.setWordWrap(True)
            lbl.setStyleSheet("border: none; background: transparent; color: #111827;")
            card_layout.addWidget(lbl, stretch=1)

            btn_pause = QPushButton("Возобновить" if prep.is_paused else "Пауза")
            btn_pause.clicked.connect(lambda _, p_id=prep.id: self._pause_prep(p_id))

            btn_edit = QPushButton("Изменить")
            btn_edit.clicked.connect(lambda _, p=prep: self._edit_prep(p))

            btn_del = QPushButton("Удалить")
            btn_del.clicked.connect(lambda _, p_id=prep.id: self._delete_prep(p_id))

            card_layout.addWidget(btn_pause)
            card_layout.addWidget(btn_edit)
            card_layout.addWidget(btn_del)

            list_item = QListWidgetItem()
            list_item.setSizeHint(card.sizeHint())
            self.preps_list_widget.addItem(list_item)
            self.preps_list_widget.setItemWidget(list_item, card)

    def _render_withdrawals(self):
        self.withdrawals_widget.clear()
        alerts = self.service.get_active_withdrawals(
            date.today(), category_filter=self.category_filter
        )
        if not alerts:
            empty = QListWidgetItem("Активных ограничений по каренции и срокам ожидания нет.")
            empty.setFlags(Qt.NoItemFlags)
            self.withdrawals_widget.addItem(empty)
            return

        for alert in alerts:
            card = QFrame()
            card.setStyleSheet(
                "QFrame { background-color: #FFF8E1; border: 1px solid #F59E0B; border-radius: 6px; }"
            )
            card_layout = QHBoxLayout(card)
            card_layout.setContentsMargins(10, 8, 10, 8)

            badge = CATEGORY_SHORT_LABELS[alert.category]
            kind = "Запрет реализации продукции (каренция)" if alert.category == TreatmentCategory.VET else "Запрет уборки урожая"
            text = (
                f"<b>[{badge}] {alert.prep_name}</b> — {alert.target_object}<br>"
                f"<span style='color:#374151; font-size:12px;'>"
                f"{kind}: обработано {alert.last_treatment_date.strftime('%d.%m.%Y')} "
                f"(срок {alert.withdrawal_days} дн.) • "
                f"<b>Снятие ограничения: {alert.safe_date.strftime('%d.%m.%Y')}</b></span>"
            )
            lbl = QLabel(text)
            lbl.setWordWrap(True)
            lbl.setStyleSheet("border: none; background: transparent; color: #111827;")

            rem_lbl = QLabel(f"Осталось\n{alert.days_remaining} дн.")
            rem_lbl.setAlignment(Qt.AlignCenter)
            rem_lbl.setStyleSheet(
                "background-color: #FEF3C7; color: #92400E; font-weight: bold; "
                "border: 1px solid #F59E0B; border-radius: 6px; padding: 6px 10px;"
            )

            card_layout.addWidget(lbl, stretch=1)
            card_layout.addWidget(rem_lbl)

            list_item = QListWidgetItem()
            list_item.setSizeHint(card.sizeHint())
            self.withdrawals_widget.addItem(list_item)
            self.withdrawals_widget.setItemWidget(list_item, card)

    def _on_filter_changed(self):
        self.category_filter = self.cmb_filter.currentData()
        self.refresh_all()

    def _select_day(self, d: date):
        self.selected_date = d
        self.tabs.setCurrentIndex(0)
        self._render_calendar()
        self._render_checklist()

    def _on_toggle_treatment(self, item, is_done: bool):
        self.service.set_treatment_status(item, is_done)
        self._render_summary()
        self._render_calendar()
        self._render_withdrawals()

    def _add_preparation(self):
        dlg = PreparationDialog(self, default_date=self.selected_date)
        if dlg.exec() == QDialog.Accepted:
            self.service.add_preparation(dlg.get_preparation())
            self.refresh_all()

    def _edit_prep(self, prep: AgroPreparation):
        dlg = PreparationDialog(self, prep=prep)
        if dlg.exec() == QDialog.Accepted:
            self.service.edit_preparation(dlg.get_preparation())
            self.refresh_all()

    def _pause_prep(self, prep_id: int):
        self.service.toggle_pause(prep_id)
        self.refresh_all()

    def _delete_prep(self, prep_id: int):
        reply = QMessageBox.question(
            self,
            "Удаление схемы",
            "Удалить схему обработки? Выполненные ранее отметки и сроки ожидания сохранятся в журнале.",
        )
        if reply == QMessageBox.Yes:
            self.service.delete_preparation(prep_id)
            self.refresh_all()

    def _go_today(self):
        today = date.today()
        self.selected_date = today
        self.view_year = today.year
        self.view_month = today.month
        self.refresh_all()

    def _prev_month(self):
        if self.view_month == 1:
            self.view_month = 12
            self.view_year -= 1
        else:
            self.view_month -= 1
        self._render_summary()
        self._render_calendar()

    def _next_month(self):
        if self.view_month == 12:
            self.view_month = 1
            self.view_year += 1
        else:
            self.view_month += 1
        self._render_summary()
        self._render_calendar()
