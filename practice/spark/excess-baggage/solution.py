from pyspark.sql import functions as F

result = (
  cdn_logs
  .filter((F.col("edge_loc") == "SFO") & (F.col("status") == 200))
  .agg(F.max("bytes").alias("largest_payload"))
)
