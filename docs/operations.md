# AWS and operations interview notes

- IAM: use an authorized role or local AWS profile, with s3:GetObject scoped to the input prefix; no static keys in code. For SSE-KMS objects, authorized kms:Decrypt may also be required. No bucket creation is performed.
- S3: list/poll or event-triggered ingestion is a future enhancement. This demo accepts one explicit object key; use version IDs or immutable keys for a production delivery contract.
- ETag is not universally an MD5 checksum. Use a content hash for identical-file reruns; use business keys and source sequence for CDC/upserts.
- PostgreSQL: one atomic transaction for audit and rows; duplicate business keys roll back the batch. Reconciliation checks counts and totals, not every field.
- Failures: missing object, permission denial, invalid schema, database connectivity, duplicate ID, mismatch. Correct source or restore service before rerun. Log detailed errors securely in a real system.
- Scale: stream/chunk large files, use staging tables and COPY, enforce durable batch manifests, add metrics, dead-letter/quarantine storage and orchestration.
- Production security: private networking, TLS, secrets manager, encryption, backups, least privilege. Local demo passwords are not production secrets.

Practice: explain why retries alone do not guarantee exactly-once processing; compare S3 version ID, ETag and content hash; describe how to implement a watermark or late-arrival correction.
