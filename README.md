# EduTrackAI — IoT Attendance Monitoring & Academic Dropout Prevention System

EduTrackAI is an integrated IoT + Deep Learning platform that tracks school campus entry/exit and classroom presence in real time, triggers automated bunking and early-departure SMS alerts, and evaluates student dropout risk using a PyTorch **SAINT** (Self-Attention and Intersample Attention Transformer) model combined with live attendance metrics.

---

## System Architecture

1. **School Gate Station (Raspberry Pi 4 + RC522 RFID + 16x2 I2C LCD)**
   - Scans student RFID cards (`gate_entry` / `gate_exit`), updates the physical `16x2` LCD (`EdutrackAI, Ready...` $\rightarrow$ `Name / IN or OUT + Timestamp`), logs taps locally if Wi-Fi/server goes offline (`/home/pi/gate_offline_queue.json`), and syncs automatically to the backend.
2. **Classroom Proximity Scanner (ESP32 + BLE Student Beacons)**
   - Runs MicroPython BLE scanning over `COM6` (`classroom_ble_scanner.py`) or standalone Arduino firmware (`hardware/esp32_classroom_scanner/esp32_classroom_scanner.ino`) to detect student BLE beacons (`HM-10` / `ESP32`) inside the classroom using an RSSI threshold (`> -75 dBm`).
3. **Backend API & AI Engine (FastAPI + PyTorch SAINT)**
   - **SAINT Transformer (`Backend/services/saint_model.py`):** 110,179 trainable parameters trained on 4,424 student records across 15 features (7 categorical + 8 numerical) predicting `Dropout`, `Enrolled`, or `Graduate`.
   - **60:40 Composite Risk Evaluator (`Backend/services/risk_evaluator.py`):**
     $$R = (0.60 \times P_d) + (0.40 \times A_d)$$
     where $P_d$ is the SAINT dropout probability and $A_d = \max(0, \frac{100 - \text{Attendance}\%}{100})$.
     - High Risk: $R \ge 0.55$ | Medium Risk: $0.30 \le R < 0.55$ | Low Risk: $R < 0.30$.
   - **Bunking & Early-Exit Detection:** Compares Gate RFID status against Classroom BLE proximity per period (`GET /period/check?period=1`) and dispatches SMS alerts via Fast2SMS (with local fallback logging in offline mode).
   - **Offline Local Database Fallback (`Backend/database/mongodb.py`):** Uses Cloud MongoDB when configured and automatically falls back to local JSON storage (`Backend/database/local_data/`) when offline.
4. **Web Dashboard (React 19 + Vite)**
   - Displays student dropout analytics, risk breakdowns, and an auto-refreshing **IoT Hardware Gateway & Sensor Hub** live event stream.

---

## Project Structure & Executable Files

```text
EduTrackAI/
├── Backend/
│   ├── main.py                              # FastAPI application entry point
│   ├── requirements.txt                     # Python backend dependencies
│   ├── .env.example                         # Environment variable template
│   ├── database/
│   │   └── mongodb.py                       # Cloud MongoDB + Offline Local JSON Engine
│   ├── models/
│   │   ├── saint_dropout_prediction_model.pth
│   │   ├── saint_preprocessing.pkl
│   │   └── student_model_data.csv           # 4,424 student academic records
│   └── services/
│       ├── saint_model.py                   # SAINT Transformer definition & inference
│       ├── risk_evaluator.py                # 60:40 Composite risk & alert logic
│       ├── hardware_service.py              # RFID/BLE mapping, debouncing, SMS dispatch
│       └── pi_gateway.py                    # Offline-buffered RFID gateway module
├── frontend/
│   ├── package.json                         # React + Vite configuration
│   └── src/
│       ├── App.jsx                          # Dashboard UI & live sensor feed
│       └── App.css
├── hardware/
│   └── esp32_classroom_scanner/
│       └── esp32_classroom_scanner.ino      # Arduino ESP32 Wi-Fi + BLE scanner sketch
├── edutrack_gate.py                         # Executable Raspberry Pi RFID + 16x2 LCD gate script
├── classroom_ble_scanner.py                 # Executable ESP32 MicroPython BLE scanner bridge
├── esp32_stu002_beacon.py                   # Executable MicroPython BLE beacon for 2nd ESP32 (STU002)
├── simulate_hardware.py                     # Software hardware simulator (demo without physical boards)
├── train_saint.py                           # Reproducible SAINT training pipeline
├── HARDWARE_WIRING_GUIDE.md                 # Pinout & wiring reference (RC522, SIM800L, ESP32)
├── start_edutrack.bat                       # Windows one-click Backend + Frontend launcher
└── stop_edutrack.bat                        # Windows service stopper
```

---

## How to Run (Executable Setup Guide)

### 1. Environment Configuration
Create `Backend/.env` from `Backend/.env.example`:
```env
MONGODB_URI=mongodb+srv://<username>:<password>@<cluster-url>/?appName=Cluster0
FAST2SMS_API_KEY=your_fast2sms_api_key_here
DEFAULT_PARENT_PHONE=your_10_digit_parent_phone
```
> *Note: If `MONGODB_URI` is left blank or internet is unavailable, the backend automatically switches to the offline local JSON database engine.*

### 2. Install Dependencies & Start Backend (FastAPI)
```bash
cd Backend
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
# source venv/bin/activate

pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
- API Docs (Swagger UI): `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/health`

### 3. Install Dependencies & Start Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
- Web Dashboard: `http://localhost:5173`

*(On Windows with the environment pre-configured, you can also run `start_edutrack.bat` and `stop_edutrack.bat`.)*

### 4. Run Hardware Modules (or Simulator)
- **Software Simulator (No physical hardware required):**
  ```bash
  python simulate_hardware.py
  ```
- **Raspberry Pi Gate Station (RFID + 16x2 I2C LCD):**
  Update `BACKEND_URL` in `edutrack_gate.py` to your backend laptop IP, then run on the Raspberry Pi:
  ```bash
  sudo python3 edutrack_gate.py
  ```
- **Classroom ESP32 BLE Scanner (MicroPython over USB Serial):**
  ```bash
  python classroom_ble_scanner.py
  ```

### 5. Retrain SAINT Model (Optional)
```bash
python train_saint.py
```

---

## Key API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Backend service health check |
| `GET` | `/students` | List dataset students |
| `POST` | `/predict` | Run SAINT dropout prediction for a student |
| `POST` | `/events/hardware` | Ingest `gate_entry`, `gate_exit`, or `classroom_presence` events |
| `GET` | `/events/hardware` | Fetch recent physical sensor events |
| `GET/POST` | `/period/check?period=1` | Evaluate Gate vs. Classroom BLE presence & flag bunking |
| `GET` | `/student/{student_id}/risk-assessment` | Compute 60:40 composite risk score (`Low` / `Medium` / `High`) |
| `GET` | `/hardware/status` | Active sensor statuses and dispatch counts |
| `GET` | `/alerts/sms` | Retrieve dispatched / locally logged SMS alerts |

---

## Hardware Wiring Reference
See [HARDWARE_WIRING_GUIDE.md](HARDWARE_WIRING_GUIDE.md) for Raspberry Pi 4 GPIO pinouts for the RC522 RFID reader, `16x2` I2C LCD (`0x27`), and SIM800L GSM power guidelines.
