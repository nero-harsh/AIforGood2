import sqlite3
import boto3
import json
import os
from decimal import Decimal

# Configuration
DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'saarathi.db')
REGION = os.environ.get('AWS_REGION', 'us-east-1')
PREFIX = os.environ.get('DYNAMO_TABLE_PREFIX', 'saarathi')

dynamodb = boto3.resource('dynamodb', region_name=REGION)

def convert_floats_to_decimals(obj):
    if isinstance(obj, float):
        return Decimal(str(obj))
    elif isinstance(obj, dict):
        return {k: convert_floats_to_decimals(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_floats_to_decimals(i) for i in obj]
    return obj

def migrate_table(sqlite_cursor, table_name, dynamo_table_name):
    print(f"Migrating {table_name} -> {dynamo_table_name}...")
    try:
        sqlite_cursor.execute(f"SELECT * FROM {table_name}")
        rows = sqlite_cursor.fetchall()
        
        if not rows:
            print(f"  No data to migrate for {table_name}.")
            return

        table = dynamodb.Table(dynamo_table_name)
        
        with table.batch_writer() as batch:
            for row in rows:
                item = dict(row)
                item = convert_floats_to_decimals(item)
                item = {k: v for k, v in item.items() if v is not None and str(v).strip() != ''}
                
                if dynamo_table_name.endswith('-needs'):
                    if 'need_id' not in item:
                        continue
                elif dynamo_table_name.endswith('-cost-events'):
                    if 'need_id' not in item:
                        item['need_id'] = 'GLOBAL'
                    if 'ts' not in item:
                        item['ts'] = '1970-01-01T00:00:00'

                batch.put_item(Item=item)
        print(f"  ✓ Migrated {len(rows)} records.")
    except Exception as e:
        print(f"  ! Error migrating {table_name}: {e}")

def main():
    if not os.path.exists(DB_PATH):
        print(f"Database not found at {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Map SQLite tables to DynamoDB tables
    table_mapping = {
        'needs': f'{PREFIX}-needs',
        'messages': f'{PREFIX}-messages',
        'consent': f'{PREFIX}-consent',
        'audit': f'{PREFIX}-audit',
        'cost_events': f'{PREFIX}-cost-events',
        'llm_cache': f'{PREFIX}-llm-cache',
        'centers': f'{PREFIX}-centers',
        'churn_scores': f'{PREFIX}-churn-scores',
        'donor_profile': f'{PREFIX}-donor-profile'
    }

    for sqlite_table, dynamo_table in table_mapping.items():
        migrate_table(cursor, sqlite_table, dynamo_table)

    conn.close()
    print("Migration complete!")

if __name__ == '__main__':
    main()
