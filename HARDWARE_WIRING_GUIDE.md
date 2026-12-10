# EduTrackAI - Physical Hardware Wiring & Pinout Guide

## 1. RC522 RFID Gate Reader Pinout (SPI Bus)

The RC522 RFID module communicates with the Raspberry Pi 4 Model B via the hardware SPI bus.

> **CRITICAL VOLTAGE WARNING**: The RC522 operates strictly at **3.3V**. Connecting VCC to the 5V pin on the Raspberry Pi will burn the RC522 chip.

| RC522 Pin | Raspberry Pi 4 Physical Pin | GPIO / Function | Wire Recommendation |
| :--- | :--- | :--- | :--- |
| **VCC** | **Pin 1** | **3.3V Power** | Red |
| **RST** | **Pin 22** | **GPIO 25** | White |
| **GND** | **Pin 6** | **Ground** | Black |
| **IRQ** | Not Connected | Unused | Leave Empty |
| **MISO** | **Pin 21** | **GPIO 9 (SPI0 MISO)** | Yellow |
| **MOSI** | **Pin 19** | **GPIO 10 (SPI0 MOSI)** | Blue |
| **SCK** | **Pin 23** | **GPIO 11 (SPI0 SCLK)** | Green |
| **SDA / SS** | **Pin 24** | **GPIO 8 (SPI0 CE0)** | Orange |

---

## 2. SIM800L GSM Module (Emergency SMS Alerting)

The SIM800L module connects to the Raspberry Pi hardware UART serial port (`/dev/ttyS0` or `/dev/ttyAMA0`).

> **CRITICAL CURRENT WARNING**: During network registration and transmission bursts, the SIM800L draws up to **2.0 Amperes** at 3.7V - 4.2V. 
> - **DO NOT** power the SIM800L directly from the Raspberry Pi 3.3V or 5V GPIO header. Doing so will cause the Pi to brown-out and crash.
> - **DO** use an external 5V 2A power supply stepped down through an LM2596 buck converter (tuned to 4.0V) or an external 3.7V 18650 Li-ion battery.
> - **ALWAYS connect external Ground to Raspberry Pi Ground** (Pin 9 or Pin 14) so they share a common ground reference.

| SIM800L Pin | Target Connection | Notes |
| :--- | :--- | :--- |
| **VCC** | **External 4.0V (2A Power Supply)** | Red wire from buck converter |
| **GND** | **External GND + RPi Pin 9 (Ground)** | Common Ground is essential |
| **TXD** | **Raspberry Pi Pin 10 (GPIO 15 - RXD0)** | Receives AT command responses |
| **RXD** | **Raspberry Pi Pin 8 (GPIO 14 - TXD0)** | Sends AT command requests |
| **RST / DTR** | Unused / Leave Floating | High-impedance default |

---

## 3. ESP32 BLE Classroom Scanner

- Powered by a standard 5V Micro-USB phone charger or USB port.
- Placed on the wall or teacher desk inside each classroom.
- Runs Bluetooth Low Energy (BLE) scanning loop.
- Automatically discards signals below **-75 dBm** to eliminate hallway walking noise.

---

## 4. Raspberry Pi Deployment & Setup Steps

### Enable SPI and UART on Raspberry Pi
In the Raspberry Pi terminal, run:
```bash
sudo raspi-config
```
1. Go to **Interface Options** -> **SPI** -> Select **Yes** (Enable).
2. Go to **Interface Options** -> **Serial Port**:
   - Would you like a login shell over serial? Select **No**.
   - Would you like serial port hardware enabled? Select **Yes**.
3. Reboot: `sudo reboot`.

### Install Hardware Drivers
```bash
sudo apt-get update
sudo apt-get install -y python3-spidev python3-rpi.gpio
pip3 install mfrc522 pyserial
```

### Run Physical Gateway
```bash
python3 /path/to/EduTrackAI/pi_gateway_runner.py
```