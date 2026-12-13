import json, os, time, threading, urllib.request
from datetime import datetime
import RPi.GPIO as GPIO
from RPLCD.i2c import CharLCD
from mfrc522 import SimpleMFRC522

# 1. Hardware Wakeup & Reset for RC522 RFID
GPIO.setmode(GPIO.BOARD)
GPIO.setwarnings(False)
GPIO.setup(22, GPIO.OUT)
GPIO.output(22, GPIO.LOW)
time.sleep(0.1)
GPIO.output(22, GPIO.HIGH)
time.sleep(0.2)

# 2. Initialize 16x2 LCD Display and RFID Reader
lcd = CharLCD('PCF8574', 0x27, cols=16, rows=2)
lcd.backlight_enabled = True
reader = SimpleMFRC522()

def show_on_screen(line1, line2=""):
    try:
        lcd.clear()
        time.sleep(0.1)
        text = f"{line1[:16]}\r\n{line2[:16]}"
        lcd.write_string(text)
        print(f"  [LCD] {line1.strip()} | {line2.strip()}")
    except Exception as e:
        print(f"  [!] LCD display error: {e}")

BACKEND_URL = "http://10.32.210.49:8000/events/hardware"
QUEUE_FILE = "/home/pi/gate_offline_queue.json" if os.path.isdir("/home/pi") else "gate_offline_queue.json"
_queue_lock = threading.Lock()
student_state = {}

def _load_queue():
    if not os.path.exists(QUEUE_FILE):
        return []
    try:
        with open(QUEUE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []

def _save_queue(items):
    try:
        with open(QUEUE_FILE, "w", encoding="utf-8") as f:
            json.dump(items, f, indent=2)
    except Exception as e:
        print(f"  [!] Queue write error: {e}")

def _post_event(event_obj):
    payload = json.dumps(event_obj).encode("utf-8")
    req = urllib.request.Request(
        BACKEND_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=4) as resp:
        return resp.status == 200

def flush_offline_queue():
    with _queue_lock:
        queued = _load_queue()
        if not queued:
            return
        remaining = []
        sent_count = 0
        for idx, ev in enumerate(queued):
            try:
                if _post_event(ev):
                    sent_count += 1
                else:
                    remaining = queued[idx:]
                    break
            except Exception:
                remaining = queued[idx:]
                break
        _save_queue(remaining)
        if sent_count > 0:
            print(f"  [SYNC] Flushed {sent_count} queued offline event(s) to Laptop Backend! (Remaining: {len(remaining)})")

def _queue_sync_loop():
    while True:
        time.sleep(10)
        flush_offline_queue()

def sync_backend(student_id, event_type, exact_timestamp):
    event_obj = {
        "student_id": student_id,
        "event_type": event_type,
        "device_id": "GATE_PI4",
        "timestamp": exact_timestamp,
    }
    def _worker():
        try:
            _post_event(event_obj)
            print(f"  [>] Synced {event_type} to Laptop Backend & Dispatched SMS!")
            flush_offline_queue()
        except Exception as e:
            with _queue_lock:
                queued = _load_queue()
                queued.append(event_obj)
                _save_queue(queued)
                total = len(queued)
            print(f"  [OFFLINE BUFFER] Backend unreachable ({e}). Saved locally! (Queue: {total})")
    threading.Thread(target=_worker, daemon=True).start()

threading.Thread(target=_queue_sync_loop, daemon=True).start()

print("\n" + "=" * 50)
print("  EduTrackAI Gate Station is ONLINE!")
print("  Offline Resilience Buffer: ENABLED")
print("  Press Ctrl+C to stop.")
print("=" * 50 + "\n")

# Initial screen before scan: EdutrackAI, Ready...
show_on_screen("EdutrackAI,", "Ready...")

try:
    while True:
        card_id, _ = reader.read()
        hex_id = f"{card_id:X}"
        now_dt = datetime.now()
        now_str = now_dt.strftime("%I:%M %p")
        exact_ts = now_dt.strftime("%Y-%m-%d %H:%M:%S")
        
        # Identify student from card (Clean first name: Rahul / Priya)
        if "745F" in hex_id or "3123" in str(card_id):
            student_id = "STU0001"
            display_name = "Rahul"
            full_name = "Rahul Sharma"
        elif "2740" in hex_id or "1685" in str(card_id):
            student_id = "STU0002"
            display_name = "Priya"
            full_name = "Priya Patel"
        else:
            student_id = f"CARD_{hex_id}"
            display_name = "Guest"
            full_name = f"Guest ({hex_id[:6]})"
            
        current = student_state.get(student_id, "OUT")
        new_state = "IN" if current == "OUT" else "OUT"
        event_type = "gate_entry" if new_state == "IN" else "gate_exit"
        student_state[student_id] = new_state
        
        # Format requested:
        # Line 1: Rahul or Priya
        # Line 2: IN02:54 PM or OUT02:54 PM (no colon, no space)
        line1_text = display_name
        line2_text = f"{new_state}{now_str}"
        
        # 1. Print in terminal
        print("\n" + "#" * 45)
        print(f" [+] CARD DETECTED: {full_name}")
        print(f"     Status: {new_state} ({'Entry' if new_state == 'IN' else 'Exit'})")
        print(f"     Time:   {now_str}")
        print("#" * 45)
        
        # 2. Update physical 16x2 LCD screen and KEEP IT DISPLAYED
        show_on_screen(line1_text, line2_text)
        
        # 3. Sync to laptop backend (or buffer offline if unreachable)
        sync_backend(student_id, event_type, exact_ts)
        
        # 4. Debounce pause so card can be lifted
        time.sleep(2.0)

except KeyboardInterrupt:
    show_on_screen("EdutrackAI,", "Offline")
    time.sleep(1)
    lcd.clear()
    GPIO.cleanup()
    print("\n[+] Gate station safely closed.")
