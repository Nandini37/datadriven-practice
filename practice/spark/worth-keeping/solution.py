from pyspark.sql import functions as F

result = (
  transactions.groupBy("user_id")
  .agg(F.sum("total_amount").alias("total_spend"))
  .join(users.select("user_id", "username"), on="user_id", how="inner")
  .select("user_id", "username", "total_spend")
  .orderBy(F.col("username").asc())
)
