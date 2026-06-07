"""
Create all DynamoDB tables for Saarathi.
Run once before the first deploy:
    python -m infra.create_tables
Idempotent — skips tables that already exist.
"""
import os
import boto3
from botocore.exceptions import ClientError

REGION = os.environ.get('AWS_REGION', 'us-east-1')
client = boto3.client('dynamodb', region_name=REGION)


def create(name: str, pk: str, sk: str | None = None, ttl_attr: str | None = None):
    key_schema    = [{'AttributeName': pk, 'KeyType': 'HASH'}]
    attr_defs     = [{'AttributeName': pk, 'AttributeType': 'S'}]
    if sk:
        key_schema.append({'AttributeName': sk, 'KeyType': 'RANGE'})
        attr_defs.append({'AttributeName': sk, 'AttributeType': 'S'})
    try:
        client.create_table(
            TableName=name,
            KeySchema=key_schema,
            AttributeDefinitions=attr_defs,
            BillingMode='PAY_PER_REQUEST',   # on-demand — cheapest for hackathon
        )
        waiter = client.get_waiter('table_exists')
        waiter.wait(TableName=name)
        if ttl_attr:
            client.update_time_to_live(
                TableName=name,
                TimeToLiveSpecification={'Enabled': True, 'AttributeName': ttl_attr},
            )
        print(f'  ✓ {name}')
    except ClientError as e:
        if e.response['Error']['Code'] == 'ResourceInUseException':
            print(f'  – {name} (already exists)')
        else:
            raise


def main():
    prefix = os.environ.get('DYNAMO_TABLE_PREFIX', 'saarathi')
    print(f'Creating DynamoDB tables in {REGION} (prefix: {prefix})…')
    create(f'{prefix}-needs',       pk='need_id')
    create(f'{prefix}-messages',    pk='need_id', sk='msg_id')
    create(f'{prefix}-consent',     pk='user_id')
    create(f'{prefix}-audit',       pk='actor',   sk='ts')
    create(f'{prefix}-cost-events', pk='need_id', sk='ts')
    create(f'{prefix}-llm-cache',   pk='cache_key', ttl_attr='ttl')
    create(f'{prefix}-centers',     pk='center_id')
    create(f'{prefix}-churn-scores', pk='user_id')
    create(f'{prefix}-donor-profile', pk='donor_id')
    print('Done.')


if __name__ == '__main__':
    main()
