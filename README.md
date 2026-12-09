# beauty-salon-booking
Веб-приложение для записи на приём в салон красоты. Курсовой проект с использованием FastAPI, PostgreSQL и React.

### Обновление существующей базы Dottie

Для тома, где уже была услуга «Гель-лак», выполни из корня проекта:

```sh
docker compose exec -T db psql -U beauty -d beauty -v ON_ERROR_STOP=1 < db/migrations/rename-nail-service.sql
```

Услуга станет называться «Наращивание». Её ID и связанные записи сохранятся. В новой базе исходное название задаёт seed.
