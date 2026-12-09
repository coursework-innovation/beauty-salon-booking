BEGIN;

LOCK TABLE visits IN ACCESS EXCLUSIVE MODE;

SELECT
    first_visit.client_id,
    first_visit.id AS first_visit_id,
    second_visit.id AS second_visit_id,
    first_visit.master_id AS first_master_id,
    second_visit.master_id AS second_master_id,
    first_visit.starts AS first_starts,
    first_visit.ends AS first_ends,
    second_visit.starts AS second_starts,
    second_visit.ends AS second_ends
FROM visits AS first_visit
JOIN visits AS second_visit
  ON first_visit.client_id = second_visit.client_id
 AND first_visit.id < second_visit.id
 AND tsrange(first_visit.starts, first_visit.ends, '[)')
     && tsrange(second_visit.starts, second_visit.ends, '[)')
WHERE first_visit.status <> 'cancelled'
  AND second_visit.status <> 'cancelled'
ORDER BY first_visit.client_id, first_visit.id, second_visit.id;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'visits'::regclass AND conname = 'no_client_overlap'
    ) THEN
        ALTER TABLE visits
            ADD CONSTRAINT no_client_overlap EXCLUDE USING gist
            (client_id WITH =, tsrange(starts, ends, '[)') WITH &&)
            WHERE (status <> 'cancelled');
    END IF;
END
$$;

COMMIT;
