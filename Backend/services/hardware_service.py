import os
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / '.env')

STORAGE_DIR = Path(__file__).resolve().parent.parent / 'database' / 'local_data'
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
EVENTS_FILE = STORAGE_DIR / 'hardware_events.json'
SMS_LOGS_FILE = STORAGE_DIR / 'sms_logs.json'

RFID_CARD_MAP: Dict[str, str] = {
    '74:5F:60:4B:0': 'STU0001',
    '745F604B0': 'STU0001',
    '31238522032': 'STU0001',
    '84:C6:92:BD:38:A3': 'STU0001',
    '84C692BD38A3': 'STU0001',
    'D1:FD:3F:3D:DE:FE': 'STU0001',
    'D1FD3F3DDEFE': 'STU0001',
    '4C:08:E6:D8:B6:77': 'STU0001',
    '4C08E6D8B677': 'STU0001',
    '27:40:09:02:6C': 'STU0002',
    '274009026C': 'STU0002',
    '168578056812': 'STU0002',
    'B4:BF:E9:00:55:BE': 'STU0002',
    'B4BFE90055BE': 'STU0002',
    'STU002': 'STU0002',
    'DC:C5:B7:9E:F9:92': 'STU0002',
    'STU001': 'STU0001',
    '04:5A:3B:C2:11': 'STU0001',
    'A3:4F:91:02': 'STU0002',
    'B7:C8:12:99': 'STU0003',
    'E2:80:68:10': 'STU0004',
    'D4:91:AA:55': 'STU0005',
    'TEST_CARD_01': 'STU0001'
}

_recent_events_cache: Dict[str, float] = {}
DEBOUNCE_SECONDS = 10.0
DEFAULT_RSSI_THRESHOLD = -75

def resolve_student_id(identifier: str) -> str:
    clean_id = identifier.strip().upper()
    return RFID_CARD_MAP.get(clean_id, identifier.strip())

def is_duplicate_event(student_id: str, event_type: str) -> bool:
    key = f'{student_id}:{event_type}'
    now = time.time()
    last_time = _recent_events_cache.get(key, 0.0)
    if (now - last_time) < DEBOUNCE_SECONDS:
        return True
    _recent_events_cache[key] = now
    return False

def log_hardware_event(event_data: Dict[str, Any]) -> None:
    events = []
    if EVENTS_FILE.exists():
        try:
            with open(EVENTS_FILE, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if content:
                    events = json.loads(content)
        except Exception:
            events = []
    events.append(event_data)
    if len(events) > 2000:
        events = events[-2000:]
    with open(EVENTS_FILE, 'w', encoding='utf-8') as f:
        json.dump(events, f, indent=2)

def get_hardware_events(limit: int = 50) -> List[Dict[str, Any]]:
    if not EVENTS_FILE.exists():
        return []
    try:
        with open(EVENTS_FILE, 'r', encoding='utf-8') as fe:
            content = fe.read().strip()
            if not content:
                return []
            events = json.loads(content)
            events.reverse()
            return events[:limit]
    except Exception:
        return []

FAST2SMS_API_KEY = os.getenv("FAST2SMS_API_KEY", "")
DEFAULT_PARENT_PHONE = os.getenv("DEFAULT_PARENT_PHONE", "")

def dispatch_live_sms(phone: str, message: str) -> bool:
    if not FAST2SMS_API_KEY:
        print("[!] FAST2SMS_API_KEY not configured in Backend/.env; SMS logged locally only.")
        return False
    target_phone = (phone or "").replace("+91", "").replace(" ", "").replace("-", "").strip()
    if not target_phone or len(target_phone) < 10:
        target_phone = DEFAULT_PARENT_PHONE
    if not target_phone or len(target_phone) < 10:
        print("[!] No valid recipient phone configured; SMS logged locally only.")
        return False
    try:
        url = "https://www.fast2sms.com/dev/bulkV2"
        payload = {
            "route": "q",
            "message": message,
            "language": "english",
            "flash": 0,
            "numbers": target_phone
        }
        headers = {
            "authorization": FAST2SMS_API_KEY,
            "Content-Type": "application/json"
        }
        import requests
        resp = requests.post(url, json=payload, headers=headers, timeout=10)
        data = resp.json()
        return bool(data.get("return", False))
    except Exception as e:
        print(f"[!] SMS Dispatch Error: {e}")
        return False

def log_sms_alert(phone: str, message: str, alert_type: str, status: str = 'SENT') -> Dict[str, Any]:
    dispatch_success = dispatch_live_sms(phone, message)
    actual_status = "SENT" if dispatch_success else "LOGGED_LOCAL"
    record = {
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'phone': phone,
        'message': message,
        'alert_type': alert_type,
        'status': actual_status,
        'live_dispatched': dispatch_success
    }
    logs = []
    if SMS_LOGS_FILE.exists():
        try:
            with open(SMS_LOGS_FILE, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if content:
                    logs = json.loads(content)
        except Exception:
            logs = []
    logs.append(record)
    with open(SMS_LOGS_FILE, 'w', encoding='utf-8') as f:
        json.dump(logs, f, indent=2)
    return record

def get_sms_logs(limit: int = 50) -> List[Dict[str, Any]]:
    if not SMS_LOGS_FILE.exists():
        return []
    try:
        with open(SMS_LOGS_FILE, 'r', encoding='utf-8') as f:
            content = f.read().strip()
            if not content:
                return []
            logs = json.loads(content)
            logs.reverse()
            return logs[:limit]
    except Exception:
        return []
