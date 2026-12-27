from pyspark.sql import functions as F

result = (
  api_calls.groupby("endpoint")
  .agg(F.avg("latency").alias("avg_latency"))
  .orderBy(F.col("avg_latency").asc())
  .limit(3)
)
