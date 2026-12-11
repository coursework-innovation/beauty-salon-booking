# Dottie — Beauty Booking

Сайт записи в салон красоты. Приложение использует Python 3.12, Flask, Jinja и PostgreSQL 16. Docker Compose поднимает сервисы `web` и `db`.

## Первый запуск в PowerShell

Запусти Docker Desktop. Из отдельной папки скачай рабочую ветку `dev`.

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
$bookingUrl = "http://$(docker compose port web 5000)"
Invoke-RestMethod "$bookingUrl/health"
docker compose exec -T web flask --app salon seed
"$bookingUrl/login"
```

После запуска `/health` возвращает `status: ok`. Открой адрес входа, напечатанный последней командой. Первый `seed` печатает общий пароль учебных аккаунтов. Для входа используй `ivan@dottie.invalid` (клиент), `anna@dottie.invalid` (мастер) или `admin@dottie.invalid` (администратор). Повторный `seed` сохраняет старый пароль и визиты.

## Репетиция с пустым томом

В отдельной копии проекта открой новый терминал PowerShell. До первого запуска задай отдельное имя проекта Compose и свободный порт.

```powershell
$env:COMPOSE_PROJECT_NAME = 'beauty-rehearsal'
$env:BOOKING_PORT = '5116'
docker volume ls --filter "label=com.docker.compose.project=$env:COMPOSE_PROJECT_NAME" --format '{{.Name}}'
```

Для запуска с нуля список томов должен быть пустым. Если команда вывела том, выбери другое имя проекта. В этом же терминале выполни команды из раздела «Первый запуск в PowerShell», начиная с создания `.env`.

1. Открой выведенный адрес входа и войди как `ivan@dottie.invalid` с паролем из вывода `seed`.
2. Нажми «Записаться», выбери услугу, мастера и свободное время на будущую дату. Подтверди запись и запиши номер визита из уведомления «Запись №… создана». В карточке в разделе «Мои записи» запиши мастера, дату, интервал, цену и статус.
3. В том же терминале останови оба сервиса и запусти их снова.

   ```powershell
   docker compose stop
   docker compose up -d --wait
   Invoke-RestMethod "$bookingUrl/health"
   ```

4. В том же терминале введи номер визита из уведомления, чтобы получить адрес карточки.

   ```powershell
   $visitNumber = Read-Host 'Номер визита из уведомления'
   "$bookingUrl/cabinet#visit-$visitNumber"
   ```

   Открой выведенный адрес в браузере. Если потребуется войти, войди как `ivan@dottie.invalid` и открой тот же адрес ещё раз. В карточке сверь мастера, дату, интервал и цену. Статус должен быть «Запланирована». Для передачи результата укажи коммит (`git rev-parse --short HEAD`) и номер визита.
5. По окончании останови репетиционный стенд командой `docker compose stop` и закрой отдельный терминал. Compose сохранит том репетиции.

Ожидаемый результат описан в сценарии T16 в [листе приёмки](docs/acceptance.md).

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
