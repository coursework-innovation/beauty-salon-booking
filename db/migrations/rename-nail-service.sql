BEGIN;

UPDATE services
SET name = 'Наращивание'
WHERE name = 'Гель-лак';

UPDATE promotions AS p
SET title = 'Наращивание со скидкой 20%'
FROM services AS s
WHERE p.service_id = s.id
  AND s.name = 'Наращивание'
  AND p.title = 'Гель-лак со скидкой 20%';

COMMIT;
