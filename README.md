# fitness-plan — AI скилл для анализа фитнес-данных

Персональный спортивный аналитик и тренер для Claude Code, Open Claw и Manus.

**Что делает:**
1. Читает экспорт с твоего фитнес-трекера
2. Строит отчёт о форме: VO2max, зоны ЧСС, объёмы, личные рекорды, флаги перетрена
3. Задаёт вопросы о целях и расписании
4. Генерирует персональный план тренировок с прогнозом
5. Сохраняет план в красивый PDF

**Поддерживаемые устройства:**
Garmin · Whoop · Polar · Suunto · Apple Watch · Fitbit · Coros · Amazfit/Zepp · Samsung Health · Oura Ring

**Требования:** Python 3 · `pip3 install reportlab` (только для PDF)

---

## Установка

### Claude Code

```bash
mkdir -p ~/.claude/skills/fitness-plan
curl -fsSL https://raw.githubusercontent.com/emelyanowcom/fitness-plan-skill/main/fitnessplan.md   -o ~/.claude/skills/fitness-plan/SKILL.md
curl -fsSL https://raw.githubusercontent.com/emelyanowcom/fitness-plan-skill/main/analyzer.py      -o ~/.claude/skills/fitness-plan/analyzer.py
curl -fsSL https://raw.githubusercontent.com/emelyanowcom/fitness-plan-skill/main/pdf_report.py    -o ~/.claude/skills/fitness-plan/pdf_report.py
curl -fsSL https://raw.githubusercontent.com/emelyanowcom/fitness-plan-skill/main/export-guides.md -o ~/.claude/skills/fitness-plan/export-guides.md
```

> `fitnessplan.md` переименовывается в `SKILL.md` — это требование Claude Code.

Запуск: `/fitness-plan` в чате.

---

### Open Claw

```bash
mkdir -p ~/.openclaw/skills/fitness-plan
curl -fsSL https://raw.githubusercontent.com/emelyanowcom/fitness-plan-skill/main/fitnessplan.md   -o ~/.openclaw/skills/fitness-plan/SKILL.md
curl -fsSL https://raw.githubusercontent.com/emelyanowcom/fitness-plan-skill/main/analyzer.py      -o ~/.openclaw/skills/fitness-plan/analyzer.py
curl -fsSL https://raw.githubusercontent.com/emelyanowcom/fitness-plan-skill/main/pdf_report.py    -o ~/.openclaw/skills/fitness-plan/pdf_report.py
curl -fsSL https://raw.githubusercontent.com/emelyanowcom/fitness-plan-skill/main/export-guides.md -o ~/.openclaw/skills/fitness-plan/export-guides.md
```

Если путь к скиллам отличается — найди его в **Settings → Skills** и замени `~/.openclaw/skills/`.

Запуск: `/fitness-plan` в чате.

---

### Manus

**Вариант A — вставить в системный промпт задачи:**

1. Открой новую задачу
2. В поле **Instructions / System prompt** вставь содержимое `fitnessplan.md`
3. Загрузи `analyzer.py`, `pdf_report.py`, `export-guides.md` как вложения
4. Напиши: *«Начни работу по инструкции из системного промпта»*

**Вариант B — сохранить как шаблон задачи:**

Повтори Вариант A и сохрани задачу как шаблон (**Save as template**) → в дальнейшем запускай из шаблона.

> Python и стандартные библиотеки в Manus sandbox уже доступны. Для PDF попроси: *«Если reportlab не установлен — выполни `pip install reportlab`»*

---

## Структура файлов

| Файл | Назначение |
|---|---|
| `fitnessplan.md` | Главный файл скилла (инструкции для Claude) |
| `analyzer.py` | Парсер экспортов → компактный JSON (~2 КБ) |
| `pdf_report.py` | Генератор PDF на reportlab, тёмная тема |
| `export-guides.md` | Пошаговые инструкции по выгрузке для 10 устройств |

---

## Как это работает

```
Экспорт трекера
      ↓
analyzer.py → JSON ~2 КБ
      ↓
Claude: отчёт о форме + вопросы о целях
      ↓
Claude: план тренировок
      ↓
pdf_report.py → PDF
```

Python делает тяжёлую работу с сырыми данными — Claude получает только компактное резюме, что минимизирует расход токенов.

---

## Известные особенности Garmin

- Расстояние хранится в **сантиметрах** (не метрах и не километрах)
- Время хранится в **миллисекундах**
- Поля ЧСС: `avgHr` / `maxHr` (не `averageHR` / `maxHR`)
- Зоны ЧСС: `hrTimeInZone_1..5` в миллисекундах на активность

---

## Лицензия

MIT
