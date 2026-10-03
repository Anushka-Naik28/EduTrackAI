from typing import Optional
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from pydantic import BaseModel
import pandas as pd
from pathlib import Path
from fastapi import HTTPException
from services.saint_model import predict_student

from database.mongodb import (
    students_collection,
    attendance_collection,
    predictions_collection
)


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

    return {
        "student": student,
        "attendance": {
            "total_classes": total_classes,
            "present_classes": present_classes,
            "attendance_percentage": round(attendance_percentage, 2)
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