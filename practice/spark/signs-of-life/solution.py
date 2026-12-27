from pyspark.sql import functions as F

result = (
  users.alias("u")
  .join(user_sessions.alias("s"), on="user_id", how="left")
  .select(
    F.lower(F.trim(F.col("u.username"))).alias("username"),
    F.col("u.account_status"),
    F.col("u.signup_date"),
    F.col("s.session_start")
  )
  .orderBy(
    F.col("username").asc(),
    F.col("s.session_start").asc_nulls_first()
  )
)
