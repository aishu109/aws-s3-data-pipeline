# AWS S3 to PostgreSQL data ingestion

Production-inspired local lab using synthetic orders. Boto3 reads an individual S3 object; Python validates it; PostgreSQL commits the batch and records an audit fingerprint atomically.

```mermaid
flowchart LR
    A[S3 or local CSV] --> B[Schema and quality checks]
    B --> C[PostgreSQL transaction]
    C --> D[Orders and batch audit]
    C --> E[Rollback on error]
```

## Run without AWS charges
Requires Python 3.11+ and Docker Compose. Run from repository root:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d --wait
export DATABASE_URL='postgresql://demo:demo@localhost:5432/warehouse'
python pipeline.py --file data/orders.csv
python pipeline.py --file data/orders.csv
python -m unittest discover -s tests -v
```
Expected: first run loads three orders, next run reports already_loaded. Local credentials are for isolated demo only. To test PostgreSQL integration, run tests with DATABASE_URL set. Stop with docker compose down.

## Optional real S3
Use your own authorized bucket and AWS profile; never commit keys. Upload the synthetic file using AWS CLI, then run:
```bash
aws s3 cp data/orders.csv s3://YOUR_BUCKET/landing/orders.csv
python pipeline.py --bucket YOUR_BUCKET --key landing/orders.csv
```
Real AWS requests and storage can incur charges; cloud resources are not provisioned here. The caller needs scoped s3:GetObject permission. See docs/operations.md.

## Design
Byte-identical batches are identified by SHA-256, not ETag. Changed batches containing existing IDs are rejected and rolled back, not silently updated. Incremental ingestion here means one new file at a time, not CDC or watermark-based change capture. The lab reads at most 10 MiB in memory. No production credentials or client data. CI is configured to run with PostgreSQL; actual AWS integration requires independent verification.
