import pandas as pd
import glob
import time
import duckdb

# create database in memory
conn = duckdb.connect()

cur_time = time.time()
df = pd.concat([pd.read_csv(f) for f in glob.glob("datasets/*.csv")])
end_time = time.time()
print(f"time - pandas :{end_time - cur_time}")
print(df.head(10))


# load the data using duckdb
cur_time = time.time()
df = conn.execute(
    """
    SELECT * FROM read_csv_auto('datasets/*.csv', header=True)
    """
).df()
print(df.head(10))
end_time = time.time()
print(f"time - duckdb :{end_time - cur_time}")
# register the table
conn.register("df_view", df)
# print(conn.execute("DESCRIBE df_view").df())
print(conn.execute("SELECT COUNT(*) from df_view").df())
# print(df.isnull().sum())
# run the queries from the dataframe its self df
print(conn.execute("""SELECT COUNT(*) FROM df""").df())
# run a select statement from the df using SQL make sure the column names are in "<colum_name>"
print(conn.execute("""SELECT * FROM df WHERE "Order ID"='176558' """).df())
# save the data into a custom view
conn.execute("DROP TABLE IF EXISTS sales")

conn.execute(
    """
CREATE TABLE sales AS
SELECT
  CAST("Order ID" AS INTEGER) AS order_id,
  Product AS product,
  TRY_CAST(REPLACE("Price", ',', '') AS DECIMAL(18,2)) AS price,
  "Quantity Ordered"::INTEGER AS quantity,
  CAST("Order Date" AS TIMESTAMP) AS order_ts,
  TRIM("Purchase Address") AS purchase_address
FROM df
WHERE
  TRY_CAST("Order ID" AS INTEGER) IS NOT NULL
  AND TRY_CAST(REPLACE("Price", ',', '') AS DECIMAL(18,2)) IS NOT NULL   
"""
)

print(
    conn.execute(
        """SELECT * FROM sales WHERE order_ts >= TIMESTAMP '2020-01-01' ORDER BY order_ts LIMIT 10"""
    ).df()
)
print(
    conn.execute(
        """SELECT COUNT(*) FROM sales WHERE order_ts >= TIMESTAMP '2020-01-01'"""
    ).df()
)
print(
    conn.execute(
        """SELECT * EXCLUDE(order_id, purchase_address) FROM sales WHERE order_ts >= TIMESTAMP '2020-01-01'"""
    ).df()
)

# create a VIEW
conn.execute(
    """
CREATE OR REPLACE VIEW aggregated_sales AS
  SELECT 
    order_id,
    COUNT(1) as nb_orders,
    MONTH(order_ts) as month,
    str_split(purchase_address, ',')[2] AS city,
		SUM(quantity * price) AS revenue
  FROM sales
  GROUP BY ALL
"""
)

print(conn.execute("""FROM aggregated_sales""").df())

# extract sales by city

print(
    conn.execute(
        """
SELECT city, SUM(revenue) as total
  FROM aggregated_sales
  GROUP BY city
  ORDER BY total DESC
"""
    ).df()
)

# export to parquet files
conn.execute("COPY (FROM aggregated_sales) TO 'aggregated_sales.parquet' (FORMAT 'parquet')")

# now read and query from the parquet file
print("Reading from parquet file")
print(conn.execute("FROM aggregated_sales.parquet LIMIT 10").df())

conn.close()
