from datetime import date, timedelta
from typing import Optional
import flet as ft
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

# Палитра исключительно под светлую тему и темные (черные) шрифты
BG_PAGE = "#F4F6F4"
BG_CARD = "#FFFFFF"
BG_CARD_ALT = "#FAFAFA"
BG_WARN = "#FFF8E1"
BORDER_LIGHT = "#D1D5DB"
TEXT_PRIMARY = "#111827"
TEXT_SECONDARY = "#4B5563"
ACCENT_GREEN = "#2E7D32"
ACCENT_GREEN_SOFT = "#E8F5E9"

STATUS_COLORS = {
    DayStatus.ALL_DONE: "#2E7D32",
    DayStatus.PARTIAL:  "#EF6C00",
    DayStatus.MISSED:   "#D32F2F",
    DayStatus.PLANNED:  "#1976D2",
    DayStatus.NONE:     ft.Colors.TRANSPARENT,
}


def _field_style_kwargs() -> dict:
    return {
        "color": TEXT_PRIMARY,
        "bgcolor": BG_CARD,
        "border_color": BORDER_LIGHT,
        "focused_border_color": ACCENT_GREEN,
        "label_style": ft.TextStyle(color=TEXT_SECONDARY),
        "hint_style": ft.TextStyle(color="#6B7280"),
        "cursor_color": TEXT_PRIMARY,
        "dense": True,
    }


def run_mobile_app(service: AgroService):
    """Точка входа мобильной/кроссплатформенной версии на Flet 1.1.2 (светлая тема)."""

    def main(page: ft.Page):
        page.title = "АгроЖурнал АПК"
        page.theme_mode = ft.ThemeMode.LIGHT
        page.theme = ft.Theme(
            color_scheme_seed=ft.Colors.GREEN,
            scaffold_bgcolor=BG_PAGE,
            card_bgcolor=BG_CARD,
        )
        page.bgcolor = BG_PAGE
        page.window.width = 430
        page.window.height = 800
        page.padding = ft.Padding.symmetric(horizontal=12, vertical=10)

        state = {
            "selected_date": date.today(),
            "year": date.today().year,
            "month": date.today().month,
            "tab": 0,
            "category_filter": None,
        }

        def show_message(text: str, is_error: bool = False):
            page.show_dialog(
                ft.SnackBar(
                    content=ft.Text(text, color=ft.Colors.WHITE),
                    bgcolor="#C62828" if is_error else ACCENT_GREEN,
                )
            )

        lbl_month = ft.Text(size=17, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY)
        lbl_summary = ft.Text(size=12, color=TEXT_SECONDARY)
        filter_row = ft.Row(spacing=6)
        calendar_col = ft.Column(spacing=4)
        lbl_day_title = ft.Text(size=15, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY)
        checklist_col = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)
        preps_col = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)
        withdrawals_col = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)

        # --- Диалог добавления / редактирования обработки ---
        def open_prep_dialog(prep: Optional[AgroPreparation] = None):
            init_cat = prep.category if prep else (state["category_filter"] or TreatmentCategory.VET)
            init_units = get_units_for_category(init_cat)
            init_forms = get_forms_for_category(init_cat)

            dd_category = ft.Dropdown(
                label="Направление*",
                value=init_cat.value,
                options=[
                    ft.DropdownOption(key=TreatmentCategory.VET.value, text=CATEGORY_LABELS[TreatmentCategory.VET]),
                    ft.DropdownOption(key=TreatmentCategory.SZR.value, text=CATEGORY_LABELS[TreatmentCategory.SZR]),
                ],
                color=TEXT_PRIMARY,
                bgcolor=BG_CARD,
                label_style=ft.TextStyle(color=TEXT_SECONDARY),
                border_color=BORDER_LIGHT,
                dense=True,
            )

            inp_name = ft.TextField(
                label="Препарат*",
                hint_text="Ивермек 1% / Абига-Пик",
                value=prep.name if prep else "",
                **_field_style_kwargs(),
            )

            inp_target = ft.TextField(
                label="Объект обработки*",
                hint_text=(
                    "КРС — дойное стадо"
                    if init_cat == TreatmentCategory.VET
                    else "Поле №4 — Пшеница (120 га)"
                ),
                value=prep.target_object if prep else "",
                **_field_style_kwargs(),
            )

            dosage_val_str = "1"
            if prep:
                dosage_val_str = str(int(prep.dosage) if prep.dosage.is_integer() else prep.dosage)

            inp_dosage = ft.TextField(
                label="Доза / норма",
                value=dosage_val_str,
                keyboard_type=ft.KeyboardType.NUMBER,
                expand=True,
                **_field_style_kwargs(),
            )

            dd_unit = ft.Dropdown(
                label="Ед.",
                value=prep.unit if prep and prep.unit in init_units else init_units[0],
                options=[ft.DropdownOption(key=u, text=u) for u in init_units],
                width=125,
                color=TEXT_PRIMARY,
                bgcolor=BG_CARD,
                label_style=ft.TextStyle(color=TEXT_SECONDARY),
                border_color=BORDER_LIGHT,
                dense=True,
            )

            dd_form = ft.Dropdown(
                label="Форма / класс",
                value=prep.form if prep and prep.form in init_forms else init_forms[0],
                options=[ft.DropdownOption(key=f, text=f) for f in init_forms],
                color=TEXT_PRIMARY,
                bgcolor=BG_CARD,
                label_style=ft.TextStyle(color=TEXT_SECONDARY),
                border_color=BORDER_LIGHT,
                dense=True,
            )

            inp_withdrawal = ft.TextField(
                label="Каренция (дн.)" if init_cat == TreatmentCategory.VET else "До уборки (дн.)",
                value=str(prep.withdrawal_days if prep else 0),
                keyboard_type=ft.KeyboardType.NUMBER,
                **_field_style_kwargs(),
            )

            inp_responsible = ft.TextField(
                label="Ответственный специалист",
                hint_text="Ветврач / Агроном",
                value=prep.responsible if prep else "",
                **_field_style_kwargs(),
            )

            inp_note = ft.TextField(
                label="Регламент / заметка",
                value=prep.note if prep else "",
                **_field_style_kwargs(),
            )

            dd_rule = ft.Dropdown(
                label="Периодичность",
                value=prep.rule_type.value if prep else RecurrenceType.DAILY.value,
                options=[
                    ft.DropdownOption(key=RecurrenceType.ONCE.value, text="Однократно"),
                    ft.DropdownOption(key=RecurrenceType.DAILY.value, text="Ежедневно"),
                    ft.DropdownOption(key=RecurrenceType.INTERVAL.value, text="Каждые N дней"),
                    ft.DropdownOption(key=RecurrenceType.WEEKLY.value, text="По дням недели"),
                ],
                color=TEXT_PRIMARY,
                bgcolor=BG_CARD,
                label_style=ft.TextStyle(color=TEXT_SECONDARY),
                border_color=BORDER_LIGHT,
                dense=True,
            )

            inp_interval = ft.TextField(
                label="Интервал (дней)",
                value=str(max(2, prep.interval_days) if prep else 7),
                keyboard_type=ft.KeyboardType.NUMBER,
                visible=(dd_rule.value == RecurrenceType.INTERVAL.value),
                **_field_style_kwargs(),
            )

            wd_checks = [
                ft.Checkbox(
                    label=name,
                    value=(i in prep.weekdays if prep else i in (0, 3)),
                    label_style=ft.TextStyle(color=TEXT_PRIMARY),
                    active_color=ACCENT_GREEN,
                    check_color=ft.Colors.WHITE,
                )
                for i, name in enumerate(WEEKDAY_NAMES)
            ]
            wd_row = ft.Row(
                controls=wd_checks,
                wrap=True,
                visible=(dd_rule.value == RecurrenceType.WEEKLY.value),
            )

            inp_times = ft.TextField(
                label="Время обработки (через запятую)",
                value=", ".join(prep.treatment_times) if prep else "08:00",
                **_field_style_kwargs(),
            )

            inp_start = ft.TextField(
                label="Дата начала (ГГГГ-ММ-ДД)",
                value=(prep.start_date if prep else date.today()).isoformat(),
                **_field_style_kwargs(),
            )

            is_once = dd_rule.value == RecurrenceType.ONCE.value
            chk_inf = ft.Checkbox(
                label="Бессрочно",
                value=(prep.end_date is None if prep else True),
                visible=not is_once,
                label_style=ft.TextStyle(color=TEXT_PRIMARY),
                active_color=ACCENT_GREEN,
                check_color=ft.Colors.WHITE,
            )
            inp_end = ft.TextField(
                label="Дата окончания (ГГГГ-ММ-ДД)",
                value=(
                    prep.end_date if prep and prep.end_date else (date.today() + timedelta(days=14))
                ).isoformat(),
                visible=(not is_once) and (not chk_inf.value),
                **_field_style_kwargs(),
            )

            def on_category_select(e):
                cat = TreatmentCategory(dd_category.value)
                units = get_units_for_category(cat)
                forms = get_forms_for_category(cat)
                dd_unit.options = [ft.DropdownOption(key=u, text=u) for u in units]
                dd_unit.value = units[0]
                dd_form.options = [ft.DropdownOption(key=f, text=f) for f in forms]
                dd_form.value = forms[0]
                if cat == TreatmentCategory.VET:
                    inp_target.hint_text = "КРС — дойное стадо, Секция №1"
                    inp_withdrawal.label = "Каренция (дн.)"
                else:
                    inp_target.hint_text = "Поле №4 — Озимая пшеница (120 га)"
                    inp_withdrawal.label = "До уборки (дн.)"
                page.update()

            def on_rule_select(e):
                rule_val = dd_rule.value
                inp_interval.visible = rule_val == RecurrenceType.INTERVAL.value
                wd_row.visible = rule_val == RecurrenceType.WEEKLY.value
                once = rule_val == RecurrenceType.ONCE.value
                chk_inf.visible = not once
                inp_end.visible = (not once) and (not chk_inf.value)
                page.update()

            def on_inf_change(e):
                inp_end.visible = (dd_rule.value != RecurrenceType.ONCE.value) and (not chk_inf.value)
                page.update()

            dd_category.on_select = on_category_select
            dd_rule.on_select = on_rule_select
            chk_inf.on_change = on_inf_change

            def save_clicked(e):
                if not inp_name.value.strip():
                    show_message("Введите название препарата", is_error=True)
                    return
                if not inp_target.value.strip():
                    show_message("Укажите объект обработки", is_error=True)
                    return
                try:
                    start_d = date.fromisoformat(inp_start.value.strip())
                    rule = RecurrenceType(dd_rule.value)
                    end_d = (
                        None
                        if (rule == RecurrenceType.ONCE or chk_inf.value)
                        else date.fromisoformat(inp_end.value.strip())
                    )
                    dosage_val = float(inp_dosage.value.replace(",", "."))
                    w_days = int(inp_withdrawal.value.strip() or "0")
                    interval_val = int(inp_interval.value.strip() or "2")
                except ValueError:
                    show_message("Проверьте формат чисел и дат (ГГГГ-ММ-ДД)", is_error=True)
                    return

                new_prep = AgroPreparation(
                    id=prep.id if prep else None,
                    name=inp_name.value.strip(),
                    category=TreatmentCategory(dd_category.value),
                    target_object=inp_target.value.strip(),
                    dosage=max(0.01, dosage_val),
                    unit=dd_unit.value,
                    form=dd_form.value,
                    withdrawal_days=max(0, w_days),
                    responsible=inp_responsible.value.strip(),
                    note=inp_note.value.strip(),
                    rule_type=rule,
                    interval_days=max(2, interval_val),
                    weekdays=[i for i, cb in enumerate(wd_checks) if cb.value],
                    treatment_times=[t.strip() for t in inp_times.value.split(",") if t.strip()],
                    start_date=start_d,
                    end_date=end_d,
                    is_paused=prep.is_paused if prep else False,
                )
                if prep:
                    service.edit_preparation(new_prep)
                else:
                    service.add_preparation(new_prep)

                page.pop_dialog()
                refresh_all()

            dlg = ft.AlertDialog(
                modal=True,
                bgcolor=BG_CARD,
                title=ft.Text(
                    "Редактировать обработку" if prep else "Новая обработка АПК",
                    color=TEXT_PRIMARY,
                    weight=ft.FontWeight.BOLD,
                ),
                content=ft.Column(
                    controls=[
                        dd_category,
                        inp_name,
                        inp_target,
                        ft.Row([inp_dosage, dd_unit], spacing=8),
                        dd_form,
                        inp_withdrawal,
                        inp_responsible,
                        inp_note,
                        dd_rule,
                        inp_interval,
                        wd_row,
                        inp_times,
                        inp_start,
                        chk_inf,
                        inp_end,
                    ],
                    scroll=ft.ScrollMode.AUTO,
                    height=440,
                    spacing=8,
                    tight=True,
                ),
                actions=[
                    ft.TextButton(
                        content="Отмена",
                        on_click=lambda e: page.pop_dialog(),
                    ),
                    ft.FilledButton(
                        content="Сохранить",
                        bgcolor=ACCENT_GREEN,
                        color=ft.Colors.WHITE,
                        on_click=save_clicked,
                    ),
                ],
            )
            page.show_dialog(dlg)

        # --- Фильтр направлений (чипы) ---
        def render_filter_chips():
            filter_row.controls.clear()
            options = [
                ("Все", None),
                ("Ветеринария", TreatmentCategory.VET),
                ("СЗР", TreatmentCategory.SZR),
            ]
            for label, cat in options:
                selected = state["category_filter"] == cat
                chip = ft.Container(
                    content=ft.Text(
                        label,
                        size=12,
                        weight=ft.FontWeight.BOLD if selected else ft.FontWeight.NORMAL,
                        color=ft.Colors.WHITE if selected else TEXT_PRIMARY,
                    ),
                    bgcolor=ACCENT_GREEN if selected else BG_CARD,
                    border=ft.Border.all(1, ACCENT_GREEN if selected else BORDER_LIGHT),
                    border_radius=ft.BorderRadius.all(16),
                    padding=ft.Padding.symmetric(horizontal=12, vertical=6),
                    on_click=lambda e, c=cat: set_filter(c),
                )
                filter_row.controls.append(chip)

        def set_filter(cat: Optional[TreatmentCategory]):
            state["category_filter"] = cat
            refresh_all()

        # --- Сводка и календарь ---
        def render_summary():
            stats = service.get_month_summary(
                state["year"], state["month"], category_filter=state["category_filter"]
            )
            lbl_summary.value = (
                f"Месяц: выполнено {stats['done']}/{stats['total']} ({stats['pct']}%) • "
                f"Сроков ожидания: {stats['active_withdrawals']}"
            )

        def render_calendar():
            lbl_month.value = f"{MONTH_NAMES_RU[state['month']]} {state['year']}"
            calendar_col.controls.clear()

            calendar_col.controls.append(
                ft.Row(
                    controls=[
                        ft.Container(
                            content=ft.Text(d, color=TEXT_SECONDARY, size=12, weight=ft.FontWeight.BOLD),
                            expand=1,
                            alignment=ft.Alignment.CENTER,
                        )
                        for d in WEEKDAY_NAMES
                    ]
                )
            )

            grid = service.get_month_grid(
                state["year"], state["month"], category_filter=state["category_filter"]
            )
            for week in grid:
                row_items = []
                for day in week:
                    if day.day_number:
                        is_sel = day.date == state["selected_date"]
                        border_color = (
                            ACCENT_GREEN
                            if is_sel
                            else ("#66BB6A" if day.is_today else "#E5E7EB")
                        )
                        border_w = 2 if is_sel else 1
                        cell = ft.Container(
                            content=ft.Column(
                                controls=[
                                    ft.Text(
                                        str(day.day_number),
                                        size=13,
                                        weight=ft.FontWeight.BOLD,
                                        color=TEXT_PRIMARY,
                                    ),
                                    ft.Container(
                                        width=7,
                                        height=7,
                                        border_radius=ft.BorderRadius.all(4),
                                        bgcolor=STATUS_COLORS[day.status],
                                    ),
                                ],
                                alignment=ft.MainAxisAlignment.CENTER,
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                spacing=2,
                            ),
                            expand=1,
                            height=44,
                            bgcolor=ACCENT_GREEN_SOFT if is_sel else BG_CARD,
                            border=ft.Border.all(border_w, border_color),
                            border_radius=ft.BorderRadius.all(6),
                            alignment=ft.Alignment.CENTER,
                            on_click=lambda e, d=day.date: select_day(d),
                        )
                    else:
                        cell = ft.Container(expand=1, height=44)
                    row_items.append(cell)
                calendar_col.controls.append(ft.Row(controls=row_items, spacing=3))

        def render_checklist():
            sel_d = state["selected_date"]
            lbl_day_title.value = f"Обработки на {sel_d.strftime('%d.%m.%Y')}"
            checklist_col.controls.clear()

            items = service.get_day_treatments(
                sel_d, category_filter=state["category_filter"]
            )
            if not items:
                checklist_col.controls.append(
                    ft.Text("Нет запланированных обработок", color=TEXT_SECONDARY)
                )
                return

            for item in items:
                def on_chk(e, it=item):
                    service.set_treatment_status(it, bool(e.control.value))
                    render_summary()
                    render_calendar()
                    render_withdrawals()
                    page.update()

                badge = CATEGORY_SHORT_LABELS[item.category]
                badge_bg = "#E3F2FD" if item.category == TreatmentCategory.VET else "#E8F5E9"
                badge_fg = "#0D47A1" if item.category == TreatmentCategory.VET else "#1B5E20"

                meta_parts = [f"{item.target_object} • {item.dosage_info}"]
                if item.withdrawal_days > 0:
                    w_txt = "Каренция" if item.category == TreatmentCategory.VET else "До уборки"
                    meta_parts.append(f"{w_txt}: {item.withdrawal_days} дн.")
                if item.responsible:
                    meta_parts.append(f"Отв.: {item.responsible}")
                if item.note:
                    meta_parts.append(item.note)

                card = ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Checkbox(
                                value=item.is_done,
                                on_change=on_chk,
                                active_color=ACCENT_GREEN,
                                check_color=ft.Colors.WHITE,
                            ),
                            ft.Column(
                                controls=[
                                    ft.Row(
                                        controls=[
                                            ft.Container(
                                                content=ft.Text(
                                                    badge,
                                                    size=10,
                                                    weight=ft.FontWeight.BOLD,
                                                    color=badge_fg,
                                                ),
                                                bgcolor=badge_bg,
                                                padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                                                border_radius=ft.BorderRadius.all(4),
                                            ),
                                            ft.Text(
                                                f"{item.time_str} — {item.prep_name}",
                                                weight=ft.FontWeight.BOLD,
                                                color=TEXT_PRIMARY,
                                                expand=True,
                                            ),
                                        ],
                                        spacing=6,
                                    ),
                                    ft.Text(
                                        "\n".join(meta_parts),
                                        size=12,
                                        color=TEXT_SECONDARY,
                                    ),
                                ],
                                spacing=3,
                                expand=True,
                            ),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.START,
                    ),
                    padding=ft.Padding.all(10),
                    bgcolor=BG_CARD,
                    border=ft.Border.all(1, BORDER_LIGHT),
                    border_radius=ft.BorderRadius.all(8),
                )
                checklist_col.controls.append(card)

        def render_preparations():
            preps_col.controls.clear()
            preps = service.list_preparations(category_filter=state["category_filter"])
            if not preps:
                preps_col.controls.append(
                    ft.Text("Список препаратов пуст", color=TEXT_SECONDARY)
                )
                return

            for prep in preps:
                badge = CATEGORY_SHORT_LABELS[prep.category]
                badge_bg = "#E3F2FD" if prep.category == TreatmentCategory.VET else "#E8F5E9"
                badge_fg = "#0D47A1" if prep.category == TreatmentCategory.VET else "#1B5E20"
                pause_badge = " [ПАУЗА]" if prep.is_paused else ""
                resp_line = f" • Отв.: {prep.responsible}" if prep.responsible else ""

                card = ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Column(
                                controls=[
                                    ft.Row(
                                        controls=[
                                            ft.Container(
                                                content=ft.Text(
                                                    badge,
                                                    size=10,
                                                    weight=ft.FontWeight.BOLD,
                                                    color=badge_fg,
                                                ),
                                                bgcolor=badge_bg,
                                                padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                                                border_radius=ft.BorderRadius.all(4),
                                            ),
                                            ft.Text(
                                                f"{prep.name}{pause_badge}",
                                                weight=ft.FontWeight.BOLD,
                                                color="#C62828" if prep.is_paused else TEXT_PRIMARY,
                                                expand=True,
                                            ),
                                        ],
                                        spacing=6,
                                    ),
                                    ft.Text(
                                        f"Объект: {prep.target_object}",
                                        size=12,
                                        color=TEXT_PRIMARY,
                                    ),
                                    ft.Text(
                                        f"{prep.format_dosage()} • {prep.format_withdrawal()}",
                                        size=12,
                                        color=TEXT_SECONDARY,
                                    ),
                                    ft.Text(
                                        f"{prep.format_schedule()}{resp_line}",
                                        size=12,
                                        color=TEXT_SECONDARY,
                                    ),
                                ],
                                spacing=2,
                                expand=True,
                            ),
                            ft.Column(
                                controls=[
                                    ft.IconButton(
                                        icon=ft.Icons.PLAY_ARROW if prep.is_paused else ft.Icons.PAUSE,
                                        icon_color=TEXT_PRIMARY,
                                        tooltip="Возобновить / Пауза",
                                        on_click=lambda e, p_id=prep.id: (
                                            service.toggle_pause(p_id),
                                            refresh_all(),
                                        ),
                                    ),
                                    ft.IconButton(
                                        icon=ft.Icons.EDIT,
                                        icon_color=TEXT_PRIMARY,
                                        tooltip="Изменить",
                                        on_click=lambda e, p=prep: open_prep_dialog(p),
                                    ),
                                    ft.IconButton(
                                        icon=ft.Icons.DELETE,
                                        icon_color="#C62828",
                                        tooltip="Удалить",
                                        on_click=lambda e, p_id=prep.id: (
                                            service.delete_preparation(p_id),
                                            refresh_all(),
                                        ),
                                    ),
                                ],
                                spacing=0,
                            ),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    padding=ft.Padding.all(10),
                    bgcolor=BG_CARD,
                    border=ft.Border.all(1, BORDER_LIGHT),
                    border_radius=ft.BorderRadius.all(8),
                )
                preps_col.controls.append(card)

        def render_withdrawals():
            withdrawals_col.controls.clear()
            alerts = service.get_active_withdrawals(
                date.today(), category_filter=state["category_filter"]
            )
            if not alerts:
                withdrawals_col.controls.append(
                    ft.Text(
                        "Активных сроков ожидания (каренции) нет.",
                        color=TEXT_SECONDARY,
                    )
                )
                return

            for alert in alerts:
                badge = CATEGORY_SHORT_LABELS[alert.category]
                kind = (
                    "Запрет реализации продукции (каренция)"
                    if alert.category == TreatmentCategory.VET
                    else "Ожидание до уборки урожая"
                )
                card = ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Column(
                                controls=[
                                    ft.Text(
                                        f"[{badge}] {alert.prep_name}",
                                        weight=ft.FontWeight.BOLD,
                                        color=TEXT_PRIMARY,
                                    ),
                                    ft.Text(
                                        alert.target_object,
                                        size=12,
                                        color=TEXT_PRIMARY,
                                    ),
                                    ft.Text(
                                        f"{kind}: от {alert.last_treatment_date.strftime('%d.%m.%Y')} "
                                        f"({alert.withdrawal_days} дн.)\n"
                                        f"Снятие ограничения: {alert.safe_date.strftime('%d.%m.%Y')}",
                                        size=12,
                                        color=TEXT_SECONDARY,
                                    ),
                                ],
                                spacing=2,
                                expand=True,
                            ),
                            ft.Container(
                                content=ft.Text(
                                    f"{alert.days_remaining} дн.",
                                    weight=ft.FontWeight.BOLD,
                                    color="#92400E",
                                ),
                                bgcolor="#FEF3C7",
                                border=ft.Border.all(1, "#F59E0B"),
                                border_radius=ft.BorderRadius.all(8),
                                padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                            ),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    padding=ft.Padding.all(10),
                    bgcolor=BG_WARN,
                    border=ft.Border.all(1, "#F59E0B"),
                    border_radius=ft.BorderRadius.all(8),
                )
                withdrawals_col.controls.append(card)

        def select_day(d: date):
            state["selected_date"] = d
            render_calendar()
            render_checklist()
            page.update()

        def prev_month(e):
            if state["month"] == 1:
                state["month"] = 12
                state["year"] -= 1
            else:
                state["month"] -= 1
            refresh_all()

        def next_month(e):
            if state["month"] == 12:
                state["month"] = 1
                state["year"] += 1
            else:
                state["month"] += 1
            refresh_all()

        def go_today(e):
            today = date.today()
            state["selected_date"] = today
            state["year"] = today.year
            state["month"] = today.month
            refresh_all()

        def refresh_all():
            render_filter_chips()
            render_summary()
            render_calendar()
            render_checklist()
            render_preparations()
            render_withdrawals()
            page.update()

        header_bar = ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Text(
                            "АгроЖурнал АПК",
                            size=18,
                            weight=ft.FontWeight.BOLD,
                            color="#1B5E20",
                        ),
                        filter_row,
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    wrap=True,
                ),
                lbl_summary,
            ],
            spacing=4,
        )

        nav_header = ft.Row(
            controls=[
                ft.IconButton(
                    ft.Icons.CHEVRON_LEFT,
                    icon_color=TEXT_PRIMARY,
                    on_click=prev_month,
                ),
                lbl_month,
                ft.Row(
                    controls=[
                        ft.TextButton(content="Сегодня", on_click=go_today),
                        ft.IconButton(
                            ft.Icons.CHEVRON_RIGHT,
                            icon_color=TEXT_PRIMARY,
                            on_click=next_month,
                        ),
                    ],
                    spacing=0,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        )

        calendar_view = ft.Column(
            controls=[
                nav_header,
                calendar_col,
                ft.Divider(color=BORDER_LIGHT),
                lbl_day_title,
                checklist_col,
            ],
            expand=True,
            spacing=6,
        )

        preps_view = ft.Column(
            controls=[
                ft.Button(
                    content="Добавить обработку",
                    icon=ft.Icons.ADD,
                    bgcolor=ACCENT_GREEN,
                    color=ft.Colors.WHITE,
                    on_click=lambda e: open_prep_dialog(),
                ),
                preps_col,
            ],
            expand=True,
            spacing=8,
        )

        wait_view = ft.Column(
            controls=[
                ft.Text(
                    "Действующие сроки ожидания (каренция по животноводству и период до уборки урожая):",
                    size=12,
                    color=TEXT_SECONDARY,
                ),
                withdrawals_col,
            ],
            expand=True,
            spacing=8,
        )

        body = ft.Container(content=calendar_view, expand=True)

        def on_nav_change(e):
            idx = e.control.selected_index
            if idx == 0:
                body.content = calendar_view
            elif idx == 1:
                body.content = preps_view
            else:
                body.content = wait_view
            page.update()

        page.navigation_bar = ft.NavigationBar(
            bgcolor=BG_CARD,
            indicator_color="#C8E6C9",
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.CALENDAR_MONTH, label="Календарь"),
                ft.NavigationBarDestination(icon=ft.Icons.SCIENCE, label="Препараты"),
                ft.NavigationBarDestination(icon=ft.Icons.WARNING_AMBER, label="Ожидание"),
            ],
            on_change=on_nav_change,
        )

        page.add(
            ft.Column(
                controls=[header_bar, body],
                expand=True,
                spacing=8,
            )
        )
        refresh_all()

    ft.run(main)
