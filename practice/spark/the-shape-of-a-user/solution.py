from pyspark.sql import functions as F

result = (
  event_data
  .groupBy("user_id")
  .agg(
    F.count_if(F.col("event_type") == "search").alias("searches"),
    F.count_if(F.col("event_type") == "add_to_cart").alias("add_to_carts"),
    F.count_if(F.col("event_type") == "purchase").alias("purchases"),
  )
  .orderBy(F.col("user_id").asc_nulls_first())
)
