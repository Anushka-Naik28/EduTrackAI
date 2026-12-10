from typing import Optional
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from pydantic import BaseModel
import pandas as pd
from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import PlainTextResponse
from services.saint_model import predict_student

from database.mongodb import (
    students_collection,
    attendance_collection,
    predictions_collection,
    ble_collection
)
from services.risk_evaluator import evaluate_student_risk_and_alerts
from services.hardware_service import (
    resolve_student_id,
    is_duplicate_event,
    log_hardware_event,
    get_hardware_events,
    log_sms_alert,
    get_sms_logs,
    RFID_CARD_MAP,
    DEFAULT_RSSI_THRESHOLD,
    DEFAULT_PARENT_PHONE
)
from datetime import datetime


app = FastAPI(
    title="EduTrackAI API",
    description="AI-powered student dropout prediction and attendance management system",
    version="1.0.0"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =========================================================
# DATA MODELS
# =========================================================

class StudentData(BaseModel):
    student_id: str

    Course: int
    Previous_qualification: int
    Previous_qualification_grade: float
    Admission_grade: float
    Displaced: int
    Debtor: int
    Tuition_fees_up_to_date: int
    Scholarship_holder: int
    Age_at_enrollment: int
    International: int
    Curricular_units_1st_sem_enrolled: int
    Curricular_units_1st_sem_evaluations: int
    Curricular_units_1st_sem_approved: int
    Curricular_units_1st_sem_grade: float
    Curricular_units_1st_sem_without_evaluations: int

class StudentRecord(BaseModel):
    student_id: str
    name: str
    department: str
    year: int
    email: Optional[str] = None


class AttendanceData(BaseModel):
    student_id: str
    date: str
    time: str
    status: str

class HardwareEvent(BaseModel):
    student_id: str
    event_type: str
    device_id: str
    timestamp: Optional[str] = None
    metadata: Optional[dict] = None

class SMSAlertRequest(BaseModel):
    phone: str
    message: str
    alert_type: str = "MANUAL_ALERT"


# =========================================================
# HOME
# =========================================================

@app.get("/")
def home():
    return {
        "message": "Welcome to EduTrackAI API",
        "status": "Backend is running successfully"
    }


# =========================================================
# HEALTH CHECK
# =========================================================

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "EduTrackAI backend"
    }


# =========================================================
# STUDENT MANAGEMENT
# =========================================================

@app.post("/students")
def add_student(data: StudentRecord):
    student_record = {
        "student_id": str(data.student_id),
        "name": str(data.name),
        "department": str(data.department),
        "year": int(data.year),
        "email": str(data.email) if data.email is not None else None
    }

    students_collection.insert_one(student_record)

    response_data = {
        "message": "Student added successfully",
        "student": {
            "student_id": student_record["student_id"],
            "name": student_record["name"],
            "department": student_record["department"],
            "year": student_record["year"],
            "email": student_record["email"]
        }
    }

    return response_data


@app.get("/students")
def get_students():
    students = []

    for _, row in student_model_data.iterrows():
        student = {
            "student_id": row["student_id"],
            "Target": row["Target"],

            "Course": row["Course"],
            "Previous qualification": row["Previous qualification"],
            "Previous qualification (grade)": row[
                "Previous qualification (grade)"
            ],
            "Admission grade": row["Admission grade"],
            "Displaced": row["Displaced"],
            "Debtor": row["Debtor"],
            "Tuition fees up to date": row[
                "Tuition fees up to date"
            ],
            "Scholarship holder": row["Scholarship holder"],
            "Age at enrollment": row["Age at enrollment"],
            "International": row["International"],

            "Curricular units 1st sem (enrolled)": row[
                "Curricular units 1st sem (enrolled)"
            ],
            "Curricular units 1st sem (evaluations)": row[
                "Curricular units 1st sem (evaluations)"
            ],
            "Curricular units 1st sem (approved)": row[
                "Curricular units 1st sem (approved)"
            ],
            "Curricular units 1st sem (grade)": row[
                "Curricular units 1st sem (grade)"
            ],
            "Curricular units 1st sem (without evaluations)": row[
                "Curricular units 1st sem (without evaluations)"
            ]
        }

        students.append(student)

    return students
# =========================================================
# ATTENDANCE MANAGEMENT
# =========================================================

@app.post("/attendance")
def mark_attendance(data: AttendanceData):

    attendance_record = {
        "student_id": data.student_id,
        "date": data.date,
        "time": data.time,
        "status": data.status
    }

    attendance_collection.insert_one(attendance_record)

    return {
        "message": "Attendance marked successfully",
        "student_id": data.student_id,
        "date": data.date,
        "time": data.time,
        "status": data.status
    }


@app.get("/attendance/{student_id}")
def get_student_attendance(student_id: str):

    attendance_records = list(
        attendance_collection.find(
            {"student_id": student_id},
            {"_id": 0}
        )
    )

    return {
        "student_id": student_id,
        "count": len(attendance_records),
        "attendance": attendance_records
    }

@app.delete("/attendance/cleanup")
def cleanup_attendance():

    result = attendance_collection.delete_many({})

    return {
        "message": "Attendance cleanup completed",
        "attendance_records_removed": result.deleted_count
    }
# =========================================================
# AI DROPOUT PREDICTION
# =========================================================
# =========================================================
# STUDENT MODEL DATASET
# =========================================================

DATASET_PATH = (
    Path(__file__).resolve().parent
    / "models"
    / "student_model_data.csv"
)

student_model_data = pd.read_csv(DATASET_PATH)

print(
    f"Student model dataset loaded: "
    f"{len(student_model_data)} records"
)
@app.post("/predict")
def predict_dropout(data: StudentData):

    student_record = student_model_data[
        student_model_data["student_id"] == data.student_id
    ]

    if student_record.empty:
        raise HTTPException(
            status_code=404,
            detail=f"Student ID {data.student_id} not found in model dataset"
        )

    student_record = student_record.iloc[0]

    input_data = {
        "Course": int(student_record["Course"]),
        "Previous qualification": int(
            student_record["Previous qualification"]
        ),
        "Previous qualification (grade)": float(
            student_record["Previous qualification (grade)"]
        ),
        "Admission grade": float(
            student_record["Admission grade"]
        ),
        "Displaced": int(student_record["Displaced"]),
        "Debtor": int(student_record["Debtor"]),
        "Tuition fees up to date": int(
            student_record["Tuition fees up to date"]
        ),
        "Scholarship holder": int(
            student_record["Scholarship holder"]
        ),
        "Age at enrollment": int(
            student_record["Age at enrollment"]
        ),
        "International": int(student_record["International"]),
        "Curricular units 1st sem (enrolled)": int(
            student_record[
                "Curricular units 1st sem (enrolled)"
            ]
        ),
        "Curricular units 1st sem (evaluations)": int(
            student_record[
                "Curricular units 1st sem (evaluations)"
            ]
        ),
        "Curricular units 1st sem (approved)": int(
            student_record[
                "Curricular units 1st sem (approved)"
            ]
        ),
        "Curricular units 1st sem (grade)": float(
            student_record[
                "Curricular units 1st sem (grade)"
            ]
        ),
        "Curricular units 1st sem (without evaluations)": int(
            student_record[
                "Curricular units 1st sem (without evaluations)"
            ]
        )
    }

    prediction_result = predict_student(input_data)

    prediction_record = {
        "student_id": data.student_id,
        "student_data": input_data,
        "prediction": prediction_result
    }

    predictions_collection.insert_one(prediction_record)

    return prediction_result

@app.get("/predictions")
def get_all_predictions():

    predictions = list(
        predictions_collection.find(
            {},
            {"_id": 0}
        )
    )

    valid_predictions = []

    for record in predictions:
        prediction = record.get("prediction")

        # Ignore records with invalid prediction structure
        if not isinstance(prediction, dict):
            continue

        probabilities = [
            prediction.get("dropout_probability"),
            prediction.get("enrolled_probability"),
            prediction.get("graduate_probability")
        ]

        # Ignore incomplete records
        if any(value is None for value in probabilities):
            continue

        # Ignore NaN or infinity values
        if not all(
            isinstance(value, (int, float))
            and value == value
            and abs(value) != float("inf")
            for value in probabilities
        ):
            continue

        valid_predictions.append(record)

    return {
        "count": len(valid_predictions),
        "predictions": valid_predictions
    }

@app.get("/predictions/{student_id}")
def get_student_predictions(student_id: str):

    predictions = list(
        predictions_collection.find(
            {"student_id": student_id},
            {"_id": 0}
        )
    )

    return {
        "student_id": student_id,
        "count": len(predictions),
        "predictions": predictions
    }

@app.delete("/predictions/cleanup")
def cleanup_predictions():

    result = predictions_collection.delete_many({})

    return {
        "message": "Prediction cleanup completed",
        "prediction_records_removed": result.deleted_count
    }

@app.get("/student/{student_id}/summary")
def get_student_summary(student_id: str):

    student = students_collection.find_one(
        {"student_id": student_id},
        {"_id": 0}
    )

    if student is None:
        df_match = student_model_data[student_model_data["student_id"] == student_id]
        if not df_match.empty:
            row = df_match.iloc[0]
            student = {
                "student_id": student_id,
                "name": f"Student {student_id}",
                "department": f"Course {row['Course']}",
                "year": 1,
                "admission_grade": float(row["Admission grade"]),
                "age": int(row["Age at enrollment"])
            }
        else:
            return {
                "message": "Student not found",
                "student_id": student_id
            }

    attendance_records = list(
        attendance_collection.find(
            {"student_id": student_id},
            {"_id": 0}
        )
    )

    total_classes = len(attendance_records)

    present_classes = sum(
        1
        for record in attendance_records
        if record.get("status", "").lower() == "present"
    )

    attendance_percentage = (
        (present_classes / total_classes) * 100
        if total_classes > 0
        else 0
    )

    latest_prediction = predictions_collection.find_one(
        {"student_id": student_id},
        {"_id": 0},
        sort=[("_id", -1)]
    )

    # ADD THE RISK-LEVEL CODE HERE
    risk_level = "Unknown"

    if latest_prediction is not None:
        dropout_probability = latest_prediction["prediction"].get(
            "dropout_probability",
            0
        )

        if dropout_probability < 0.30:
            risk_level = "Low"
        elif dropout_probability <= 0.60:
            risk_level = "Medium"
        else:
            risk_level = "High"

    gate_present = any(
        r.get("source") == "RC522_GATE" and r.get("status", "").lower() == "present"
        for r in attendance_records
    )
    left_campus = any(
        r.get("source") == "RC522_GATE" and "left" in r.get("status", "").lower()
        for r in attendance_records
    )
    classroom_present = any(
        "esp32" in str(r.get("source", "")).lower() or "room" in str(r.get("source", "")).lower()
        for r in attendance_records
    )

    return {
        "student": student,
        "attendance": {
            "total_classes": total_classes,
            "present_classes": present_classes,
            "attendance_percentage": round(attendance_percentage, 2),
            "gate_present": gate_present,
            "left_campus": left_campus,
            "classroom_present": classroom_present
        },
        "latest_prediction": latest_prediction,
        "risk_level": risk_level
    }

# =========================================================
# DASHBOARD STATISTICS
# =========================================================

@app.get("/dashboard/stats")
def get_dashboard_stats():

    total_students = len(student_model_data)

    mongo_attendance_count = attendance_collection.count_documents({})
    base_evaluations = int(student_model_data["Curricular units 1st sem (evaluations)"].sum()) if "Curricular units 1st sem (evaluations)" in student_model_data.columns else 35000
    total_attendance_records = base_evaluations + mongo_attendance_count

    total_predictions = predictions_collection.count_documents({})

    risk_summary = {
        "low": 0,
        "medium": 0,
        "high": 0
    }

    predictions = list(
        predictions_collection.find({}, {"_id": 0})
    )

    for prediction in predictions:
        dropout_probability = prediction.get(
            "dropout_probability",
            0
        )

        if dropout_probability >= 0.7:
            risk_summary["high"] += 1
        elif dropout_probability >= 0.4:
            risk_summary["medium"] += 1
        else:
            risk_summary["low"] += 1

    return {
        "total_students": total_students,
        "total_attendance_records": total_attendance_records,
        "total_predictions": total_predictions,
        "risk_summary": risk_summary
    }

@app.delete("/students/cleanup")
def cleanup_students():

    # Remove test records
    test_result = students_collection.delete_many(
        {"test": {"$exists": True}}
    )

    # Find all student IDs
    student_ids = students_collection.distinct("student_id")

    duplicates_removed = 0

    for student_id in student_ids:

        records = list(
            students_collection.find(
                {"student_id": student_id},
                {"_id": 1}
            ).sort("_id", 1)
        )

        # Keep the first record and delete the rest
        if len(records) > 1:

            ids_to_delete = [
                record["_id"]
                for record in records[1:]
            ]

            result = students_collection.delete_many(
                {"_id": {"$in": ids_to_delete}}
            )

            duplicates_removed += result.deleted_count

    return {
        "message": "Student cleanup completed",
        "test_records_removed": test_result.deleted_count,
        "duplicate_records_removed": duplicates_removed
    }

# =========================================================
# HARDWARE AND IOT GATEWAY INTEGRATION
# =========================================================

@app.post("/events/hardware")
def ingest_hardware_event(event: HardwareEvent):
    resolved_id = resolve_student_id(event.student_id)
    now_dt = datetime.now()
    event_time = event.timestamp or now_dt.strftime("%Y-%m-%d %H:%M:%S")
    date_str = now_dt.strftime("%Y-%m-%d")
    time_str = now_dt.strftime("%H:%M:%S")

    if is_duplicate_event(resolved_id, event.event_type):
        return {
            "status": "ignored",
            "reason": "duplicate_tap_debounced",
            "student_id": resolved_id,
            "event_type": event.event_type
        }

    meta = event.metadata or {}
    record_status = "recorded"

    if event.event_type == "gate_entry":
        attendance_record = {
            "student_id": resolved_id,
            "date": date_str,
            "time": time_str,
            "status": "Present",
            "device_id": event.device_id,
            "source": "RC522_GATE"
        }
        attendance_collection.insert_one(attendance_record)
    elif event.event_type == "gate_exit":
        attendance_record = {
            "student_id": resolved_id,
            "date": date_str,
            "time": time_str,
            "status": "Left Campus",
            "device_id": event.device_id,
            "source": "RC522_GATE"
        }
        attendance_collection.insert_one(attendance_record)
        
        # Requirement 5: Between school hours, if student leaves school, alert SMS sent
        student_name = "Rahul Sharma" if resolved_id == "STU0001" else ("Priya Patel" if resolved_id == "STU0002" else resolved_id)
        exit_sms = f"⚠️ EduTrackAI Alert: {student_name} ({resolved_id}) has LEFT school campus early at {time_str} during school hours!"
        log_sms_alert(phone=DEFAULT_PARENT_PHONE, message=exit_sms, alert_type="EARLY_EXIT_ALERT")
    elif event.event_type == "classroom_presence":
        rssi = meta.get("rssi", -65)
        if rssi < DEFAULT_RSSI_THRESHOLD:
            return {
                "status": "filtered",
                "reason": "weak_rssi_out_of_classroom",
                "student_id": resolved_id,
                "rssi": rssi,
                "threshold": DEFAULT_RSSI_THRESHOLD
            }
        ble_record = {
            "student_id": resolved_id,
            "classroom": event.device_id,
            "rssi": rssi,
            "timestamp": event_time,
            "status": "in_class"
        }
        ble_collection.insert_one(ble_record)

    raw_event = {
        "timestamp": event_time,
        "student_id": resolved_id,
        "raw_identifier": event.student_id,
        "event_type": event.event_type,
        "device_id": event.device_id,
        "metadata": meta
    }
    log_hardware_event(raw_event)

    return {
        "status": record_status,
        "student_id": resolved_id,
        "event_type": event.event_type,
        "device_id": event.device_id,
        "timestamp": event_time
    }

@app.get("/period/check")
@app.post("/period/check")
@app.get("/attendance-check/period")
def run_period_attendance_check(period: int = 1):
    now_dt = datetime.now()
    date_str = now_dt.strftime("%Y-%m-%d")
    time_str = now_dt.strftime("%H:%M:%S")

    # 1. Find the latest gate status for each student today
    all_today_gate = list(attendance_collection.find({
        "date": date_str,
        "source": "RC522_GATE"
    }))
    # Sort chronologically by time
    all_today_gate.sort(key=lambda x: x.get("time", ""))
    
    student_latest_status = {}
    for r in all_today_gate:
        student_latest_status[r["student_id"]] = r.get("status")
        
    # Present on campus = latest gate record is 'Present'
    on_campus_students = [
        stu_id for stu_id, status in student_latest_status.items()
        if status == "Present"
    ]
    
    results = []
    for stu_id in on_campus_students:
        student_name = "Rahul Sharma" if stu_id == "STU0001" else ("Priya Patel" if stu_id == "STU0002" else stu_id)
        # Check if student was detected in classroom via BLE
        ble_found = ble_collection.find_one({
            "student_id": stu_id,
            "status": "in_class"
        })
        
        if ble_found:
            results.append({
                "student_id": stu_id,
                "name": student_name,
                "status": "IN_CLASS",
                "classroom": ble_found.get("classroom", "CLASSROOM_101"),
                "alert_sent": False
            })
        else:
            # Requirement 3 & 4: BUNKING DETECTED!
            bunk_msg = f"🚨 EduTrackAI Alert: {student_name} ({stu_id}) is BUNKING! Student entered school gate but is ABSENT in Classroom for Period {period}."
            log_sms_alert(phone=DEFAULT_PARENT_PHONE, message=bunk_msg, alert_type="BUNKING_ALERT")
            results.append({
                "student_id": stu_id,
                "name": student_name,
                "status": "BUNKING",
                "alert_sent": True,
                "sms_message": bunk_msg
            })
            
    return {
        "period": period,
        "check_time": time_str,
        "date": date_str,
        "total_on_campus": len(on_campus_students),
        "results": results
    }

@app.get("/download/edutrack_gate.py")
def download_gate_script():
    gate_file = Path(r"D:\EduTrackAI\edutrack_gate.py")
    if gate_file.exists():
        with open(gate_file, "r", encoding="utf-8") as f:
            return PlainTextResponse(f.read())
    return PlainTextResponse("# File not found", status_code=404)

@app.get("/events/hardware")
def get_recent_hardware_events(limit: int = 50):
    return {
        "count": len(get_hardware_events(limit)),
        "events": get_hardware_events(limit)
    }

@app.post("/alerts/sms")
def send_sms_alert(request: SMSAlertRequest):
    record = log_sms_alert(request.phone, request.message, request.alert_type)
    return {
        "status": "dispatched",
        "alert": record
    }

@app.get("/alerts/sms")
def get_recent_sms_alerts(limit: int = 50):
    logs = get_sms_logs(limit)
    return {
        "count": len(logs),
        "alerts": logs
    }

@app.get("/hardware/status")
def get_hardware_status():
    events = get_hardware_events(limit=500)
    sms_logs = get_sms_logs(limit=500)
    return {
        "gateway_status": "ONLINE",
        "mode": "Simulation and Local Ingestion",
        "sensors": {
            "rc522_rfid": {"status": "ACTIVE", "protocol": "SPI / Emulated", "pinout": "MOSI/MISO/SCK/CE0/RST"},
            "esp32_ble": {"status": "ACTIVE", "protocol": "BLE Beacon / Proximity", "rssi_filter": f"> {DEFAULT_RSSI_THRESHOLD} dBm"},
            "sim800l_gsm": {"status": "ACTIVE", "protocol": "UART AT Commands", "baudrate": 9600}
        },
        "registered_rfid_cards": len(RFID_CARD_MAP),
        "total_hardware_events": len(events),
        "total_sms_dispatched": len(sms_logs)
    }


# =========================================================
# COMPOSITE ATTENDANCE & ML RISK EVALUATION
# =========================================================

@app.get("/student/{student_id}/risk-assessment")
def get_student_risk_assessment(student_id: str):
    summary = get_student_summary(student_id)
    if "attendance" not in summary:
        raise HTTPException(status_code=404, detail="Student not found")

    evaluation = evaluate_student_risk_and_alerts(
        student_id=student_id,
        attendance_data=summary["attendance"],
        prediction_data=summary.get("latest_prediction")
    )
    return evaluation

@app.post("/student/{student_id}/evaluate-and-alert")
def evaluate_and_dispatch_alert(student_id: str, phone: Optional[str] = "+919876543210"):
    summary = get_student_summary(student_id)
    if "attendance" not in summary:
        raise HTTPException(status_code=404, detail="Student not found")

    evaluation = evaluate_student_risk_and_alerts(
        student_id=student_id,
        attendance_data=summary["attendance"],
        prediction_data=summary.get("latest_prediction"),
        guardian_phone=phone or "+919876543210"
    )

    rec = evaluation["alert_recommendation"]
    dispatched_alert = None
    if rec["trigger_sms"] and rec["suggested_message"]:
        dispatched_alert = log_sms_alert(
            phone=rec["recipient_phone"],
            message=rec["suggested_message"],
            alert_type=rec["alert_type"]
        )

    return {
        "evaluation": evaluation,
        "sms_dispatched": dispatched_alert is not None,
        "dispatched_alert": dispatched_alert
    }
