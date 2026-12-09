
import pandas as pd
from pathlib import Path
import json
from kafka import KafkaProducer



BASE_DIR = Path(__file__).resolve().parent.parent
DATASET_PATH = BASE_DIR / "data" / "food_delivery_orders.csv"

KAFKA_SERVER = "localhost:9092"
KAFKA_TOPIC = "kitchen-orders-raw"



df = pd.read_csv(DATASET_PATH)

print("Dataset loaded successfully!")
print("Total Events:", len(df))
print("Original Columns:", len(df.columns))




df["event_time"] = pd.to_datetime(df["event_time"])

df = df.sort_values(
    by="event_time"
).reset_index(drop=True)

print("\nEvents sorted successfully!")



def serialize_event(row):

    event = row.to_dict()

    
    event = {
        key: None if pd.isna(value) else value
        for key, value in event.items()
    }

    
    for key, value in event.items():
        if isinstance(value, pd.Timestamp):
            event[key] = str(value)

  
    event["order_id"] = event.get("Order ID")
    event["restaurant_id"] = event.get("Restaurant ID")
    event["restaurant_name"] = event.get("Restaurant name")

    return json.dumps(event)


producer = KafkaProducer(
    bootstrap_servers=KAFKA_SERVER,
    value_serializer=lambda value: value.encode("utf-8")
)

print("\nConnected to Kafka successfully!")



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
