# Dottie — Beauty Booking

Сайт записи в салон красоты. Приложение использует Python 3.12, Flask, Jinja и PostgreSQL 16. Docker Compose поднимает сервисы `web` и `db`.

## Первый запуск в PowerShell

Открой Docker Desktop и запусти команды из отдельной папки. Пример скачивает рабочую ветку `dev`.

```powershell
git clone --branch dev https://github.com/coursework-innovation/beauty-salon-booking.git
Set-Location beauty-salon-booking
```

Создай `.env` с уникальным паролем базы и ключом Flask длиной от 32 символов. При повторном запуске используй прежний `.env`, чтобы сохранить доступ к существующему тому и сессиям.

```powershell
if (-not (Test-Path -LiteralPath .env)) {
    $bookingPassword = [Guid]::NewGuid().ToString('N')
    $bookingSecret = [Guid]::NewGuid().ToString('N') + [Guid]::NewGuid().ToString('N')
    @("POSTGRES_PASSWORD=$bookingPassword", "SECRET_KEY=$bookingSecret") | Set-Content -Encoding ascii .env
}

docker compose up -d --build --wait
Invoke-RestMethod http://127.0.0.1:5000/health
docker compose exec -T web flask --app salon seed
```

Открой [страницу входа](http://127.0.0.1:5000/login). Первый `seed` печатает общий пароль учебных аккаунтов. Для входа используй `ivan@dottie.invalid` (клиент), `anna@dottie.invalid` (мастер) или `admin@dottie.invalid` (администратор). Повторный `seed` сохраняет старый пароль и визиты.

Для отдельной репетиции задай в отдельном терминале другой проект Compose и свободный порт **до первого `up`**.

```powershell
$env:COMPOSE_PROJECT_NAME = 'beauty-rehearsal'
$env:BOOKING_PORT = '5096'
```

В таком режиме используй `http://127.0.0.1:5096/` и тот же порт для `/health`. `docker compose stop` останавливает сервисы, а `docker compose up -d --wait` запускает их на том же томе. Проверь сохранность записи по шагам T16.

## Обновление существующей базы

Выполни команды из корня проекта в период, когда запись в салон можно приостановить. Для нового тома миграции уже учтены в начальной схеме и демоданных.

```powershell
docker compose stop web
docker compose up -d --wait db

foreach ($migration in 'rename-nail-service.sql', 'journal-issue-views.sql', 'prevent-client-overlap.sql') {
    docker compose cp "db/migrations/$migration" "db:/tmp/$migration"
    if ($LASTEXITCODE -ne 0) { throw "Не удалось скопировать $migration" }
    docker compose exec -T db psql -U beauty -d beauty -v ON_ERROR_STOP=1 -f "/tmp/$migration"
    if ($LASTEXITCODE -ne 0) { throw "Не удалось выполнить $migration" }
}

docker compose up -d --build --wait
docker compose exec -T web flask --app salon seed
```

Первая миграция переименовывает «Гель-лак» в «Наращивание» с сохранением ID услуги и связанных записей. Вторая создаёт таблицу просмотров журнала. Третья выводит пересекающиеся записи клиентов и добавляет ограничение `no_client_overlap`. Если ограничение не добавилось, PostgreSQL откатывает эту миграцию. Передай список пересечений команде, согласуй исправления данных и повтори запуск.

## Журнал

Обложки доступны сразу. Для чтения выпусков положи исходные PDF в `instance/journal-issues/` с именами из `salon/dottie_journal.py`. Compose подключает `instance` к приложению. В этой же папке хранятся подготовленные страницы и трек, выбранный администратором.

## Проверка

После `seed` проверь роли, действующую цену Анны и ограничения базы. Пока учебная акция активна, «Наращивание» у Анны стоит 1 760 ₽. Оба счётчика пересечений должны быть равны нулю.

```powershell
docker compose cp db/checks.sql db:/tmp/booking-checks.sql
docker compose exec -T db psql -U beauty -d beauty -v ON_ERROR_STOP=1 -f /tmp/booking-checks.sql
```

- [Сценарии приёмки](docs/acceptance.md)
- [Маршруты и формы](docs/routes.md)
- [ER-диаграмма PostgreSQL](docs/er.md)
