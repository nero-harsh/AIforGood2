import os
import sys
import uuid
import random
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from api.store import get_store
from api.orchestrator.states import State

def seed_demo_data():
    store = get_store()
    now = datetime.utcnow()
    
    # 1. Need for Layer 0 Regex (DONOR_ASKED)
    need_id_1 = str(uuid.uuid4())
    store.save_need({
        'need_id': need_id_1,
        'patient_name': 'Aarav Kumar (L0 Regex Demo)',
        'blood_group': 'O+',
        'hospital_name': 'Apollo Hospital',
        'due_date': (now + timedelta(days=2)).isoformat(),
        'state': State.DONOR_ASKED,
        'current_donor_id': 'donor-demo-1',
        'autonomy_mode': 'approve',
        'created_at': now.isoformat()
    })
    
    # 2. Need for Layer 3 LangGraph QA (DONOR_ASKED)
    need_id_2 = str(uuid.uuid4())
    store.save_need({
        'need_id': need_id_2,
        'patient_name': 'Priya Singh (L3 LangGraph Demo)',
        'blood_group': 'A-',
        'hospital_name': 'Max Super Speciality',
        'due_date': (now + timedelta(days=1)).isoformat(),
        'state': State.DONOR_ASKED,
        'current_donor_id': 'donor-demo-2',
        'autonomy_mode': 'approve',
        'created_at': now.isoformat()
    })
    
    # 3. Need for Layer 2 LangChain Structured Extraction (DONOR_ASKED)
    need_id_3 = str(uuid.uuid4())
    store.save_need({
        'need_id': need_id_3,
        'patient_name': 'Rohan Patel (L2 LangChain Demo)',
        'blood_group': 'B+',
        'hospital_name': 'Fortis Escorts',
        'due_date': (now + timedelta(days=3)).isoformat(),
        'state': State.DONOR_ASKED,
        'current_donor_id': 'donor-demo-3',
        'autonomy_mode': 'approve',
        'created_at': now.isoformat()
    })
    
    # 4. Need for Full Autonomy Mode Demo (NEED_RAISED)
    need_id_4 = str(uuid.uuid4())
    store.save_need({
        'need_id': need_id_4,
        'patient_name': 'Ananya Sharma (Auto-Mode Demo)',
        'blood_group': 'AB+',
        'hospital_name': 'AIIMS Delhi',
        'due_date': (now + timedelta(days=1)).isoformat(),
        'state': State.NEED_RAISED,
        'current_donor_id': None,
        'autonomy_mode': 'auto',
        'created_at': now.isoformat()
    })
    
    print("✅ Successfully seeded perfect demo data into SQLite.")
    print("1. Command Center -> Test Layer 0 Regex on 'Aarav Kumar'")
    print("2. Command Center -> Test Layer 3 LangGraph on 'Priya Singh'")
    print("3. Command Center -> Test Layer 2 LangChain on 'Rohan Patel'")
    print("4. Command Center -> Click 'Initiate Outreach' on 'Ananya Sharma' to watch Full Autonomy bypass AWAITING_APPROVAL.")

if __name__ == "__main__":
    seed_demo_data()
