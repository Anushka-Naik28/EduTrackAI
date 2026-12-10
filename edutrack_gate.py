import json, time, threading, urllib.request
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

BACKEND_URL = "http://10.64.245.49:8000/events/hardware"
student_state = {}

def sync_backend(student_id, event_type):
    def _worker():
        try:
            payload = json.dumps({
                "student_id": student_id,
                "event_type": event_type,
                "device_id": "GATE_PI4"
            }).encode('utf-8')
            req = urllib.request.Request(BACKEND_URL, data=payload, headers={'Content-Type': 'application/json'}, method='POST')
            with urllib.request.urlopen(req, timeout=4) as resp:
                pass
            print(f"  [>] Synced {event_type} to Laptop Backend & Dispatched SMS!")
        except Exception as e:
            print(f"  [!] Note: Backend sync ({e})")
    threading.Thread(target=_worker, daemon=True).start()

print("\n" + "=" * 50)
print("  EduTrackAI Gate Station is ONLINE!")
print("  Press Ctrl+C to stop.")
print("=" * 50 + "\n")

# Initial screen before scan: EdutrackAI, Ready...
show_on_screen("EdutrackAI,", "Ready...")

try:
    while True:
        card_id, _ = reader.read()
        hex_id = f"{card_id:X}"
        now_str = datetime.now().strftime("%I:%M %p")
        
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
        
        # 3. Sync to laptop backend (triggers SMS alert if exit)
        sync_backend(student_id, event_type)
        
        # 4. Debounce pause so card can be lifted
        time.sleep(2.0)

except KeyboardInterrupt:
    show_on_screen("EdutrackAI,", "Offline")
    time.sleep(1)
    lcd.clear()
    GPIO.cleanup()
    print("\n[+] Gate station safely closed.")
