from pyspark.sql import functions as F

result = dq_checks.filter(
  (F.lower(F.col("severity")) == "low") & (F.year(F.col("run_at")) == 2026)
).agg(F.count("*").alias("low_severity_count"))
