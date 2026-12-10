#!/usr/bin/env python3
"""
EduTrackAI - Raspberry Pi 4 Central IoT Gateway Daemon (pi_gateway.py)
---------------------------------------------------------------------
Coordinates local hardware sensors (RC522 RFID, SIM800L GSM), manages
timestamps, validates gate entry/exit states, buffers events offline during
network outages, and synchronizes automatically with the FastAPI backend.
"""

import os
import sys
import time
import json
import socket
from datetime import datetime
from pathlib import Path
import urllib.request
import urllib.error

# =========================================================
# CONFIGURATION
# =========================================================
BACKEND_HOST = "10.190.7.49"
BACKEND_PORT = 8000
BACKEND_URL  = f"http://{BACKEND_HOST}:{BACKEND_PORT}/events/hardware"
GATE_DEVICE_ID = "RC522_MAIN_GATE"

# Offline queue file
QUEUE_FILE = Path("/home/pi/edutrack_offline_queue.json")
if not QUEUE_FILE.parent.exists():
    QUEUE_FILE = Path(__file__).resolve().parent / "edutrack_offline_queue.json"

# In-memory student gate state: student_id -> "IN" / "OUT"
_gate_state = {}

# RFID Card to Student mapping
RFID_MAP = {
    "04:5A:3B:C2:11": "STU0001",
    "A3:4F:91:02": "STU0002",
    "B7:C8:12:99": "STU0003",
    "E2:80:68:10": "STU0004",
    "D4:91:AA:55": "STU0005",
    "TEST_CARD_01": "STU0001"
}


# =========================================================
# OFFLINE QUEUE MANAGEMENT
# =========================================================
def load_queue():
    if not QUEUE_FILE.exists():
        return []
    try:
        with open(QUEUE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def save_queue(queue):
    try:
        with open(QUEUE_FILE, "w", encoding="utf-8") as f:
            json.dump(queue, f, indent=2)
    except Exception as e:
        print(f"[QUEUE ERROR] Could not save queue: {e}")

def enqueue_event(event):
    q = load_queue()
    q.append(event)
    save_queue(q)
    print(f"[OFFLINE QUEUE] Event buffered locally. Total in queue: {len(q)}")


# =========================================================
# NETWORK TRANSMISSION
# =========================================================
def send_to_backend(event):
    """Attempts transmission to backend. Returns True if succeeded."""
    try:
        payload = json.dumps(event).encode("utf-8")
        req = urllib.request.Request(
            BACKEND_URL,
            data=payload,
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            if resp.status == 200:
                print(f"[HTTP 200] Sent {event['event_type']} for {event['student_id']}")
                return True
    except Exception as e:
        print(f"[SYNC FAILED] Backend unreachable ({e}).")
    return False

def flush_queue():
    """Retries sending queued events when connectivity returns."""
    q = load_queue()
    if not q:
        return
    print(f"[SYNC] Flushing {len(q)} queued offline events...")
    remaining = []
    for ev in q:
        if not send_to_backend(ev):
            remaining.append(ev)
        time.sleep(0.1)
    save_queue(remaining)
    if not remaining:
        print("[SYNC COMPLETE] All offline events successfully synchronized!")


# =========================================================
# EVENT PROCESSING (RFID GATE TOGGLE)
# =========================================================
def process_rfid_scan(raw_uid):
    uid_clean = raw_uid.strip().upper()
    student_id = RFID_MAP.get(uid_clean, uid_clean)
    now_dt = datetime.now()
    timestamp_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")

    # Toggle entry vs exit
    current_state = _gate_state.get(student_id, "OUT")
    if current_state == "OUT":
        event_type = "gate_entry"
        _gate_state[student_id] = "IN"
    else:
        event_type = "gate_exit"
        _gate_state[student_id] = "OUT"

    event_payload = {
        "student_id": student_id,
        "event_type": event_type,
        "device_id": GATE_DEVICE_ID,
        "timestamp": timestamp_str,
        "metadata": {
            "raw_uid": raw_uid,
            "gate_direction": _gate_state[student_id]
        }
    }

    print(f"[RFID TAP] {student_id} -> {event_type} at {timestamp_str}")
    if not send_to_backend(event_payload):
        enqueue_event(event_payload)


# =========================================================
# HARDWARE INITIALIZATION
# =========================================================
def init_rfid_reader():
    """Initializes MFRC522 SPI library if installed, otherwise uses fallback."""
    try:
        from mfrc522 import SimpleMFRC522
        reader = SimpleMFRC522()
        print("[HARDWARE] MFRC522 SPI Hardware Reader Initialized.")
        return reader
    except ImportError:
        print("[INFO] mfrc522 library not yet installed. Hardware emulation ready.")
        return None


# =========================================================
# MAIN LOOP
# =========================================================
def main():
    print("=" * 55)
    print("  EduTrackAI - Raspberry Pi IoT Gateway Service  ")
    print("=" * 55)
    print(f"Target Backend: {BACKEND_URL}")
    print("Ready to process gate events and maintain offline resilience.\n")

    reader = init_rfid_reader()
    last_flush = time.time()

    while True:
        try:
            # 1. Periodic offline sync retry every 15s
            if time.time() - last_flush > 15:
                flush_queue()
                last_flush = time.time()

            # 2. Hardware RFID reading
            if reader:
                id, text = reader.read_no_block()
                if id:
                    hex_uid = hex(id)[2:].upper()
                    formatted_uid = ":".join(hex_uid[i:i+2] for i in range(0, len(hex_uid), 2))
                    process_rfid_scan(formatted_uid)
                    time.sleep(2) # Prevent rapid re-read
            
            time.sleep(0.5)

        except KeyboardInterrupt:
            print("\nShutting down EduTrack Gateway...")
            break
        except Exception as e:
            print(f"[GATEWAY ERROR] {e}")
            time.sleep(1)

if __name__ == "__main__":
    main()
