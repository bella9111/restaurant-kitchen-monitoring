# 🍽️ Real-Time Restaurant Kitchen Order Monitoring: Apache NiFi ETL Flow

Apache NiFi flow that ingests, validates, enriches, and routes raw kitchen order events from Apache Kafka, then publishes clean records for downstream analytics and storage.

## 📑 Table of Contents

- [Overview](#-overview)
- [Flow Architecture](#-flow-architecture)
- [Kafka Topics](#-kafka-topics)
- [Processors](#-processors)
- [Controller Services](#-controller-services)
- [Importing the Flow](#-importing-the-flow)
- [End-to-End Verification](#-end-to-end-verification)
- [Notes](#-notes)

## 🔎 Overview

The flow performs the following stages:

1. **Ingest** raw JSON order events from Kafka.
2. **Extract and validate** key event and order fields.
3. **Enrich** events with ETL metadata.
4. **Route** valid events forward and isolate malformed or incomplete payloads.
5. **Filter and structure** records using SQL via `QueryRecord`.
6. **Publish** clean records to a downstream Kafka topic.

## 🏗️ Flow Architecture

```mermaid
flowchart TD
    A[("📥 kitchen-orders-raw<br/>Kafka Topic")]
    B["ConsumeKafka_2_6<br/>Ingest"]
    C["EvaluateJsonPath<br/>Extract Fields"]
    D["UpdateAttribute<br/>Add ETL Metadata"]
    E{"RouteOnAttribute<br/>Validate and Route"}
    F["QueryRecord<br/>SQL Filter and Structure"]
    G["PublishKafka_2_6<br/>Publish"]
    H[("📤 kitchen-orders-clean<br/>Kafka Topic")]

    A --> B --> C --> D --> E
    E -- "valid / complete" --> F --> G --> H

    classDef kafka fill:#231F20,stroke:#FFFFFF,stroke-width:2px,color:#FFFFFF;
    classDef ingest fill:#1E88E5,stroke:#0D47A1,stroke-width:2px,color:#FFFFFF;
    classDef transform fill:#8E24AA,stroke:#4A148C,stroke-width:2px,color:#FFFFFF;
    classDef route fill:#FB8C00,stroke:#E65100,stroke-width:2px,color:#FFFFFF;
    classDef query fill:#00897B,stroke:#004D40,stroke-width:2px,color:#FFFFFF;
    classDef publish fill:#43A047,stroke:#1B5E20,stroke-width:2px,color:#FFFFFF;

    class A,H kafka;
    class B ingest;
    class C,D transform;
    class E route;
    class F query;
    class G publish;
```

**Legend:** ⚫ Kafka topics · 🔵 Ingest · 🟣 Extract / Enrich · 🟠 Validate / Route · 🟢 Query / Publish

## 📨 Kafka Topics

| Topic | Direction | Description |
|-------|-----------|-------------|
| `kitchen-orders-raw` | Input | Raw JSON kitchen order events. |
| `kitchen-orders-clean` | Output | Validated, structured, cleaned order events. |

**Bootstrap servers:** `kafka:29092` (internal, container network) and `localhost:9092` (external, host).

## ⚙️ Processors

| # | Processor | Purpose |
|---|-----------|---------|
| 1 | `ConsumeKafka_2_6` | Consumes raw JSON order events from `kitchen-orders-raw` (`kafka:29092` internally, `localhost:9092` externally). |
| 2 | `EvaluateJsonPath` | Extracts the required event and order attributes from incoming JSON payloads for validation and routing. |
| 3 | `UpdateAttribute` | Adds ETL pipeline metadata attributes (e.g., `etl.stage = cleaned`). |
| 4 | `RouteOnAttribute` | Routes valid, complete events along the main path and isolates malformed or incomplete payloads. |
| 5 | `QueryRecord` | Queries and structures clean records (`One Line Per Object`) that match the target event schema, using `JsonTreeReader` and `JsonRecordSetWriter`. |
| 6 | `PublishKafka_2_6` | Publishes processed, cleaned events to `kitchen-orders-clean`. |

## 🧩 Controller Services

| Service | Used By | Role |
|---------|---------|------|
| `JsonTreeReader` | `QueryRecord` | Parses incoming JSON records. |
| `JsonRecordSetWriter` | `QueryRecord` | Writes output records as `One Line Per Object`. |

## 📦 Importing the Flow

1. Open Apache NiFi at `http://localhost:8080/nifi`.
2. Right-click the canvas (or the target Process Group) and select **Upload Flow** / **Import**, depending on your NiFi setup.
3. Select the exported flow JSON file from this directory.
4. Enable the controller services (`JsonTreeReader`, `JsonRecordSetWriter`) if they are not already enabled.
5. Verify the Kafka broker and topic settings.
6. Start the processors.

## ✅ End-to-End Verification

Message flow from `kitchen-orders-raw` to `kitchen-orders-clean` was verified using `kafka-console-producer.sh` and `kafka-console-consumer.sh`.

## 📝 Notes

> [!NOTE]
> On `PublishKafka_2_6`, the **Out** counter stays at `0` when no downstream NiFi processor is connected to its output relationships, because publication happens externally to Kafka.

> [!NOTE]
> Processor statistics are cumulative until manually reset.
