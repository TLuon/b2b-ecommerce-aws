-- OfficeHub B2B Enterprise — Serverless S3 Data Lake DDL (Amazon Athena)
CREATE DATABASE IF NOT EXISTS officehub_datalake;

CREATE EXTERNAL TABLE IF NOT EXISTS officehub_datalake.parquet_orders (
    order_id STRING,
    shop_id STRING,
    company_id STRING,
    total_amount BIGINT,
    commission_amount BIGINT,
    created_date STRING,
    status STRING
)
STORED AS PARQUET
LOCATION 's3://officehub-dev-datalake/orders/'
TBLPROPERTIES ('parquet.compression'='SNAPPY');
