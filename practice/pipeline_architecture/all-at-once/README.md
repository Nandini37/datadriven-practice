# All at Once

*Most of it never needed moving*

[Pipeline Architecture · Easy · on DataDriven](https://datadriven.io/problems/all_at_once)

## How it went

| | |
|---|---|
| Solved | 2026-12-26 |
| Accepted | on the first submission |
| Hints | 2 hints |
| Concepts | Backfill Patterns, Batch Processing, Batch vs Streaming, Change Data Capture, Columnar vs Row Formats, Compression & Encoding, DAG Orchestration, Data Quality & Validation, Deduplication Strategies, Dependency Management, ELT vs ETL, File-Based Ingestion, Full vs Incremental Load, Idempotency, Pipeline Monitoring, Partitioning Strategies, Retry & Failure Handling, Schema Evolution, Small File Problem |

## The design

```mermaid
flowchart LR
    n1[("<b>Source</b><br/>Mongo_DB")]
    n2[("<b>Storage</b><br/>Stage_db")]
    n3[("<b>Storage</b><br/>prod_db")]
    n4{{"<b>Quality</b><br/>quality_gate"}}
    n5["<b>Transform</b><br/>transform"]
    n6("<b>Consumer</b><br/>consumer")
    n1 --> n5
    n5 --> n2
    n2 --> n4
    n4 --> n3
    n3 --> n6
    classDef source fill:#1B3D2E,stroke:#34D399,color:#34D399
    classDef transform fill:#1E3A5F,stroke:#5B8DEF,color:#5B8DEF
    classDef storage fill:#2A2348,stroke:#A78BFA,color:#A78BFA
    classDef quality_gate fill:#3A3020,stroke:#FBBF24,color:#FBBF24
    classDef consumer fill:#1E3A5F,stroke:#94A3B8,color:#94A3B8
    class n1 source
    class n5 transform
    class n2,n3 storage
    class n4 quality_gate
    class n6 consumer
    linkStyle 0 stroke:#3B82F6
    linkStyle 1 stroke:#3B82F6
    linkStyle 2 stroke:#3B82F6
    linkStyle 3 stroke:#3B82F6
    linkStyle 4 stroke:#3B82F6
```

The whole design, with every component's settings, the connections, the zones and where each sits on the canvas, is in [`architecture.json`](./architecture.json).
