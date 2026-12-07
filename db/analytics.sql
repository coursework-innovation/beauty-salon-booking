BEGIN;

-- дата создания старых записей неизвестна, поэтому добавляем значение по умолчанию отдельно
ALTER TABLE public.visits
    ADD COLUMN IF NOT EXISTS created_at timestamptz,
    ADD COLUMN IF NOT EXISTS original_price numeric(10, 2),
    ADD COLUMN IF NOT EXISTS discount_percent integer;
ALTER TABLE public.visits ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.visits'::regclass AND conname = 'visits_price_snapshot'
    ) THEN
        ALTER TABLE public.visits ADD CONSTRAINT visits_price_snapshot CHECK (
            (original_price IS NULL AND discount_percent IS NULL)
            OR (
                original_price IS NOT NULL
                AND discount_percent IS NOT NULL
                AND original_price >= 0
                AND discount_percent BETWEEN 0 AND 90
                AND price = ROUND(original_price * (100 - discount_percent) / 100, 2)
            )
        );
    END IF;
END
$$;

CREATE SCHEMA IF NOT EXISTS analytics;

CREATE OR REPLACE VIEW analytics.visits AS
SELECT id AS visit_id,
       client_id,
       master_id,
       service_id,
       starts,
       ends,
       created_at AT TIME ZONE 'Europe/Moscow' AS created_at,
       starts::date AS visit_date,
       (created_at AT TIME ZONE 'Europe/Moscow')::date AS booking_date,
       status,
       price,
       original_price,
       discount_percent
FROM public.visits;

CREATE OR REPLACE VIEW analytics.clients AS
SELECT DISTINCT client_id FROM analytics.visits;

CREATE OR REPLACE VIEW analytics.masters AS
SELECT m.id AS master_id, u.name, m.specialty
FROM public.masters m
JOIN public.users u ON u.id = m.id;

CREATE OR REPLACE VIEW analytics.services AS
SELECT id AS service_id, name, category, duration AS duration_minutes
FROM public.services;

-- законченный визит подтверждает, что мастер работал в этот день
CREATE OR REPLACE VIEW analytics.workdays AS
SELECT DISTINCT master_id, visit_date AS work_date
FROM analytics.visits
WHERE status = 'completed';

COMMIT;
