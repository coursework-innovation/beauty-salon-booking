# F25. Материалы записки и защиты

## 1. Требования и проверки

Источник: [ТЗ 1.1](https://github.com/coursework-innovation/beauty-salon-booking/blob/feature/requirements/docs/TZ.md#5-функциональные-требования-fr01fr16). Таблица связывает требования с относящимися к ним сценариями F22; прохождение сценария не означает отдельной проверки каждого подпункта FR.

| Требование | Функция | Результаты проверок |
|---|---|---|
| FR01 | Регистрация | [T01](test-report.md#1-результаты-повторного-прогона) |
| FR02 | Вход и выход | [T01](test-report.md#1-результаты-повторного-прогона), [T13](test-report.md#1-результаты-повторного-прогона) |
| FR03 | Каталог мастеров | [T02](test-report.md#1-результаты-повторного-прогона), [T03](test-report.md#1-результаты-повторного-прогона) |
| FR04 | Профиль мастера | [T04](test-report.md#1-результаты-повторного-прогона), [T07](test-report.md#1-результаты-повторного-прогона), [T09](test-report.md#1-результаты-повторного-прогона) |
| FR05 | Каталог услуг | [T03](test-report.md#1-результаты-повторного-прогона), [T04](test-report.md#1-результаты-повторного-прогона) |
| FR06 | Акции и цены | [T03](test-report.md#1-результаты-повторного-прогона), [T04](test-report.md#1-результаты-повторного-прогона) |
| FR07 | Свободное время выбранного мастера | [T04](test-report.md#1-результаты-повторного-прогона) |
| FR08 | Свободное время любого мастера | [T04](test-report.md#1-результаты-повторного-прогона) |
| FR09 | Создание записи | [T05](test-report.md#1-результаты-повторного-прогона), [T16](test-report.md#1-результаты-повторного-прогона) |
| FR10 | Кабинет и отмена | [T06](test-report.md#1-результаты-повторного-прогона), [T16](test-report.md#1-результаты-повторного-прогона) |
| FR11 | Отзывы | [T07](test-report.md#1-результаты-повторного-прогона) |
| FR12 | Управление сменами | [T08](test-report.md#1-результаты-повторного-прогона) |
| FR13 | Работа мастера | [T07](test-report.md#1-результаты-повторного-прогона), [T08](test-report.md#1-результаты-повторного-прогона), [T09](test-report.md#1-результаты-повторного-прогона) |
| FR14 | Журнал красоты | [T10](test-report.md#1-результаты-повторного-прогона) |
| FR15 | Контент и история | [T10](test-report.md#1-результаты-повторного-прогона), [T11](test-report.md#1-результаты-повторного-прогона) |
| FR16 | Администрирование и статистика | [T11](test-report.md#1-результаты-повторного-прогона), [T12](test-report.md#1-результаты-повторного-прогона), [T13](test-report.md#1-результаты-повторного-прогона) |

Дополнительно: [сценарии приёмки](acceptance.md), [ER-диаграмма](er.md), [изображение ER](er.png), [скриншоты F23](https://github.com/coursework-innovation/beauty-salon-booking/pull/98/files) (1366, 800, 390 px), [маршруты](routes.md).

## 2. Результаты испытаний

- Приёмочные испытания: 16/16 успешно; локальные автотесты: 18/18 успешно. Источник: [протокол F22](test-report.md), SHA `7714a7d9f59f5d8e548a50e144ede22dfcd9eb94`.
- Проверены права доступа, конкурентная запись и сохранность данных. [SQL-проверки](audit-checks.md).
- CI F23: [успешный прогон](https://github.com/coursework-innovation/beauty-salon-booking/actions/runs/48764171490), SHA `00367b13e188003c50adb70175c295d5cad5dead`.
- CI первоначального F25: [успешный прогон](https://github.com/coursework-innovation/beauty-salon-booking/actions/runs/48764929579), SHA `7af3f78d6196fe12c344a9e5de649c05094c6c19`.
- Отдельный CI-прогон для SHA протокола F22 не найден; 18/18 — локальный результат, не результат указанных CI.
- F23 меняет адаптивность: в F22 проверялась сетка 3/3/2, после F23 требуется повтор T02 для 3/2/1.

## 3. Вклад участников

| Участник | Работа | PR |
|---|---|---|
| Санджи | Требования, маршруты, документация и ревью | [#85](https://github.com/coursework-innovation/beauty-salon-booking/pull/85), [#100](https://github.com/coursework-innovation/beauty-salon-booking/pull/100) |
| Роман | Серверная логика, CI и запуск | [#56](https://github.com/coursework-innovation/beauty-salon-booking/pull/56), [#57](https://github.com/coursework-innovation/beauty-salon-booking/pull/57), [#89](https://github.com/coursework-innovation/beauty-salon-booking/pull/89), [#97](https://github.com/coursework-innovation/beauty-salon-booking/pull/97) |
| Азалия | Интерфейс и адаптивность | [#48](https://github.com/coursework-innovation/beauty-salon-booking/pull/48), [#52](https://github.com/coursework-innovation/beauty-salon-booking/pull/52), [#98](https://github.com/coursework-innovation/beauty-salon-booking/pull/98) |
| Данил | База данных и целостность | [#43](https://github.com/coursework-innovation/beauty-salon-booking/pull/43), [#90](https://github.com/coursework-innovation/beauty-salon-booking/pull/90), [#99](https://github.com/coursework-innovation/beauty-salon-booking/pull/99) |
| Олег | Тестирование | [#87](https://github.com/coursework-innovation/beauty-salon-booking/pull/87), [#94](https://github.com/coursework-innovation/beauty-salon-booking/pull/94) |

## 4. Порядок защиты

Подготовка: запустить проект и seed по [README](../README.md). Пароль учебных аккаунтов — из первого вывода seed. Даты и время — по Москве.

| Участник | Демонстрация | Исходные данные |
|---|---|---|
| Азалия | Поиск мастеров и фильтрация | Гость, `/masters`, Наращивание, бюджет 1500/2500 ₽; Анна 1760 ₽ при действующей акции |
| Роман | Запись клиента | `ivan@dottie.invalid`, `/book` → `/cabinet`, Анна, Наращивание, 60 мин, свободный будущий слот (например 12:00) |
| Санджи | Проверки и результаты приёмки Олега | Иван и `alina@dottie.invalid`, два независимых сеанса `/book`, одинаковый свободный слот Анны, T05: 303/409; показать протокол F22 и T06 |
| Данил | Целостность БД и релиз | `admin@dottie.invalid`, `/manage/stats`, завершённый визит Анны; `db/checks.sql`, ограничения no_overlap и no_client_overlap, GitHub Actions и SHA релиза |

## 5. Итог

Материалы защиты собраны. Текущая базовая ветка dev на момент подготовки: `3fd9f9469ba71cfeff50474e79613d9ca39bf373` (не итоговый проверенный SHA).

Итоговый SHA и результаты повторной приёмки после объединения изменений: ожидаются. Командная репетиция: не подтверждена; после проведения записать дату, участников, SHA и результат каждого показа. До этого окончательная готовность не подтверждена.
