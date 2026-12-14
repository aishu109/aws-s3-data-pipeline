"""Single-file ingestion demo; no cloud resources are created."""
import argparse
import csv
import hashlib
import io
import json
import os
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
import boto3
import psycopg

LIMIT = 10 * 1024 * 1024
ROOT = Path(__file__).resolve().parent


def read_source(file=None, bucket=None, key=None, client=None):
    if file:
        with open(file, 'rb') as stream:
            raw = stream.read(LIMIT + 1)
        name = str(file)
    else:
        if not bucket or not key:
            raise ValueError('Bucket and key required')
        response = (client or boto3.client('s3')).get_object(Bucket=bucket, Key=key)
        with response['Body'] as stream:
            raw = stream.read(LIMIT + 1)
        name = f's3://{bucket}/{key}'
    if len(raw) > LIMIT:
        raise ValueError('Input exceeds 10 MiB demo limit')
    return raw, name


def validate(raw):
    if not raw.strip():
        raise ValueError('Empty file')
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline=''), strict=True)
    if reader.fieldnames != ['order_id', 'order_date', 'amount']:
        raise ValueError('Invalid schema')
    rows, seen = [], set()
    for row in reader:
        if None in row or any(v is None for v in row.values()):
            raise ValueError('Invalid column count')
        order_id, day, amount = (row[k].strip() for k in reader.fieldnames)
        if not order_id or order_id in seen:
            raise ValueError('Empty or duplicate order ID')
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day):
            raise ValueError('Invalid date format')
        day = date.fromisoformat(day)
        if not re.fullmatch(r'\d{1,12}(\.\d{1,2})?', amount) or Decimal(amount) <= 0:
            raise ValueError('Invalid amount')
        rows.append((order_id, day, int(Decimal(amount)*100)))
        seen.add(order_id)
    if not rows:
        raise ValueError('No records')
    return rows


def load(raw, name, dsn):
    rows = validate(raw)
    batch = hashlib.sha256(raw).hexdigest()
    expected = (len(rows), sum(r[2] for r in rows))
    if expected[1] > 2**63-1:
        raise ValueError('Batch total exceeds bigint')
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute((ROOT/'sql/schema.sql').read_text())
            cur.execute('INSERT INTO ingestion_batches(batch_id,source_name,row_count,total_minor) VALUES (%s,%s,%s,%s) ON CONFLICT(batch_id) DO NOTHING RETURNING batch_id', (batch,name,*expected))
            inserted = cur.fetchone() is not None
            if inserted:
                cur.executemany('INSERT INTO orders VALUES (%s,%s,%s,%s)', [(*r,batch) for r in rows])
            cur.execute('SELECT COUNT(*), COALESCE(SUM(amount_minor),0) FROM orders WHERE batch_id=%s',(batch,))
            if cur.fetchone() != expected:
                raise RuntimeError('Reconciliation mismatch')
    return {'status':'loaded' if inserted else 'already_loaded','rows':expected[0],'total_minor':expected[1],'batch_id':batch}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--file')
    group.add_argument('--bucket')
    p.add_argument('--key')
    a=p.parse_args()
    if a.bucket and not a.key:
        p.error('--key required with --bucket')
    try:
        raw,name=read_source(a.file,a.bucket,a.key)
        print(json.dumps(load(raw,name,os.environ['DATABASE_URL'])))
        return 0
    except Exception as exc:
        # Avoid leaking connection strings or credentials in CLI output.
        print(json.dumps({'status':'failed','error_type':type(exc).__name__}))
        return 1


if __name__=='__main__':
    raise SystemExit(main())
