from pyspark.sql import Row

inner_count = users.join(ad_impressions, on="user_id", how="inner").count()
left_count = users.join(ad_impressions, on="user_id", how="left").count()
full_outer_count = users.join(ad_impressions, on="user_id", how="full_outer").count()

result = spark.createDataFrame(
  [
    Row(join_type="inner_join", row_count=inner_count),
    Row(join_type="left_join", row_count=left_count),
    Row(join_type="full_outer_join", row_count=full_outer_count),
  ]
)
