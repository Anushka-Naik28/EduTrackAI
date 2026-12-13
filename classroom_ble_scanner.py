import time
import json
import urllib.request
import subprocess

BACKEND_URL = "http://127.0.0.1:8000/events/hardware"

STUDENT_NAMES = {
    "84:C6:92:BD:38:A3": ("STU0001", "Rahul Sharma"),
    "4C:08:E6:D8:B6:77": ("STU0001", "Rahul Sharma"),
    "D1:FD:3F:3D:DE:FE": ("STU0001", "Rahul Sharma"),
    "B4:BF:E9:00:55:BE": ("STU0002", "Priya Patel"),
    "DC:C5:B7:9E:F9:92": ("STU0002", "Priya Patel")
}

def report_classroom_presence(mac_addr, rssi):
    try:
        payload = json.dumps({
            "student_id": mac_addr,
            "event_type": "classroom_presence",
            "device_id": "CLASSROOM_101",
            "metadata": {"rssi": rssi}
        }).encode("utf-8")
        req = urllib.request.Request(BACKEND_URL, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode())
            return data
    except Exception as e:
        print(f"  [!] Backend sync error: {e}", flush=True)
        return None

# MicroPython script for ESP32
MICROPYTHON_SCANNER = '''
import bluetooth, time

ble = bluetooth.BLE()
ble.active(True)

TARGET_MACS = ["84:C6:92:BD:38:A3", "B4:BF:E9:00:55:BE", "4C:08:E6:D8:B6:77", "D1:FD:3F:3D:DE:FE", "DC:C5:B7:9E:F9:92"]

def parse_name(adv_data):
    i = 0
    while i < len(adv_data):
        length = adv_data[i]
        if length == 0:
            break
        t = adv_data[i + 1]
        if t in (0x08, 0x09):
            return bytes(adv_data[i + 2:i + 1 + length]).decode('utf-8', 'ignore')
        i += 1 + length
    return ''

def bt_irq(event, data):
    if event == 5:
        addr_type, addr, adv_type, rssi, adv_data = data
        mac_str = ':'.join(['{:02X}'.format(b) for b in addr])
        dev_name = parse_name(adv_data)
        if mac_str in TARGET_MACS or dev_name.startswith('STU'):
            print(f"PRESENCE:{mac_str}:{rssi}:{dev_name}")

ble.irq(bt_irq)
print("BLE_ACTIVE")

while True:
    ble.gap_scan(3000, 30000, 30000, True)
    time.sleep(3.5)
'''

with open("d:/EduTrackAI/esp32_runtime.py", "w") as f:
    f.write(MICROPYTHON_SCANNER)

print("=" * 60, flush=True)
print("  EduTrackAI Classroom BLE Scanner (ESP32 on COM6)", flush=True)
print("  Listening for Student Bluetooth 4.0 ID Badge...", flush=True)
print("=" * 60, flush=True)

last_reported = {}

while True:
    try:
        cmd = ["D:/EduTrackAI/Backend/venv/Scripts/mpremote.exe", "connect", "COM6", "run", "d:/EduTrackAI/esp32_runtime.py"]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)

        for line in iter(proc.stdout.readline, ''):
            line = line.strip()
            if not line:
                continue
            if "BLE_ACTIVE" in line:
                print(" [+] ESP32 BLE Hardware is ACTIVE and scanning classroom!", flush=True)
            elif line.startswith("PRESENCE:"):
                parts = line.split(":")
                if len(parts) >= 8:
                    mac = ":".join(parts[1:7])
                    try:
                        rssi = int(parts[7])
                    except:
                        rssi = -60
                    dev_name = parts[8] if len(parts) > 8 else ""
                    
                    now = time.time()
                    if (now - last_reported.get(mac, 0)) > 8:
                        last_reported[mac] = now
                        stu_info = STUDENT_NAMES.get(mac, (dev_name or "UNKNOWN", "Student"))
                        stu_id, stu_name = stu_info
                        print(f"\n [>] CLASSROOM BEACON DETECTED: {stu_name} ({stu_id})", flush=True)
                        print(f"     MAC: {mac} | Signal: {rssi} dBm", flush=True)
                        res = report_classroom_presence(mac, rssi)
                        if res and res.get("status") == "recorded":
                            print("     [OK] Logged into Classroom Database: PRESENT IN CLASS!", flush=True)
        time.sleep(2)
    except Exception as e:
        print(f"Scanner reconnecting: {e}", flush=True)
        time.sleep(3)
