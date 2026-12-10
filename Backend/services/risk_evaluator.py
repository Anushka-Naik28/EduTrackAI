from typing import Dict, Any, Optional
from datetime import datetime

# Attendance threshold below which student is flagged
MIN_ATTENDANCE_PERCENTAGE = 75.0
CRITICAL_DROPOUT_PROBABILITY = 0.60


def evaluate_student_risk_and_alerts(
    student_id: str,
    attendance_data: Dict[str, Any],
    prediction_data: Optional[Dict[str, Any]],
    guardian_phone: str = "+919876543210"
) -> Dict[str, Any]:
    """
    Combines real-time RFID/BLE attendance metrics with the SAINT dropout prediction
    to determine actionable intervention triggers and automatic SMS alerts.
    """
    total_classes = attendance_data.get("total_classes", 0)
    present_classes = attendance_data.get("present_classes", 0)
    attendance_pct = attendance_data.get("attendance_percentage", 0.0)

    dropout_prob = 0.0
    saint_risk = "Low"
    if prediction_data and isinstance(prediction_data.get("prediction"), dict):
        pred_dict = prediction_data["prediction"]
        dropout_prob = pred_dict.get("dropout_probability", 0.0)
        if dropout_prob >= 0.60:
            saint_risk = "High"
        elif dropout_prob >= 0.35:
            saint_risk = "Medium"

    # Dynamic composite risk calculation
    # Attendance carries 40% weight in immediate operational risk; SAINT carries 60%
    attendance_deficit_score = max(0.0, (100.0 - attendance_pct) / 100.0)
    composite_risk_score = (dropout_prob * 0.60) + (attendance_deficit_score * 0.40)

    if composite_risk_score >= 0.55:
        composite_risk_level = "High"
    elif composite_risk_score >= 0.30:
        composite_risk_level = "Medium"
    else:
        composite_risk_level = "Low"

    # Determine alert triggers (including Gate vs Classroom Bunking Discrepancy)
    alert_needed = False
    alert_type = None
    alert_message = None

    gate_present = attendance_data.get("gate_present", False)
    classroom_present = attendance_data.get("classroom_present", False)
    left_campus = attendance_data.get("left_campus", False)

    if left_campus:
        alert_needed = True
        alert_type = "UNAUTHORIZED_CAMPUS_DEPARTURE"
        alert_message = (
            f"🚨 EduTrack Priority Alert: Student {student_id} was recorded leaving campus "
            f"via Main Gate. Early departure flagged."
        )
    elif gate_present and not classroom_present:
        alert_needed = True
        alert_type = "BUNKING_DISCREPANCY"
        alert_message = (
            f"🚨 EduTrack Alert: Discrepancy detected for {student_id}. "
            f"Student checked in at Main Gate, but is ABSENT from Classroom (BLE beacon not detected). "
            f"Classroom bunking suspected."
        )
    elif total_classes >= 2 and attendance_pct < MIN_ATTENDANCE_PERCENTAGE:
        alert_needed = True
        alert_type = "ATTENDANCE_DEFICIT"
        alert_message = (
            f"EduTrack Alert: Student {student_id} attendance is currently {attendance_pct:.1f}% "
            f"(below {MIN_ATTENDANCE_PERCENTAGE}% requirement). Regular presence required."
        )
    elif composite_risk_level == "High":
        alert_needed = True
        alert_type = "HIGH_DROPOUT_RISK"
        alert_message = (
            f"EduTrack Alert: Student {student_id} has been flagged for High Academic Risk "
            f"(Dropout probability: {dropout_prob*100:.1f}%, Attendance: {attendance_pct:.1f}%). "
            f"Parent-teacher counseling advised."
        )

    return {
        "student_id": student_id,
        "evaluation_timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "attendance_metrics": {
            "total_classes": total_classes,
            "present_classes": present_classes,
            "attendance_percentage": attendance_pct,
            "is_below_threshold": attendance_pct < MIN_ATTENDANCE_PERCENTAGE and total_classes > 0
        },
        "academic_prediction": {
            "saint_risk_level": saint_risk,
            "dropout_probability": round(dropout_prob, 4)
        },
        "composite_risk": {
            "risk_score": round(composite_risk_score, 4),
            "risk_level": composite_risk_level
        },
        "alert_recommendation": {
            "trigger_sms": alert_needed,
            "alert_type": alert_type,
            "suggested_message": alert_message,
            "recipient_phone": guardian_phone
        }
    }