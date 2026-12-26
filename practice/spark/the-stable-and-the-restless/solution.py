from pyspark.sql import functions as F

result = (
  k8s_pods
  .filter(F.col("restarts") == 0)
  .groupBy("status")
  .agg(
    F.count("*").alias("pod_count")
  )
  .orderBy(F.col("pod_count").desc())
)
