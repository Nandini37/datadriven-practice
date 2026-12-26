from pyspark.sql import functions as F

first_success = (
  ci_builds
  .filter(F.col("status") == "success")
  .groupBy("repo_name")
  .agg(F.min("built_at").alias("first_success_at"))
)

result = (
  repo_commits.alias("c")
  .join(first_success.alias("f"), on="repo_name", how="inner")
  .filter(F.col("c.commit_at") < F.col("f.first_success_at"))
  .groupBy("c.author")
  .agg(
    F.avg("c.added").alias("avg_lines_added"),
    F.avg("c.removed").alias("avg_lines_removed"),
  )
  .orderBy(F.col("avg_lines_added").desc())
)
