-- 1. Doanh thu & tong so don theo 3 Cua hang
SELECT shop_id, COUNT(order_id) AS total_orders, SUM(total_amount) AS revenue
FROM parquet_orders
WHERE created_date >= '2026-11-01'
GROUP BY shop_id
ORDER BY revenue DESC;

-- 2. Tong hoa hong san (5% - 6%) theo tung Cua hang
SELECT shop_id, SUM(total_amount) AS gross_revenue,
       SUM(commission_amount) AS platform_commission,
       SUM(total_amount - commission_amount) AS net_shop_payout
FROM parquet_orders
GROUP BY shop_id
ORDER BY platform_commission DESC;

-- 3. Tong gia tri mua sam theo Doanh nghiep (B2B Buyer)
SELECT company_id, COUNT(order_id) AS order_count, SUM(total_amount) AS total_spend
FROM parquet_orders
GROUP BY company_id
ORDER BY total_spend DESC;

-- 4. Bien dong doanh thu toan san theo ngay
SELECT created_date, COUNT(order_id) AS orders, SUM(total_amount) AS daily_revenue
FROM parquet_orders
GROUP BY created_date
ORDER BY created_date ASC;
