-- активные аккаунты по ролям
SELECT r.role, COUNT(u.id) AS active_users
FROM (VALUES ('client'), ('master'), ('admin')) AS r(role)
LEFT JOIN users u ON u.role = r.role AND u.active
GROUP BY r.role
ORDER BY r.role;

-- контрольная цена Анны на московскую дату
SELECT (CURRENT_TIMESTAMP AT TIME ZONE 'Europe/Moscow')::date AS checked_on,
       u.name AS master, o.name AS service, o.original, o.discount, o.price,
       CASE WHEN o.discount = 20 THEN o.price = 1760.00 END AS matches_demo_price
FROM offers((CURRENT_TIMESTAMP AT TIME ZONE 'Europe/Moscow')::date) o
JOIN users u ON u.id = o.master_id
WHERE u.email = 'anna@dottie.invalid' AND o.name = 'Гель-лак';

-- отмена освобождает окно, соприкасающиеся интервалы допустимы
SELECT COUNT(*) AS overlapping_pairs
FROM visits first_visit
JOIN visits second_visit
  ON first_visit.id < second_visit.id
 AND first_visit.master_id = second_visit.master_id
 AND first_visit.starts < second_visit.ends
 AND second_visit.starts < first_visit.ends
WHERE first_visit.status <> 'cancelled' AND second_visit.status <> 'cancelled';

-- ограничения, действующие при прямой записи в БД
SELECT conrelid::regclass AS table_name,
       conname AS constraint_name,
       pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid IN ('visits'::regclass, 'reviews'::regclass, 'tariffs'::regclass)
  AND contype IN ('c', 'f', 'p', 'x')
ORDER BY 1, 2;
