from pyspark.sql import functions as F

result = (
  api_calls
  .filter((F.col("endpoint") == "/api/v1/orders") & (F.col("status") == 200))
  .agg(F.count("*").alias("success_count"))
)
