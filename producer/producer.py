
import pandas as pd
from pathlib import Path
import json
from kafka import KafkaProducer

# ==========================================
# 1. Project Paths
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATASET_PATH = BASE_DIR / "data" / "food_delivery_orders.csv"

# Kafka Configuration
KAFKA_SERVER = "localhost:9092"
KAFKA_TOPIC = "kitchen-orders-raw"


# ==========================================
# 2. Read Dataset
# ==========================================

df = pd.read_csv(DATASET_PATH)

print("Dataset loaded successfully!")
print("Total Events:", len(df))
print("Original Columns:", len(df.columns))


# ==========================================
# 3. Convert Event Time and Sort Events
# ==========================================

df["event_time"] = pd.to_datetime(df["event_time"])

df = df.sort_values(
    by="event_time"
).reset_index(drop=True)

print("\nEvents sorted successfully!")


# ==========================================
# 4. Serialize Events into JSON
# ==========================================

def serialize_event(row):

    event = row.to_dict()

    # Replace missing values with None
    event = {
        key: None if pd.isna(value) else value
        for key, value in event.items()
    }

    # Convert datetime values into strings
    for key, value in event.items():
        if isinstance(value, pd.Timestamp):
            event[key] = str(value)

    # Add snake_case fields expected by NiFi
    event["order_id"] = event.get("Order ID")
    event["restaurant_id"] = event.get("Restaurant ID")
    event["restaurant_name"] = event.get("Restaurant name")

    return json.dumps(event)

# ==========================================
# 5. Connect to Kafka
# ==========================================

producer = KafkaProducer(
    bootstrap_servers=KAFKA_SERVER,
    value_serializer=lambda value: value.encode("utf-8")
)

print("\nConnected to Kafka successfully!")


# ==========================================
# 6. Send Events to Kafka
# ==========================================

sent_count = 0

try:

    for _, row in df.iterrows():

        event = serialize_event(row)

        producer.send(
            KAFKA_TOPIC,
            value=event
        )

        sent_count += 1

        if sent_count % 5000 == 0:
            print(f"Sent {sent_count} events...")

    # Wait until all messages are delivered
    producer.flush()

    print("\n================================")
    print("All events sent successfully!")
    print("Total Events Sent:", sent_count)
    print("Kafka Topic:", KAFKA_TOPIC)
    print("================================")

except Exception as e:

    print("\nError while sending events:", e)

finally:

    producer.close()
    print("\nKafka connection closed.")
