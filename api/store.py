"""
Store abstraction. LocalStore = SQLite (local/test). DynamoStore = AWS (flip at deploy).
STORE_BACKEND env: local | dynamo
"""
import json
import os
import sqlite3
from datetime import datetime
import boto3
from boto3.dynamodb.conditions import Key, Attr
from decimal import Decimal

STORE_BACKEND = os.environ.get('STORE_BACKEND', 'local')
DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'saarathi.db')


class LocalStore:
    def __init__(self):
        self.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS churn_scores (
                user_id TEXT PRIMARY KEY,
                p_churn REAL, reasons TEXT, updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS llm_cache (
                cache_key TEXT PRIMARY KEY,
                value TEXT, created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS seeded_bridges (
                bridge_id TEXT PRIMARY KEY, meta TEXT
            );
            CREATE TABLE IF NOT EXISTS needs (
                need_id      TEXT PRIMARY KEY,
                bridge_id    TEXT,
                blood_group  TEXT,
                due_date     TEXT,
                state        TEXT,
                current_donor_id  TEXT,
                autonomy_mode     TEXT DEFAULT 'approve',
                next_action       TEXT,
                next_action_at    TEXT,
                history           TEXT DEFAULT '[]',
                tried_donors      TEXT DEFAULT '[]',
                created_at        TEXT,
                updated_at        TEXT
            );
            CREATE TABLE IF NOT EXISTS messages (
                msg_id       TEXT PRIMARY KEY,
                need_id      TEXT,
                donor_id     TEXT,
                direction    TEXT,
                raw_text     TEXT,
                redacted_text TEXT,
                channel      TEXT,
                intent       TEXT,
                slots        TEXT DEFAULT '{}',
                llm_used     INTEGER DEFAULT 0,
                created_at   TEXT
            );
            CREATE TABLE IF NOT EXISTS consent (
                user_id      TEXT PRIMARY KEY,
                status       TEXT DEFAULT 'unknown',
                updated_at   TEXT,
                opted_out_at TEXT
            );
            CREATE TABLE IF NOT EXISTS audit (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                actor        TEXT,
                action       TEXT,
                need_id      TEXT,
                donor_id     TEXT,
                reason       TEXT,
                pii_accessed INTEGER DEFAULT 0,
                cost_usd     REAL    DEFAULT 0.0,
                ts           TEXT
            );
            CREATE TABLE IF NOT EXISTS cost_events (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                need_id      TEXT,
                model_id     TEXT,
                call_type    TEXT,
                input_tokens INTEGER,
                output_tokens INTEGER,
                cost_usd     REAL,
                ts           TEXT
            );
            CREATE TABLE IF NOT EXISTS centers (
                center_id    TEXT PRIMARY KEY,
                name         TEXT,
                lat          REAL,
                lon          REAL,
                blood_groups TEXT DEFAULT '[]',
                is_seeded    INTEGER DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS donor_profile (
                donor_id             TEXT PRIMARY KEY,
                next_donation_date   TEXT,
                last_donation_date   TEXT,
                defer_reason         TEXT,
                defer_days           INTEGER,
                total_donations      INTEGER DEFAULT 0,
                updated_at           TEXT
            );
        """)
        self.conn.commit()

    # ── churn ──────────────────────────────────────────────────────────────────
    def set_churn(self, user_id, p_churn, reasons):
        self.conn.execute(
            "INSERT OR REPLACE INTO churn_scores(user_id,p_churn,reasons,updated_at) VALUES(?,?,?,?)",
            (user_id, p_churn, json.dumps(reasons), datetime.utcnow().isoformat()))
        self.conn.commit()

    def get_churn(self, user_id):
        row = self.conn.execute("SELECT p_churn,reasons FROM churn_scores WHERE user_id=?", (user_id,)).fetchone()
        return (float(row[0]) if row[0] is not None else 0.5, json.loads(row[1]) if row[1] else ['no-score']) if row else (0.5, ['no-score'])

    # ── llm cache ──────────────────────────────────────────────────────────────
    def cache_get(self, key):
        row = self.conn.execute("SELECT value FROM llm_cache WHERE cache_key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def cache_set(self, key, value):
        self.conn.execute(
            "INSERT OR REPLACE INTO llm_cache(cache_key,value,created_at) VALUES(?,?,?)",
            (key, json.dumps(value), datetime.utcnow().isoformat()))
        self.conn.commit()

    # ── needs ─────────────────────────────────────────────────────────────────
    def save_need(self, need: dict):
        n = need
        self.conn.execute("""
            INSERT OR REPLACE INTO needs
            (need_id,bridge_id,blood_group,due_date,state,current_donor_id,
             autonomy_mode,next_action,next_action_at,history,tried_donors,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            n['need_id'], n.get('bridge_id'), n.get('blood_group'), n.get('due_date'),
            n['state'], n.get('current_donor_id'),
            n.get('autonomy_mode', 'approve'),
            json.dumps(n.get('next_action')),
            n.get('next_action_at'),
            json.dumps(n.get('history', [])),
            json.dumps(n.get('tried_donors', [])),
            n.get('created_at', datetime.utcnow().isoformat()),
            datetime.utcnow().isoformat(),
        ))
        self.conn.commit()

    def get_need(self, need_id):
        row = self.conn.execute("SELECT * FROM needs WHERE need_id=?", (need_id,)).fetchone()
        return self._need_row(row) if row else None

    def list_needs(self, state=None):
        if state:
            rows = self.conn.execute(
                "SELECT * FROM needs WHERE state=? ORDER BY created_at DESC", (state,)).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM needs ORDER BY created_at DESC").fetchall()
        return [self._need_row(r) for r in rows]

    def _need_row(self, row):
        # Use positional zip to avoid sqlite3.Row key-index mismatch on schema drift
        d = dict(zip(row.keys(), tuple(row)))
        d['next_action'] = json.loads(d['next_action']) if d.get('next_action') else None
        d['history'] = json.loads(d['history']) if d.get('history') else []
        d['tried_donors'] = json.loads(d['tried_donors']) if d.get('tried_donors') else []
        return d

    # ── messages ───────────────────────────────────────────────────────────────
    def save_message(self, msg: dict):
        m = msg
        self.conn.execute("""
            INSERT OR REPLACE INTO messages
            (msg_id,need_id,donor_id,direction,raw_text,redacted_text,
             channel,intent,slots,llm_used,created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)
        """, (
            m['msg_id'], m.get('need_id'), m.get('donor_id'), m.get('direction'),
            m.get('raw_text'), m.get('redacted_text'), m.get('channel', 'sim'),
            m.get('intent'), json.dumps(m.get('slots', {})),
            int(m.get('llm_used', False)),
            m.get('created_at', datetime.utcnow().isoformat()),
        ))
        self.conn.commit()

    def list_messages(self, need_id):
        rows = self.conn.execute(
            "SELECT * FROM messages WHERE need_id=? ORDER BY created_at", (need_id,)).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d['slots'] = json.loads(d['slots']) if d.get('slots') else {}
            result.append(d)
        return result

    # ── consent ────────────────────────────────────────────────────────────────
    def get_consent(self, user_id):
        row = self.conn.execute("SELECT status FROM consent WHERE user_id=?", (user_id,)).fetchone()
        return row[0] if row else 'unknown'

    def set_consent(self, user_id, status):
        now = datetime.utcnow().isoformat()
        self.conn.execute(
            "INSERT OR REPLACE INTO consent(user_id,status,updated_at,opted_out_at) VALUES(?,?,?,?)",
            (user_id, status, now, now if status == 'revoked' else None))
        self.conn.commit()

    # ── audit ──────────────────────────────────────────────────────────────────
    def log_audit(self, actor, action, need_id=None, donor_id=None,
                  reason=None, pii_accessed=False, cost_usd=0.0):
        self.conn.execute(
            "INSERT INTO audit(actor,action,need_id,donor_id,reason,pii_accessed,cost_usd,ts) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (actor, action, need_id, donor_id, reason,
             int(pii_accessed), cost_usd, datetime.utcnow().isoformat()))
        self.conn.commit()

    def get_audit(self, need_id=None, limit=100):
        if need_id:
            rows = self.conn.execute(
                "SELECT * FROM audit WHERE need_id=? ORDER BY ts DESC LIMIT ?",
                (need_id, limit)).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM audit ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    # ── cost events ────────────────────────────────────────────────────────────
    def log_cost(self, need_id, model_id, call_type, input_tokens, output_tokens, cost_usd):
        self.conn.execute(
            "INSERT INTO cost_events(need_id,model_id,call_type,input_tokens,output_tokens,cost_usd,ts) "
            "VALUES(?,?,?,?,?,?,?)",
            (need_id, model_id, call_type, input_tokens, output_tokens,
             cost_usd, datetime.utcnow().isoformat()))
        self.conn.commit()

    def get_cost_total(self):
        row = self.conn.execute("SELECT COALESCE(SUM(cost_usd),0) FROM cost_events").fetchone()
        return float(row[0])

    def get_cost_events(self, limit=20):
        rows = self.conn.execute(
            "SELECT * FROM cost_events ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def get_llm_call_count(self):
        return int(self.conn.execute("SELECT COUNT(*) FROM cost_events").fetchone()[0])

    def get_message_count(self):
        return int(self.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0])

    def get_llm_message_count(self):
        return int(self.conn.execute(
            "SELECT COUNT(*) FROM messages WHERE llm_used=1").fetchone()[0])

    # ── centers ────────────────────────────────────────────────────────────────
    def save_center(self, center: dict):
        self.conn.execute(
            "INSERT OR REPLACE INTO centers(center_id,name,lat,lon,blood_groups,is_seeded) "
            "VALUES(?,?,?,?,?,?)",
            (center['center_id'], center['name'], center['lat'], center['lon'],
             json.dumps(center.get('blood_groups', [])), int(center.get('is_seeded', True))))
        self.conn.commit()

    def list_centers(self):
        rows = self.conn.execute("SELECT * FROM centers").fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d['blood_groups'] = json.loads(d['blood_groups'])
            result.append(d)
        return result

    def get_nearest_center(self, lat, lon, blood_group=None):
        centers = self.list_centers()
        if not centers:
            return None
        from api.matching import _haversine
        for c in centers:
            c['_dist'] = _haversine(lat or 17.4, lon or 78.5, c['lat'], c['lon'])
        return min(centers, key=lambda x: x['_dist'])

    # ── donor profile ──────────────────────────────────────────────────────────
    def upsert_donor_profile(self, donor_id: str, **kwargs):
        """
        Upsert next_donation_date, defer_reason, defer_days, last_donation_date,
        total_donations for a donor. Only provided kwargs are updated.
        """
        now = datetime.utcnow().isoformat()
        existing = self.get_donor_profile(donor_id) or {}
        existing.update({k: v for k, v in kwargs.items() if v is not None})
        existing['donor_id']   = donor_id
        existing['updated_at'] = now
        self.conn.execute("""
            INSERT OR REPLACE INTO donor_profile
            (donor_id, next_donation_date, last_donation_date,
             defer_reason, defer_days, total_donations, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            donor_id,
            existing.get('next_donation_date'),
            existing.get('last_donation_date'),
            existing.get('defer_reason'),
            existing.get('defer_days'),
            int(existing.get('total_donations', 0)),
            now,
        ))
        self.conn.commit()

    def get_donor_profile(self, donor_id: str) -> dict:
        row = self.conn.execute(
            "SELECT * FROM donor_profile WHERE donor_id=?", (donor_id,)).fetchone()
        return dict(zip(row.keys(), tuple(row))) if row else {}

    def list_donor_profiles(self) -> list:
        rows = self.conn.execute(
            "SELECT * FROM donor_profile ORDER BY updated_at DESC").fetchall()
        return [dict(zip(r.keys(), tuple(r))) for r in rows]

    # ── legacy ─────────────────────────────────────────────────────────────────
    def save_seeded(self, bridge_id, meta):
        self.conn.execute(
            "INSERT OR REPLACE INTO seeded_bridges(bridge_id,meta) VALUES(?,?)",
            (bridge_id, json.dumps(meta)))
        self.conn.commit()


def _from_decimal(obj):
    if isinstance(obj, Decimal): return float(obj)
    if isinstance(obj, dict): return {k: _from_decimal(v) for k, v in obj.items()}
    if isinstance(obj, list): return [_from_decimal(i) for i in obj]
    return obj

class DynamoStore:
    """AWS DynamoDB backend. Set STORE_BACKEND=dynamo at deploy time."""
    def __init__(self):
        self.region = os.environ.get('AWS_REGION', 'us-east-1')
        self.prefix = os.environ.get('DYNAMO_TABLE_PREFIX', 'saarathi')
        self.db = boto3.resource('dynamodb', region_name=self.region)
        self.t_churn = self.db.Table(f'{self.prefix}-churn-scores')
        self.t_cache = self.db.Table(f'{self.prefix}-llm-cache')
        self.t_needs = self.db.Table(f'{self.prefix}-needs')
        self.t_msgs  = self.db.Table(f'{self.prefix}-messages')
        self.t_consent = self.db.Table(f'{self.prefix}-consent')
        self.t_audit = self.db.Table(f'{self.prefix}-audit')
        self.t_cost = self.db.Table(f'{self.prefix}-cost-events')
        self.t_centers = self.db.Table(f'{self.prefix}-centers')
        self.t_donor = self.db.Table(f'{self.prefix}-donor-profile')

    def set_churn(self, user_id, p_churn, reasons):
        self.t_churn.put_item(Item={
            'user_id': user_id, 'p_churn': Decimal(str(p_churn)),
            'reasons': json.dumps(reasons), 'updated_at': datetime.utcnow().isoformat()
        })

    def get_churn(self, user_id):
        res = self.t_churn.get_item(Key={'user_id': user_id})
        if 'Item' in res:
            return float(res['Item'].get('p_churn', 0.5)), json.loads(res['Item'].get('reasons', '["no-score"]'))
        return 0.5, ['no-score']

    def cache_get(self, key):
        res = self.t_cache.get_item(Key={'cache_key': key})
        if 'Item' in res and 'value' in res['Item']:
            return json.loads(res['Item']['value'])
        return None

    def cache_set(self, key, value):
        self.t_cache.put_item(Item={
            'cache_key': key, 'value': json.dumps(value),
            'created_at': datetime.utcnow().isoformat(),
            'ttl': int(datetime.utcnow().timestamp()) + 30*24*3600
        })

    def save_need(self, need: dict):
        n = need.copy()
        n['updated_at'] = datetime.utcnow().isoformat()
        if 'created_at' not in n: n['created_at'] = n['updated_at']
        if 'autonomy_mode' not in n: n['autonomy_mode'] = 'approve'
        n['next_action'] = json.dumps(n.get('next_action'))
        n['history'] = json.dumps(n.get('history', []))
        n['tried_donors'] = json.dumps(n.get('tried_donors', []))
        n = {k: v for k, v in n.items() if v is not None}
        self.t_needs.put_item(Item=n)

    def get_need(self, need_id):
        res = self.t_needs.get_item(Key={'need_id': need_id})
        return self._need_row(res['Item']) if 'Item' in res else None

    def list_needs(self, state=None):
        if state:
            res = self.t_needs.scan(FilterExpression=Attr('state').eq(state))
        else:
            res = self.t_needs.scan()
        items = res.get('Items', [])
        items.sort(key=lambda x: x.get('created_at', ''), reverse=True)
        return [self._need_row(i) for i in items]

    def _need_row(self, row):
        d = row.copy()
        d['next_action'] = json.loads(d.get('next_action', 'null'))
        d['history'] = json.loads(d.get('history', '[]'))
        d['tried_donors'] = json.loads(d.get('tried_donors', '[]'))
        return _from_decimal(d)

    def save_message(self, msg: dict):
        m = msg.copy()
        if 'created_at' not in m: m['created_at'] = datetime.utcnow().isoformat()
        m['channel'] = m.get('channel', 'sim')
        m['slots'] = json.dumps(m.get('slots', {}))
        m['llm_used'] = int(m.get('llm_used', 0))
        m = {k: v for k, v in m.items() if v is not None}
        self.t_msgs.put_item(Item=m)

    def list_messages(self, need_id):
        res = self.t_msgs.query(KeyConditionExpression=Key('need_id').eq(need_id))
        items = res.get('Items', [])
        items.sort(key=lambda x: x.get('created_at', ''))
        result = []
        for d in items:
            d['slots'] = json.loads(d.get('slots', '{}'))
            d['llm_used'] = bool(d.get('llm_used', 0))
            result.append(_from_decimal(d))
        return result

    def get_consent(self, user_id):
        res = self.t_consent.get_item(Key={'user_id': user_id})
        return res['Item'].get('status', 'unknown') if 'Item' in res else 'unknown'

    def set_consent(self, user_id, status):
        now = datetime.utcnow().isoformat()
        self.t_consent.put_item(Item={
            'user_id': user_id, 'status': status, 'updated_at': now,
            'opted_out_at': now if status == 'revoked' else None
        })

    def log_audit(self, actor, action, need_id=None, donor_id=None, reason=None, pii_accessed=False, cost_usd=0.0):
        item = {
            'actor': actor, 'ts': datetime.utcnow().isoformat(), 'action': action,
            'pii_accessed': int(pii_accessed), 'cost_usd': Decimal(str(cost_usd))
        }
        if need_id: item['need_id'] = need_id
        if donor_id: item['donor_id'] = donor_id
        if reason: item['reason'] = reason
        self.t_audit.put_item(Item=item)

    def get_audit(self, need_id=None, limit=100):
        if need_id:
            res = self.t_audit.scan(FilterExpression=Attr('need_id').eq(need_id))
        else:
            res = self.t_audit.scan()
        items = res.get('Items', [])
        items.sort(key=lambda x: x.get('ts', ''), reverse=True)
        return _from_decimal(items[:limit])

    def log_cost(self, need_id, model_id, call_type, input_tokens, output_tokens, cost_usd):
        item = {
            'need_id': need_id or 'GLOBAL', 'ts': datetime.utcnow().isoformat(),
            'model_id': model_id, 'call_type': call_type,
            'input_tokens': input_tokens, 'output_tokens': output_tokens,
            'cost_usd': Decimal(str(cost_usd))
        }
        self.t_cost.put_item(Item=item)

    def get_cost_total(self):
        res = self.t_cost.scan()
        return sum(float(i.get('cost_usd', 0)) for i in res.get('Items', []))

    def get_cost_events(self, limit=20):
        res = self.t_cost.scan()
        items = res.get('Items', [])
        items.sort(key=lambda x: x.get('ts', ''), reverse=True)
        return _from_decimal(items[:limit])

    def get_llm_call_count(self):
        return self.t_cost.scan(Select='COUNT').get('Count', 0)

    def get_message_count(self):
        return self.t_msgs.scan(Select='COUNT').get('Count', 0)

    def get_llm_message_count(self):
        res = self.t_msgs.scan(FilterExpression=Attr('llm_used').eq(1), Select='COUNT')
        return res.get('Count', 0)

    def save_center(self, center: dict):
        c = center.copy()
        c['blood_groups'] = json.dumps(c.get('blood_groups', []))
        c['is_seeded'] = int(c.get('is_seeded', 1))
        c['lat'] = Decimal(str(c['lat']))
        c['lon'] = Decimal(str(c['lon']))
        self.t_centers.put_item(Item=c)

    def list_centers(self):
        res = self.t_centers.scan()
        items = []
        for i in res.get('Items', []):
            d = _from_decimal(i)
            d['blood_groups'] = json.loads(d.get('blood_groups', '[]'))
            items.append(d)
        return items

    def get_nearest_center(self, lat, lon, blood_group=None):
        centers = self.list_centers()
        if not centers: return None
        from api.matching import _haversine
        for c in centers:
            c['_dist'] = _haversine(lat or 17.4, lon or 78.5, c['lat'], c['lon'])
        return min(centers, key=lambda x: x['_dist'])

    def upsert_donor_profile(self, donor_id: str, **kwargs):
        now = datetime.utcnow().isoformat()
        existing = self.get_donor_profile(donor_id) or {}
        existing.update({k: v for k, v in kwargs.items() if v is not None})
        existing['donor_id'] = donor_id
        existing['updated_at'] = now
        existing['total_donations'] = int(existing.get('total_donations', 0))
        self.t_donor.put_item(Item=existing)

    def get_donor_profile(self, donor_id: str) -> dict:
        res = self.t_donor.get_item(Key={'donor_id': donor_id})
        return _from_decimal(res['Item']) if 'Item' in res else {}

    def list_donor_profiles(self) -> list:
        res = self.t_donor.scan()
        items = _from_decimal(res.get('Items', []))
        items.sort(key=lambda x: x.get('updated_at', ''), reverse=True)
        return items

    def save_seeded(self, bridge_id, meta):
        pass


def get_store():
    if STORE_BACKEND == 'dynamo':
        return DynamoStore()
    return LocalStore()
