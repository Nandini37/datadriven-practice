from pyspark.sql import functions as F

# 1. Average rating across products per category (avoids fan-out weighting)
category_ratings = (
  products
  .groupBy("category")
  .agg(F.round(F.avg("rating"), 3).alias("avg_rating"))
)

# 2. Total revenue from transactions on products that have a rating
rated_products = products.filter(F.col("rating").isNotNull()).select("product_id", "category")

category_revenue = (
  transactions
  .join(rated_products, on="product_id", how="inner")
  .groupBy("category")
  .agg(F.round(F.sum("total_amount"), 2).alias("total_revenue"))
)

# 3. Combine both metrics and sort by category
result = (
  category_ratings
  .join(category_revenue, on="category", how="inner")
  .select("category", "avg_rating", "total_revenue")
  .orderBy("category")
)
