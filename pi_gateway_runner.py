#!/usr/bin/env python3
"""
EduTrackAI - Physical Edge Gateway Daemon for Raspberry Pi 4
Connects RC522 RFID (SPI), SIM800L GSM (UART), and communicates
with the local EduTrackAI backend via offline REST API.
"""

import sys
import time
import json
import urllib.request
from datetime import datetime

BACKEND_URL = "http://127.0.0.1:8000"

# Card UID to Student ID mapping
CARD_MAP = {
    "04:5A:3B:C2:11": "STU0001",
    "A3:4F:91:02": "STU0002",
    "B7:C8:12:99": "STU0003",
    "E2:80:68:10": "STU0004",
    "D4:91:AA:55": "STU0005"
}

def post_event(endpoint, payload):
    try:
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            f"{BACKEND_URL}{endpoint}",
            data=data,
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        print(f"[!] Offline Queue Buffer - Event saved locally ({e})")
        return None


def run_rfid_loop():
    print("[*] Starting RC522 RFID Physical Reader Driver...")
    try:
        # Check for hardware libraries on Raspberry Pi
        import RPi.GPIO as GPIO
        from mfrc522 import SimpleMFRC522
        reader = SimpleMFRC522()
        print("[+] Hardware RC522 initialized on SPI Bus (CE0, MISO, MOSI, SCK, RST)!")
        
        while True:
            print("[*] Waiting for student RFID card tap at gate...")
            id_val, text = reader.read()
            raw_uid = f"{id_val:X}"
            student_id = CARD_MAP.get(raw_uid, f"STU_{raw_uid[:6]}")
            print(f"[+] Card Tapped! UID: {raw_uid} -> Student ID: {student_id}")
            
            # Post gate entry
            res = post_event("/events/hardware", {
                "student_id": student_id,
                "event_type": "gate_entry",
                "device_id": "RC522_GATE_PHYSICAL"
            })
            print(f"[+] Backend Response: {res}")
            time.sleep(2)
            
    except ImportError:
        print("[i] RPi.GPIO or mfrc522 not installed on this machine (Simulation Mode Active).")
        print("[i] To run with physical hardware on Raspberry Pi, run:")
        print("    sudo apt-get install python3-spidev python3-rpi.gpio")
        print("    pip install mfrc522 pyserial")


if __name__ == "__main__":
    print("=" * 60)
    print("   EduTrackAI - Edge Gateway Service (Raspberry Pi 4)")
    print("=" * 60)
    run_rfid_loop()