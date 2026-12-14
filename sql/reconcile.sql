SELECT b.batch_id,b.row_count,COUNT(o.order_id) AS actual_rows,
 b.total_minor,COALESCE(SUM(o.amount_minor),0) AS actual_total,
 CASE WHEN b.row_count=COUNT(o.order_id) AND b.total_minor=COALESCE(SUM(o.amount_minor),0)
 THEN 'MATCH' ELSE 'MISMATCH' END AS status
 FROM ingestion_batches b LEFT JOIN orders o USING(batch_id)
 GROUP BY b.batch_id,b.row_count,b.total_minor ORDER BY b.batch_id;
