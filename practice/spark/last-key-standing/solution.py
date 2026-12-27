from pyspark.sql import functions as F
from pyspark.sql.window import Window

window_spec = Window.partitionBy("owner_id").orderBy(
  F.col("last_used").desc(),
  F.col("token_id").desc()
)

result = (
  api_tokens
  .withColumn("rn", F.row_number().over(window_spec))
  .filter(F.col("rn") == 1)
  .orderBy(F.col("owner_id").asc())
)
