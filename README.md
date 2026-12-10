# beauty-salon-booking
Веб-приложение для записи на приём в салон красоты. Курсовой проект с использованием FastAPI, PostgreSQL и React.

### Обновление существующей базы Dottie

Для тома, где уже была услуга «Гель-лак», выполни из корня проекта:

```sh
docker compose exec -T db psql -U beauty -d beauty -v ON_ERROR_STOP=1 < db/migrations/rename-nail-service.sql
```

Услуга станет называться «Наращивание». Её ID и связанные записи сохранятся. В новой базе исходное название задаёт seed.

### Полные выпуски журнала

Обложки доступны сразу после запуска. Чтобы включить чтение полных выпусков, положи исходные PDF в `instance/journal-issues/`, сохранив имена из списка в `salon/dottie_journal.py`. Docker Compose подключает папку `instance` к приложению. В ней также хранятся подготовленные страницы и трек, выбранный администратором.

Для существующей базы добавь таблицу просмотров и обнови учебные советы в журнале.

```sh
docker compose exec -T db psql -U beauty -d beauty -v ON_ERROR_STOP=1 < db/migrations/journal-issue-views.sql
docker compose exec web flask --app salon seed
```
