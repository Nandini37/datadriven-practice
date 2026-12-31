from pyspark.sql import Window
from pyspark.sql import functions as F

window_spec = Window.orderBy(F.desc("salary"))

result = (
  employees
  .withColumn("salary_rank", F.dense_rank().over(window_spec))
  .filter(F.col("salary_rank") == 2)
  .select("employee_id", "emp_name", "department", "salary")
)
