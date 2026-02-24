#!/usr/bin/env python3
"""
Fitness Plan PDF Generator
Принимает JSON-отчёт от Claude и генерирует PDF.

Usage: python3 pdf_report.py <OUTPUT_PATH> '<JSON>'
  OUTPUT_PATH — куда сохранить PDF (например ~/Downloads/my_plan.pdf)
  JSON        — компактный JSON со структурой отчёта (см. ниже)

JSON-структура (все поля опциональны):
{
  "athlete": {"name": "...", "age": 40, "height_cm": 178, "weight_kg": 74.6,
              "hr_rest": 42, "hr_max": 187, "vo2max": 52, "device": "Garmin"},
  "zones": [
    {"zone": "Z1", "name": "Восстановление", "bpm": "<122", "rpe": "1–2"},
    ...
  ],
  "report": {
    "vo2max_est": 52, "vo2max_device": 55,
    "weekly_km": 25, "weekly_sessions": 4,
    "flags": ["Мало Z2", "Рост объёма +52%"],
    "prs": {"5км": "21:53", "10км": "46:01", "21км": "1:56:00"}
  },
  "plan": {
    "goal": "VO2max + антистарение",
    "duration_weeks": 12,
    "days_per_week": 4,
    "phases": [
      {"name": "Фундамент", "weeks": "1–4", "focus": "Базовый объём"},
      {"name": "Развитие",  "weeks": "5–8", "focus": "Интервалы"},
      {"name": "Пик",       "weeks": "9–12","focus": "Норвежский 4×4"}
    ],
    "schedule": [
      {"day": "Понедельник", "type": "Интервалы", "duration": "50 мин",
       "detail": "Разм. 10 мин → 4×4 мин 90-93% ЧСС макс (3 мин лёгко) → Замин. 10 мин"},
      ...
    ],
    "forecast": [
      {"period": "3 мес", "vo2max": "+2–3", "note": "Адаптация к нагрузке"},
      {"period": "6 мес", "vo2max": "+4–5", "note": "Устойчивый рост"},
      {"period": "12 мес","vo2max": "+6–8", "note": "Выход на плато улучшений"}
    ]
  }
}
"""

import sys
import os
import json
import datetime

# ─── REPORTLAB IMPORTS ────────────────────────────────────────────────────────
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                     Table, TableStyle, PageBreak, HRFlowable)
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
except ImportError:
    print("Ошибка: reportlab не установлен. Установи: pip3 install reportlab", file=sys.stderr)
    sys.exit(1)

# ─── ЦВЕТОВАЯ СХЕМА ───────────────────────────────────────────────────────────
C_BG      = colors.HexColor("#1A1A2E")   # тёмно-синий фон
C_CARD    = colors.HexColor("#16213E")   # карточки
C_ACCENT  = colors.HexColor("#0F3460")   # акцент
C_HL      = colors.HexColor("#E94560")   # красный хайлайт
C_GREEN   = colors.HexColor("#4CAF50")   # зелёный
C_YELLOW  = colors.HexColor("#FFD700")   # жёлтый
C_WHITE   = colors.white
C_GRAY    = colors.HexColor("#AAAAAA")
C_LGRAY   = colors.HexColor("#2A2A4A")   # светло-тёмный для чередования строк

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm

# ─── ШРИФТ ────────────────────────────────────────────────────────────────────
FONT_REG  = "Helvetica"
FONT_BOLD = "Helvetica-Bold"

def _try_register_font():
    """Пробуем зарегистрировать Unicode-шрифт для кириллицы."""
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        os.path.expanduser("~/Library/Fonts/Arial.ttf"),
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont("CustomFont", path))
                bold_path = path.replace(".ttf", " Bold.ttf").replace(
                    "Regular", "Bold").replace("Sans.ttf", "Sans-Bold.ttf")
                if os.path.exists(bold_path):
                    pdfmetrics.registerFont(TTFont("CustomFontBold", bold_path))
                    return "CustomFont", "CustomFontBold"
                return "CustomFont", "CustomFont"
            except Exception:
                continue
    return "Helvetica", "Helvetica-Bold"


# ─── СТИЛИ ────────────────────────────────────────────────────────────────────
def make_styles(reg, bold):
    base = dict(fontName=reg, textColor=C_WHITE, leading=14)
    return {
        "h1":    ParagraphStyle("h1",    fontName=bold,  fontSize=22, textColor=C_HL,    spaceAfter=4,  leading=26),
        "h2":    ParagraphStyle("h2",    fontName=bold,  fontSize=14, textColor=C_YELLOW, spaceAfter=3, leading=18),
        "h3":    ParagraphStyle("h3",    fontName=bold,  fontSize=11, textColor=C_WHITE,  spaceAfter=2, leading=14),
        "body":  ParagraphStyle("body",  fontName=reg,   fontSize=9,  textColor=C_WHITE,  spaceAfter=2, leading=13),
        "small": ParagraphStyle("small", fontName=reg,   fontSize=8,  textColor=C_GRAY,   spaceAfter=1, leading=11),
        "flag":  ParagraphStyle("flag",  fontName=bold,  fontSize=9,  textColor=C_HL,     spaceAfter=2, leading=13),
        "cover": ParagraphStyle("cover", fontName=bold,  fontSize=32, textColor=C_WHITE,  leading=38),
        "sub":   ParagraphStyle("sub",   fontName=reg,   fontSize=12, textColor=C_GRAY,   leading=16),
    }


def _ts(*cols_rows):
    """TableStyle helper."""
    return TableStyle(list(cols_rows))


def _tbl(data, col_widths, styles):
    t = Table(data, colWidths=col_widths)
    t.setStyle(TableStyle(styles))
    return t


# ─── ФОНОВЫЙ ПРЯМОУГОЛЬНИК (через PageTemplate) ───────────────────────────────
def _on_page(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(C_BG)
    canvas.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)
    # нижний колонтитул
    canvas.setFont(FONT_REG, 7)
    canvas.setFillColor(C_GRAY)
    canvas.drawString(MARGIN, 10 * mm,
                      f"Создано {datetime.datetime.now().strftime('%d.%m.%Y')}  |  Fitness Plan by Claude")
    canvas.restoreState()


# ─── СТРОИТЕЛИ СЕКЦИЙ ─────────────────────────────────────────────────────────

def build_cover(data, styles):
    athlete = data.get("athlete", {})
    name = athlete.get("name", "Атлет")
    goal = data.get("plan", {}).get("goal", "Персональный план тренировок")
    dur  = data.get("plan", {}).get("duration_weeks", "")
    device = athlete.get("device", "")
    elems = [
        Spacer(1, 40 * mm),
        Paragraph("FITNESS PLAN", styles["cover"]),
        Spacer(1, 4 * mm),
        Paragraph(goal, styles["h2"]),
        Spacer(1, 8 * mm),
    ]
    bio_lines = []
    if name and name != "Атлет":
        bio_lines.append(f"Атлет: {name}")
    for k, label in [("age","Возраст"), ("height_cm","Рост"), ("weight_kg","Вес"),
                      ("hr_rest","ЧСС покоя"), ("hr_max","ЧСС макс"), ("vo2max","VO2max")]:
        v = athlete.get(k)
        if v:
            units = {"height_cm":"см","weight_kg":"кг","hr_rest":"уд/мин",
                     "hr_max":"уд/мин","vo2max":"мл/кг/мин","age":"лет"}.get(k,"")
            bio_lines.append(f"{label}: {v} {units}")
    if device:
        bio_lines.append(f"Трекер: {device}")
    if dur:
        bio_lines.append(f"Длительность плана: {dur} недель")
    for line in bio_lines:
        elems.append(Paragraph(line, styles["body"]))
    elems.append(Spacer(1, 30 * mm))
    elems.append(Paragraph(
        f"Сгенерировано Claude · {datetime.datetime.now().strftime('%d %B %Y')}",
        styles["small"]))
    return elems


def build_report_section(report, styles):
    elems = [Paragraph("Анализ текущей формы", styles["h1"]),
             HRFlowable(width="100%", color=C_HL, thickness=1, spaceAfter=6)]

    # Ключевые метрики
    km_data = []
    r = report or {}
    pairs = [
        ("VO2max (устройство)", f"{r.get('vo2max_device','-')} мл/кг/мин"),
        ("VO2max (расчётный)",  f"{r.get('vo2max_est','-')} мл/кг/мин"),
        ("Объём / неделю",      f"{r.get('weekly_km','-')} км"),
        ("Тренировок / неделю", str(r.get("weekly_sessions", "-"))),
    ]
    for label, val in pairs:
        km_data.append([Paragraph(label, styles["small"]),
                        Paragraph(val,   styles["h3"])])

    if km_data:
        col_w = (PAGE_W - 2 * MARGIN) / 2
        t = Table([[km_data[i], km_data[i+1]] for i in range(0, len(km_data)-1, 2)],
                  colWidths=[col_w, col_w])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,-1), C_CARD),
            ("ROWBACKGROUNDS", (0,0),(-1,-1), [C_CARD, C_LGRAY]),
            ("TOPPADDING",   (0,0),(-1,-1), 6),
            ("BOTTOMPADDING",(0,0),(-1,-1), 6),
            ("LEFTPADDING",  (0,0),(-1,-1), 8),
            ("BOX",         (0,0),(-1,-1), 0.5, C_ACCENT),
        ]))
        elems += [t, Spacer(1, 6 * mm)]

    # Личные рекорды
    prs = r.get("prs", {})
    if prs:
        elems.append(Paragraph("Личные рекорды", styles["h2"]))
        pr_rows = [[Paragraph("Дистанция", styles["small"]),
                    Paragraph("Время",     styles["small"]),
                    Paragraph("Темп",      styles["small"])]]
        for dist, val in sorted(prs.items()):
            if isinstance(val, dict):
                t_str = val.get("time", str(val))
                p_str = val.get("pace", "—")
            else:
                t_str = str(val)
                p_str = "—"
            pr_rows.append([Paragraph(dist, styles["body"]),
                             Paragraph(t_str, styles["h3"]),
                             Paragraph(p_str, styles["body"])])
        cw = [(PAGE_W - 2*MARGIN) * x for x in (0.35, 0.35, 0.30)]
        elems.append(_tbl(pr_rows, cw, [
            ("BACKGROUND",   (0,0),(-1,0),  C_ACCENT),
            ("ROWBACKGROUNDS",(0,1),(-1,-1), [C_CARD, C_LGRAY]),
            ("TOPPADDING",   (0,0),(-1,-1), 5),
            ("BOTTOMPADDING",(0,0),(-1,-1), 5),
            ("LEFTPADDING",  (0,0),(-1,-1), 6),
            ("BOX",          (0,0),(-1,-1), 0.5, C_ACCENT),
        ]))
        elems.append(Spacer(1, 4*mm))

    # Флаги
    flags = r.get("flags", [])
    if flags:
        elems.append(Paragraph("Выявленные проблемы", styles["h2"]))
        for f in flags:
            elems.append(Paragraph(f"• {f}", styles["flag"]))
        elems.append(Spacer(1, 4*mm))

    return elems


def build_zones(zones, styles):
    if not zones:
        return []
    elems = [Paragraph("Пульсовые зоны", styles["h2"])]
    ZONE_COLORS = [C_GREEN, colors.HexColor("#8BC34A"),
                   C_YELLOW, colors.HexColor("#FF9800"), C_HL]
    rows = [[Paragraph(h, styles["small"]) for h in
             ["Зона", "Название", "ЧСС", "RPE", "Описание"]]]
    for i, z in enumerate(zones):
        rows.append([
            Paragraph(z.get("zone",""), styles["h3"]),
            Paragraph(z.get("name",""), styles["body"]),
            Paragraph(z.get("bpm",""),  styles["body"]),
            Paragraph(z.get("rpe",""),  styles["small"]),
            Paragraph(z.get("desc",""), styles["small"]),
        ])
    cw = [(PAGE_W-2*MARGIN)*x for x in (0.08, 0.22, 0.18, 0.10, 0.42)]
    ts_list = [
        ("BACKGROUND",    (0,0), (-1,0),  C_ACCENT),
        ("ROWBACKGROUNDS",(0,1), (-1,-1), [C_CARD, C_LGRAY]),
        ("TOPPADDING",    (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 6),
        ("BOX",           (0,0), (-1,-1), 0.5, C_ACCENT),
    ]
    for i in range(min(len(ZONE_COLORS), len(rows)-1)):
        ts_list.append(("TEXTCOLOR", (0, i+1), (0, i+1), ZONE_COLORS[i]))
    elems.append(_tbl(rows, cw, ts_list))
    elems.append(Spacer(1, 6*mm))
    return elems


def build_schedule(schedule, styles):
    if not schedule:
        return []
    elems = [Paragraph("Расписание недели", styles["h2"])]
    rows = [[Paragraph(h, styles["small"]) for h in
             ["День", "Тип", "Длит.", "Акцент"]]]
    for s in schedule:
        rows.append([
            Paragraph(s.get("day",""), styles["h3"]),
            Paragraph(s.get("type",""), styles["body"]),
            Paragraph(s.get("duration",""), styles["body"]),
            Paragraph(s.get("detail",""), styles["small"]),
        ])
    cw = [(PAGE_W-2*MARGIN)*x for x in (0.18, 0.18, 0.12, 0.52)]
    elems.append(_tbl(rows, cw, [
        ("BACKGROUND",    (0,0), (-1,0),  C_ACCENT),
        ("ROWBACKGROUNDS",(0,1), (-1,-1), [C_CARD, C_LGRAY]),
        ("TOPPADDING",    (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 6),
        ("BOX",           (0,0), (-1,-1), 0.5, C_ACCENT),
        ("VALIGN",        (0,0), (-1,-1), "TOP"),
    ]))
    elems.append(Spacer(1, 6*mm))
    return elems


def build_phases(phases, styles):
    if not phases:
        return []
    elems = [Paragraph("Фазы плана", styles["h2"])]
    rows = [[Paragraph(h, styles["small"]) for h in
             ["Фаза", "Недели", "Фокус"]]]
    for p in phases:
        rows.append([
            Paragraph(p.get("name",""),  styles["h3"]),
            Paragraph(p.get("weeks",""), styles["body"]),
            Paragraph(p.get("focus",""), styles["body"]),
        ])
    cw = [(PAGE_W-2*MARGIN)*x for x in (0.30, 0.15, 0.55)]
    elems.append(_tbl(rows, cw, [
        ("BACKGROUND",    (0,0), (-1,0),  C_ACCENT),
        ("ROWBACKGROUNDS",(0,1), (-1,-1), [C_CARD, C_LGRAY]),
        ("TOPPADDING",    (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 6),
        ("BOX",           (0,0), (-1,-1), 0.5, C_ACCENT),
    ]))
    elems.append(Spacer(1, 6*mm))
    return elems


def build_forecast(forecast, styles):
    if not forecast:
        return []
    elems = [Paragraph("Прогноз", styles["h2"])]
    rows = [[Paragraph(h, styles["small"]) for h in
             ["Период", "VO2max", "Комментарий"]]]
    for f in forecast:
        rows.append([
            Paragraph(f.get("period",""), styles["h3"]),
            Paragraph(f.get("vo2max",""), styles["body"]),
            Paragraph(f.get("note",""),   styles["body"]),
        ])
    cw = [(PAGE_W-2*MARGIN)*x for x in (0.20, 0.20, 0.60)]
    elems.append(_tbl(rows, cw, [
        ("BACKGROUND",    (0,0), (-1,0),  C_ACCENT),
        ("ROWBACKGROUNDS",(0,1), (-1,-1), [C_CARD, C_LGRAY]),
        ("TOPPADDING",    (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 6),
        ("BOX",           (0,0), (-1,-1), 0.5, C_ACCENT),
    ]))
    return elems


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def generate(output_path, data):
    reg, bold = _try_register_font()
    global FONT_REG, FONT_BOLD
    FONT_REG, FONT_BOLD = reg, bold
    styles = make_styles(reg, bold)

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=MARGIN,  bottomMargin=18*mm,
    )

    story = []

    # Обложка
    story += build_cover(data, styles)
    story.append(PageBreak())

    # Анализ формы
    story += build_report_section(data.get("report", {}), styles)

    # Зоны ЧСС
    story += build_zones(data.get("zones", []), styles)
    story.append(PageBreak())

    # План
    plan = data.get("plan", {})
    story.append(Paragraph("Тренировочный план", styles["h1"]))
    story.append(HRFlowable(width="100%", color=C_HL, thickness=1, spaceAfter=6))

    if plan.get("goal"):
        story.append(Paragraph(f"Цель: {plan['goal']}", styles["h3"]))
        story.append(Spacer(1, 4*mm))

    story += build_schedule(plan.get("schedule", []), styles)
    story += build_phases(plan.get("phases", []), styles)
    story.append(PageBreak())

    # Прогноз
    story += build_forecast(plan.get("forecast", []), styles)
    story.append(Spacer(1, 10*mm))

    # Правила
    rules = plan.get("rules", [])
    if rules:
        story.append(Paragraph("Правила плана", styles["h2"]))
        for rule in rules:
            story.append(Paragraph(f"• {rule}", styles["body"]))

    doc.build(story, onFirstPage=_on_page, onLaterPages=_on_page)
    print(f"PDF сохранён: {output_path}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Использование: pdf_report.py <ПУТЬ_ВЫВОДА> '<JSON>'", file=sys.stderr)
        sys.exit(1)

    output = os.path.expanduser(sys.argv[1])
    try:
        data = json.loads(sys.argv[2])
    except json.JSONDecodeError as e:
        print(f"Ошибка парсинга JSON: {e}", file=sys.stderr)
        sys.exit(1)

    generate(output, data)
