from pyspark.sql import functions as F

result = (
  employee_metrics.filter(F.col("metric_name") == "satisfaction_score")
  .select("metric_value")
  .distinct()
  .orderBy(F.col("metric_value").desc())
  .offset(1)
  .limit(1)
)

result.show()
