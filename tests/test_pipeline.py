import io
import os
import unittest
from unittest.mock import Mock
from pathlib import Path
import psycopg
from pipeline import read_source, validate, load

ROOT=Path(__file__).resolve().parents[1]
RAW=(ROOT/'data/orders.csv').read_bytes()
HEADER=b'order_id,order_date,amount\n'


class ValidationTests(unittest.TestCase):
    def test_valid(self): self.assertEqual(sum(x[2] for x in validate(RAW)),40000)
    def test_empty(self):
        for raw in (b'',HEADER):
            with self.assertRaises(ValueError): validate(raw)
    def test_duplicate(self):
        with self.assertRaises(ValueError): validate(HEADER+b'A,2026-01-01,1\nA,2026-01-01,2\n')
    def test_invalid(self):
        for row in (b'A,2026-02-30,1\n',b'A,2026-01-01,-1\n',b'A,2026-01-01,1.001\n'):
            with self.assertRaises(ValueError): validate(HEADER+row)
    def test_s3_mock(self):
        client=Mock()
        client.get_object.return_value={'Body':io.BytesIO(RAW)}
        self.assertEqual(read_source(bucket='demo',key='orders.csv',client=client),(RAW,'s3://demo/orders.csv'))
        client.get_object.assert_called_once_with(Bucket='demo',Key='orders.csv')


@unittest.skipUnless(os.getenv('DATABASE_URL'),'Requires dedicated test database')
class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.dsn=os.environ['DATABASE_URL']
        # Isolate tests in a fresh schema, never delete existing user tables.
        import uuid
        self.schema='test_'+uuid.uuid4().hex
        with psycopg.connect(self.dsn) as conn:
            conn.execute(f'CREATE SCHEMA {self.schema}')
        self.addCleanup(self.cleanup_schema)
        self.test_dsn=psycopg.conninfo.make_conninfo(self.dsn,options=f'-c search_path={self.schema}')
    def cleanup_schema(self):
        with psycopg.connect(self.dsn) as conn:
            conn.execute(f'DROP SCHEMA {self.schema} CASCADE')
    def test_rerun_and_rollback(self):
        self.assertEqual(load(RAW,'local',self.test_dsn)['status'],'loaded')
        self.assertEqual(load(RAW,'local',self.test_dsn)['status'],'already_loaded')
        with self.assertRaises(psycopg.IntegrityError):
            load(HEADER+b'NEW,2026-01-01,10\nO001,2026-01-01,20\n','changed',self.test_dsn)
        with psycopg.connect(self.test_dsn) as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM orders').fetchone()[0],3)
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM ingestion_batches').fetchone()[0],1)
