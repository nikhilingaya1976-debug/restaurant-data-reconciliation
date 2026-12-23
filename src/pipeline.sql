CREATE OR REPLACE TABLE reconciliation AS
WITH orders AS (
    SELECT p.*, s.venue, s.item
    FROM payments p LEFT JOIN sales s USING (source, order_id)
)
SELECT order_id, coalesce(p.day, d.day) AS day, p.venue, p.cents AS pos,
       d.cents AS delivery,
       CASE WHEN p.day IS NULL OR d.day IS NULL THEN 'missing'
            WHEN p.venue IS NULL OR d.venue IS NULL THEN 'quarantined'
            WHEN p.venue <> d.venue OR p.item <> d.item OR p.day <> d.day THEN 'conflict'
            ELSE 'matched' END AS status,
       CASE WHEN status = 'matched' THEN p.cents - d.cents END AS gap
FROM (SELECT * FROM orders WHERE source = 'pos') p
FULL JOIN (SELECT * FROM orders WHERE source = 'delivery_app') d USING (order_id);

CREATE OR REPLACE TABLE weekly AS
SELECT date_trunc('week', day)::DATE AS week,
       sum(pos) AS pos, sum(delivery) AS delivery,
       count(gap) AS paired, count(*) - count(gap) AS pending,
       sum(greatest(gap, 0)) AS shortfall, sum(greatest(-gap, 0)) AS overage
FROM reconciliation GROUP BY 1;
