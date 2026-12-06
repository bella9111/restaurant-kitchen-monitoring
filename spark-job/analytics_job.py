from pyspark.sql import SparkSession
from pyspark.sql.functions import get_json_object, count, lit

spark = SparkSession.builder \
    .appName("KitchenAnalytics") \
    .getOrCreate()

df = spark.readStream \
    .format("kafka") \
    .option("kafka.bootstrap.servers", "kafka:29092") \
    .option("subscribe", "kitchen-orders-clean") \
    .option("startingOffsets", "earliest") \
    .load()

events = df.select(
    get_json_object(df.value.cast("string"), "$.event_type").alias("event_type")
)

def write_summary(batch_df, batch_id):
    summary = batch_df.groupBy("event_type") \
        .agg(count("*").alias("event_count")) \
        .withColumn("batch_id", lit(batch_id))

    summary.write.mode("append").jdbc(
        "jdbc:postgresql://postgres:5432/kitchen_db",
        "kitchen_order_summary",
        properties={
            "user": "postgres",
            "password": "postgres",
            "driver": "org.postgresql.Driver"
        }
    )

query = events.writeStream \
    .foreachBatch(write_summary) \
    .outputMode("append") \
    .option("checkpointLocation", "/tmp/checkpoint_analytics") \
    .start()

query.awaitTermination()
