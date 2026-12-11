BEGIN READ ONLY;

SELECT r.role, COUNT(u.id) AS active_users
FROM (VALUES ('client'), ('master'), ('admin')) AS r(role)
LEFT JOIN users u ON u.role = r.role AND u.active
GROUP BY r.role
ORDER BY r.role;

SELECT (CURRENT_TIMESTAMP AT TIME ZONE 'Europe/Moscow')::date AS checked_on,
       u.name AS master, o.name AS service, o.original, o.discount, o.price,
       CASE WHEN o.discount = 20 THEN o.price = 1760.00 END AS matches_demo_price
FROM offers((CURRENT_TIMESTAMP AT TIME ZONE 'Europe/Moscow')::date) o
JOIN users u ON u.id = o.master_id
WHERE u.email = 'anna@dottie.invalid' AND o.name = 'Наращивание';

SELECT COUNT(*) FILTER (WHERE a.master_id = b.master_id) AS overlapping_master_pairs,
       COUNT(*) FILTER (WHERE a.client_id = b.client_id) AS overlapping_client_pairs
FROM visits AS a
JOIN visits AS b
  ON a.id < b.id
 AND (a.master_id = b.master_id OR a.client_id = b.client_id)
 AND a.starts < b.ends
 AND b.starts < a.ends
WHERE a.status <> 'cancelled' AND b.status <> 'cancelled';

SELECT conrelid::regclass AS table_name,
       conname AS constraint_name,
       pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid IN ('visits'::regclass, 'reviews'::regclass, 'tariffs'::regclass)
  AND contype IN ('c', 'f', 'p', 'x')
ORDER BY 1, 2;

COMMIT;
