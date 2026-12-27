from pyspark.sql import functions as F

user_197_avg = (
  user_sessions
  .filter(F.col("user_id") == 197)
  .groupBy("user_id")
  .agg(F.avg("session_duration_sec").alias("avg_session_duration"))
)

result = (
  content_items
  .crossJoin(user_197_avg)
  .filter(F.col("duration_seconds") <= F.col("avg_session_duration"))
  .select("user_id", "content_id", "duration_seconds")
  .orderBy("content_id")
)
