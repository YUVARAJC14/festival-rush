-- Indexes added after the investigation, to speed up lookups on small slices of data
CREATE INDEX idx_orders_order_ts ON orders(order_ts);
CREATE INDEX idx_orders_customer_id ON orders(customer_id);
CREATE INDEX idx_orders_store_ts ON orders(store_id, order_ts);
CREATE INDEX idx_order_items_order_id ON order_items(order_id);
CREATE INDEX idx_payments_order_id ON payments(order_id);
CREATE INDEX idx_refunds_order_id ON refunds(order_id);
ANALYZE;

-- Results (EXPLAIN ANALYZE, execution time):
-- Query A, one customer's order history: 180-220 ms before, 0-10 ms after
-- Query B, one day's payments:           120-140 ms before, 0-10 ms after