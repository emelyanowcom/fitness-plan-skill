# Инструкции по выгрузке данных с фитнес-устройств

---

## GARMIN

**Полная выгрузка (рекомендуется — содержит всё):**
1. Зайди на **garmin.com** → войди в аккаунт
2. Вверху справа: иконка аккаунта → **Account Settings**
3. Слева: **Data Management** → **Export Your Data** → кнопка **Export Data**
4. На почту придёт письмо со ссылкой (обычно в течение 1–24 часов)
5. Скачай ZIP-архив (~несколько ГБ)
6. Распакуй. Нужные папки:
   - `DI_CONNECT/DI-Connect-Fitness/` → `*_summarizedActivities.json` (главный файл)
   - `DI_CONNECT/DI-Connect-Metrics/` → MetricsMaxMetData, TrainingHistory, RunRacePredictions
   - `DI_CONNECT/DI-Connect-Wellness/` → sleepData, heartRateZones, userBioMetrics

**Быстрый вариант (только активности):**
1. Войди на **connect.garmin.com**
2. Слева: Activities → выбери период
3. Кнопка Export (CSV или GPX для отдельных активностей)
> ⚠️ Для полного анализа нужна именно полная выгрузка с JSON-файлами.

**Что ожидать:** JSON-файлы с единицами: дистанция в **сантиметрах**, время в **миллисекундах**.

---

## WHOOP

1. Открой приложение WHOOP на телефоне
2. Внизу: иконка профиля → **Settings**
3. **Privacy** → **Request Data Export**
4. Подтверди запрос — на почту придёт письмо со ссылкой (до 24 часов)
5. Скачай ZIP. Ключевые файлы:
   - `physiological_cycles.csv` — ежедневные данные (восстановление, HRV, sleep)
   - `workouts.csv` — тренировки (нагрузка, зоны ЧСС)
   - `sleep.csv` — детализация сна
   - `journal_entries.csv` — дневник

**Что ожидать:** CSV, колонки с метриками Whoop (Strain, Recovery Score, HRV, RHR).

---

## POLAR

**Через сайт Polar Flow:**
1. Зайди на **flow.polar.com**
2. Вверху справа: иконка настроек (шестерёнка) → **Settings**
3. Вкладка **Account** → внизу кнопка **Export your data**
4. Выбери формат **JSON** (рекомендуется) или CSV
5. Скачай ZIP. Ключевые файлы:
   - `training-session.json` — тренировки
   - `daily-activity.json` — ежедневная активность
   - `sleep.json` — данные сна
   - `physical-info.json` — биометрия

**Через приложение Polar Flow:**
- Профиль → Settings → Export personal data (тот же результат)

**Что ожидать:** JSON и CSV, метрики в стандартных единицах (метры, секунды).

---

## SUUNTO

**Через Suunto App:**
1. Открой приложение Suunto на телефоне
2. Профиль (нижний правый угол) → Settings → **Export user data**
3. Подтверди — придёт письмо со ссылкой

**Через сайт:**
1. Зайди на **www.suunto.com** → войди
2. Аккаунт → Settings → Personal data → **Export**
3. Файлы активностей в формате FIT + CSV-сводка

**Альтернатива — Movescount / SuuntoPlus:**
- Отдельные тренировки можно скачать прямо с watch: подключи часы к компьютеру через Suunto Link

**Что ожидать:** FIT-файлы (бинарные, нужен конвертер) + CSV с сводными данными.
> ✅ Для анализа лучше всего подходит CSV-сводка из экспорта аккаунта.

---

## APPLE WATCH / APPLE HEALTH

**Стандартный экспорт (полный):**
1. На iPhone: откройте приложение **Здоровье (Health)**
2. Тапни на иконку профиля (вверху справа)
3. Прокрути вниз → **Экспортировать все данные здоровья**
4. Подтверди → создастся ZIP-архив
5. Поделись файлом на компьютер (AirDrop / iCloud Drive)
6. Распакуй. Главный файл: `apple_health_export/export.xml`

> ⚠️ Файл может быть очень большим (500 МБ — 5 ГБ). Анализатор обработает только нужные секции.

**Альтернатива — приложения-конвертеры:**
- **Health Auto Export** (App Store, бесплатно) — экспортирует отдельные метрики в CSV/JSON
- Рекомендуемые категории для экспорта: Workouts, HeartRate, RestingHeartRate, VO2Max, StepCount

**Что ожидать:** XML (большой) или CSV через сторонние приложения.

---

## FITBIT

1. Зайди на **fitbit.com** в браузере
2. Вверху справа: иконка аккаунта → **Settings**
3. Слева: **Data Export** → выбери **Request Data Export**
4. Выбери диапазон дат → **Request Data**
5. На почту придёт уведомление (до 48 часов)
6. Скачай ZIP. Ключевые папки/файлы:
   - `user-export/exercise.csv` — тренировки
   - `user-export/heart_rate-YYYY-MM-DD.json` — ЧСС по дням
   - `user-export/sleep-YYYY-MM-DD.json` — сон
   - `user-export/resting_heart_rate.csv` — ЧСС покоя

**Быстрый вариант:**
- В приложении Fitbit: Профиль → Fitbit Settings → Export Fitbit Data

**Что ожидать:** Смесь CSV и JSON, метрики в стандартных единицах.

---

## COROS

**Через мобильное приложение:**
1. Открой приложение COROS
2. Профиль → Settings → **Export Data**
3. Выбери период и тип данных → Download
4. Файлы в формате FIT

**Через веб-платформу:**
1. Зайди на **training.coros.com**
2. Вверху справа: Settings → **Data Export**
3. Выбери диапазон дат → Export

**Что ожидать:** FIT-файлы на каждую тренировку + CSV-сводка.

---

## AMAZFIT / ZEPP

1. Открой приложение **Zepp** на телефоне
2. Профиль → **Personal Data** → **Export Data**
3. Выбери данные для экспорта → Request Export
4. Ссылка на скачивание придёт на почту
5. ZIP с CSV-файлами:
   - `activity.csv` — активность по дням
   - `sport_data.csv` — тренировки
   - `sleep_data.csv` — сон
   - `heart_rate.csv` — ЧСС

**Что ожидать:** CSV, дата/время, метрики в стандартных единицах.

---

## SAMSUNG HEALTH

1. Откройте приложение **Samsung Health** на телефоне
2. Нажмите на три точки (⋮) вверху справа → **Settings**
3. **Управление данными** (Data Management) → **Скачать личные данные**
4. Выберите период → Запросить → на почту придёт ссылка (до 24 ч)
5. ZIP с JSON-файлами по каждому типу данных:
   - `exercise.json` — тренировки
   - `heart_rate.json` — ЧСС
   - `sleep.json` — сон
   - `floors_climbed.json`, `steps_daily_trend.json` — активность

**Что ожидать:** JSON, метрики в стандартных единицах.

---

## OURA RING

**Через веб-интерфейс:**
1. Зайди на **cloud.ouraring.com** → войди
2. Вверху справа: Account → **Data Export** → **Export Data**
3. Скачай ZIP с CSV:
   - `oura_sleep_YYYY-MM-DD_YYYY-MM-DD.csv`
   - `oura_activity_YYYY-MM-DD_YYYY-MM-DD.csv`
   - `oura_readiness_YYYY-MM-DD_YYYY-MM-DD.csv`

**Через API (для разработчиков):**
- cloud.ouraring.com → Account → Data Access → Create a Personal Access Token

**Что ожидать:** CSV с ежедневными данными (сон, готовность, активность).
Oura специализируется на восстановлении — спортивных метрик (VO2max, скорость) нет.

---

## ФОРМАТЫ И ЧТО УМЕЕТ АНАЛИЗАТОР

| Устройство | Основной формат | Полнота анализа |
|---|---|---|
| Garmin (полная выгрузка) | JSON | ★★★★★ |
| Polar | JSON/CSV | ★★★★☆ |
| Whoop | CSV | ★★★★☆ |
| Samsung Health | JSON | ★★★★☆ |
| Fitbit | CSV+JSON | ★★★☆☆ |
| Amazfit/Zepp | CSV | ★★★☆☆ |
| Apple Health | XML | ★★★☆☆ |
| Suunto | CSV+FIT | ★★★☆☆ |
| Coros | FIT+CSV | ★★☆☆☆ |
| Oura Ring | CSV | ★★☆☆☆ (восстановление) |
