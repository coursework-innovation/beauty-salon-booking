# ER-диаграмма базы данных

![ER-диаграмма Dottie](er.png)

- Источник структуры и ограничений — [db/schema.sql](../db/schema.sql). На диаграмме 15 таблиц и 14 связей.
- Составные первичные ключи заданы для `tariffs`, `shifts` и `journal_issue_views`.
- Пустой `promotions.master_id` означает акцию для всех мастеров по услуге. При пустом `tariffs.price` берётся базовая цена услуги.
- `no_overlap` запрещает пересечения визитов одного мастера, а `no_client_overlap` — одного клиента. Оба используют интервалы вида `[начало, конец)` и исключают отменённые записи.
- `journal_issue_views` хранит число просмотров по паре «месяц, код выпуска». Коды выпусков задаются в [salon/dottie_journal.py](../salon/dottie_journal.py).

## Схема для редактирования

```mermaid
erDiagram
    users {
        serial id PK
        text name
        text email UK
        text password_hash
        text role
        boolean active
    }
    login_sessions {
        uuid jti PK
        integer user_id FK
        timestamptz expires_at
    }
    masters {
        integer id PK, FK
        text specialty
        text bio
        integer experience
        text photo
    }
    services {
        serial id PK
        text name UK
        text category
        integer duration
        numeric price "precision 10, scale 2"
        boolean active
    }
    tariffs {
        integer master_id PK, FK
        integer service_id PK, FK
        numeric price "precision 10, scale 2, nullable"
    }
    shifts {
        integer master_id PK, FK
        integer weekday PK
        time opens
        time closes
    }
    visits {
        serial id PK
        integer client_id FK
        integer master_id FK
        integer service_id FK
        timestamp starts
        timestamp ends
        numeric price "precision 10, scale 2"
        text status
    }
    reviews {
        integer visit_id PK, FK
        integer rating
        text body
    }
    works {
        serial id PK
        integer master_id FK
        text title
        text image
    }
    promotions {
        serial id PK
        text title
        integer service_id FK
        integer master_id FK "nullable"
        integer discount
        date begins
        date ends
    }
    trends {
        serial id PK
        date month
        text title
        text body
    }
    journal_issue_views {
        date month PK
        text issue_slug PK
        bigint views
    }
    brands {
        serial id PK
        text name UK
        text body
    }
    articles {
        serial id PK
        integer brand_id FK
        integer author_id FK
        text kind
        text title
        text body
    }
    seed_versions {
        text version PK
    }
    users ||--o{ login_sessions : user_id
    users ||--o| masters : id
    masters ||--o{ tariffs : master_id
    services ||--o{ tariffs : service_id
    masters ||--o{ shifts : master_id
    users ||--o{ visits : client_id
    masters ||--o{ visits : master_id
    services ||--o{ visits : service_id
    visits ||--o| reviews : visit_id
    masters ||--o{ works : master_id
    services ||--o{ promotions : service_id
    masters |o--o{ promotions : master_id
    brands ||--o{ articles : brand_id
    users ||--o{ articles : author_id
```
