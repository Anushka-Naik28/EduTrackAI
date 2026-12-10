import urllib.request
import json
import sys

BASE_URL = 'http://127.0.0.1:8000'

def send_post(endpoint, payload):
    try:
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(f'{BASE_URL}{endpoint}', data=data, headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        return {'error': str(e)}

def send_get(endpoint):
    try:
        with urllib.request.urlopen(f'{BASE_URL}{endpoint}') as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        return {'error': str(e)}

def banner():
    print('\n' + '='*55)
    print('      EduTrackAI - Hardware & IoT Gateway Simulator')
    print('='*55)
    print(' [1] Tap RFID Student Card (Gate Entry)')
    print(' [2] Tap RFID Student Card (Gate Exit)')
    print(' [3] Simulate ESP32 BLE Classroom Presence Scan')
    print(' [4] Simulate SIM800L GSM Emergency SMS Alert')
    print(' [5] View Gateway & Sensor Subsystems Status')
    print(' [6] View Recent Hardware Events Log')
    print(' [0] Exit')
    print('='*55)

def main():
    while True:
        banner()
        choice = input(' Select an option (0-6): ').strip()
        if choice == '0':
            print(' Exiting simulator. Goodbye!')
            break
        elif choice == '1':
            card_id = input(' Enter RFID Card UID or Student ID [default: 04:5A:3B:C2:11]: ').strip() or '04:5A:3B:C2:11'
            gate = input(' Enter Gate Device ID [default: RC522_MAIN_GATE]: ').strip() or 'RC522_MAIN_GATE'
            res = send_post('/events/hardware', {'student_id': card_id, 'event_type': 'gate_entry', 'device_id': gate})
            print('\n [GATE ENTRY RESPONSE]:', json.dumps(res, indent=2))
        elif choice == '2':
            card_id = input(' Enter RFID Card UID or Student ID [default: 04:5A:3B:C2:11]: ').strip() or '04:5A:3B:C2:11'
            gate = input(' Enter Gate Device ID [default: RC522_MAIN_GATE]: ').strip() or 'RC522_MAIN_GATE'
            res = send_post('/events/hardware', {'student_id': card_id, 'event_type': 'gate_exit', 'device_id': gate})
            print('\n [GATE EXIT RESPONSE]:', json.dumps(res, indent=2))
        elif choice == '3':
            student_id = input(' Enter Student ID [default: STU0001]: ').strip() or 'STU0001'
            room = input(' Enter Classroom Scanner ID [default: ESP32_ROOM_101]: ').strip() or 'ESP32_ROOM_101'
            rssi_str = input(' Enter BLE Signal RSSI in dBm (e.g. -60 for inside, -85 for hallway) [default: -62]: ').strip() or '-62'
            try:
                rssi = int(rssi_str)
            except ValueError:
                rssi = -62
            res = send_post('/events/hardware', {'student_id': student_id, 'event_type': 'classroom_presence', 'device_id': room, 'metadata': {'rssi': rssi}})
            print('\n [BLE SCAN RESPONSE]:', json.dumps(res, indent=2))
        elif choice == '4':
            phone = input(' Enter Phone Number [default: +919876543210]: ').strip() or '+919876543210'
            msg = input(' Enter SMS Message [default: Student STU0001 has entered campus]: ').strip() or 'Student STU0001 has entered campus'
            res = send_post('/alerts/sms', {'phone': phone, 'message': msg, 'alert_type': 'TEST_ALERT'})
            print('\n [SMS ALERT RESPONSE]:', json.dumps(res, indent=2))
        elif choice == '5':
            res = send_get('/hardware/status')
            print('\n [GATEWAY STATUS]:', json.dumps(res, indent=2))
        elif choice == '6':
            res = send_get('/events/hardware')
            print('\n [RECENT HARDWARE EVENTS]:', json.dumps(res, indent=2))
        else:
            print(' Invalid option. Please choose between 0 and 6.')

if __name__ == '__main__':
    main()
