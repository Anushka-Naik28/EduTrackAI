import bluetooth
import time
from machine import Pin

ble = bluetooth.BLE()
ble.active(True)

mac = ble.config('mac')[1]
print("STU002 BLE MAC:", ':'.join('{:02X}'.format(b) for b in mac))

name = b'STU002'
adv_data = bytearray([0x02, 0x01, 0x06, len(name) + 1, 0x09]) + name
ble.gap_advertise(100000, adv_data=adv_data)
print("Broadcasting BLE beacon as STU002 (Priya Patel)...")

led = Pin(2, Pin.OUT)
while True:
    led.value(1)
    time.sleep(0.2)
    led.value(0)
    time.sleep(1.8)
