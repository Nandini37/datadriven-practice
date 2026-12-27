from pyspark.sql import functions as F


result = (
  batch_jobs.groupBy("job_name")
  .agg(F.sum("rows_done").alias("total_rows"))
  .orderBy(F.col("total_rows").desc())
  .limit(3)
)
result.show()
