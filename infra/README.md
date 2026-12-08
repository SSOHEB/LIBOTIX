# LIBOTIX Local Infrastructure (`CT-04` / `CT-05`)

Local development infrastructure under the approved P02 local-delivery direction:

- **`CT-04` PostgreSQL 16 (`postgres:16`):** Primary system of record and durable `Operation` / `CaseEvent` (`SKIP LOCKED`) queue.
- **`CT-05` SeaweedFS (`chrislusf/seaweedfs:latest`):** Private S3-compatible object storage on `127.0.0.1:8333` (`s3.example.json` contains non-secret placeholder keys only — override for local use, never commit real credentials).
- **`CT-06` Execution Supervisor:** Intentionally excluded until Developer A qualifies a separate Linux/`gVisor` environment (`Q03`).
