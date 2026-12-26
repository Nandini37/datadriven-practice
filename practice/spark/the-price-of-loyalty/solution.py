from pyspark.sql import functions as F
from pyspark.sql.window import Window

window_spec = Window.orderBy(F.col("total_spend").desc(), F.col("user_id").asc())

result = (
  transactions
  .filter(F.col("transaction_date") >= "2026-06-14")
  .groupBy("user_id")
  .agg(F.sum("total_amount").alias("total_spend"))
  .withColumn("bucket", F.ntile(3).over(window_spec))
  .filter(F.col("bucket") == 1)
  .select("user_id", "total_spend")
  .orderBy(F.col("total_spend").desc(), F.col("user_id").asc())
)
