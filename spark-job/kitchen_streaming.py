import os
from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import StructType, StructField, StringType

KAFKA_SERVER = "kafka:29092"
TOPIC = "kitchen-orders-clean"
PG_URL = "jdbc:postgresql://postgres:5432/kitchen_db"
PG_USER = os.getenv("POSTGRES_USER", "postgres")
PG_PASSWORD = "postgres"
STAGING = "kitchen_order_events_staging"

spark = SparkSession.builder.appName("KitchenOrdersStreaming").getOrCreate()
spark.sparkContext.setLogLevel("WARN")

schema = StructType([StructField(n, StringType()) for n in [
    "event_id", "order_id", "event_type", "event_time", "restaurant_id",
    "restaurant_name", "menu_category", "kitchen_station",
    "prep_started_at", "prep_completed_at"]])

UPSERT_SQL = f"""
INSERT INTO kitchen_order_events
 (event_id, order_id, event_type, event_time, restaurant_id, restaurant_name,
  menu_category, kitchen_station, prep_started_at, prep_completed_at)
SELECT event_id, order_id, event_type, event_time, restaurant_id, restaurant_name,
  menu_category, kitchen_station, prep_started_at, prep_completed_at
FROM {STAGING}
ON CONFLICT (event_id) DO UPDATE SET
  order_id = EXCLUDED.order_id,
  event_type = EXCLUDED.event_type,
  event_time = EXCLUDED.event_time,
  restaurant_id = EXCLUDED.restaurant_id,
  restaurant_name = EXCLUDED.restaurant_name,
  menu_category = EXCLUDED.menu_category,
  kitchen_station = EXCLUDED.kitchen_station,
  prep_started_at = EXCLUDED.prep_started_at,
  prep_completed_at = EXCLUDED.prep_completed_at
"""

raw = (spark.readStream.format("kafka")
       .option("kafka.bootstrap.servers", KAFKA_SERVER)
       .option("subscribe", TOPIC)
       .option("startingOffsets", "earliest")
       .option("failOnDataLoss", "false")
       .load())

ts = lambda c: F.to_timestamp(F.col(c), "yyyy-MM-dd HH:mm:ss")

events = (raw.select(F.from_json(F.col("value").cast("string"), schema).alias("e"))
          .select("e.*")
          .withColumn("event_time", ts("event_time"))
          .withColumn("prep_started_at", ts("prep_started_at"))
          .withColumn("prep_completed_at", ts("prep_completed_at"))
          .filter(F.col("event_id").isNotNull() & (F.trim("event_id") != "")
                  & F.col("order_id").isNotNull() & (F.trim("order_id") != "")
                  & F.col("event_time").isNotNull()
                  & F.col("event_type").isin("order_created", "prep_started", "prep_completed"))
          .filter(F.col("prep_started_at").isNull() | F.col("prep_completed_at").isNull()
                  | (F.col("prep_completed_at") >= F.col("prep_started_at"))))

def write_batch(batch_df, batch_id):
    batch = batch_df.dropDuplicates(["event_id"])
    if batch.rdd.isEmpty():
        return
    (batch.write.format("jdbc")
     .option("url", PG_URL).option("dbtable", STAGING)
     .option("user", PG_USER).option("password", PG_PASSWORD)
     .option("driver", "org.postgresql.Driver")
     .option("truncate", "true").mode("overwrite").save())
    jvm = spark._sc._gateway.jvm
    conn = jvm.java.sql.DriverManager.getConnection(PG_URL, PG_USER, PG_PASSWORD)
    try:
        stmt = conn.createStatement()
        stmt.executeUpdate(UPSERT_SQL)
        stmt.close()
    finally:
        conn.close()
    print(f"batch {batch_id}: wrote {batch.count()} events")

query = (events.writeStream
         .foreachBatch(write_batch)
         .option("checkpointLocation", "/tmp/checkpoints/kitchen_orders")
         .trigger(processingTime="10 seconds")
         .start())
query.awaitTermination()