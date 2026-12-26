from pyspark.sql import functions as F

result = (
  deploy_logs
  .withColumn("deploy_date", F.to_date("deploy_at"))
  .groupBy("deploy_date")
  .agg(F.count("*").alias("deploy_count"))
  .orderBy("deploy_date")
)
