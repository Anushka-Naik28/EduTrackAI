import os

from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")

client = MongoClient(MONGODB_URI)

db = client["EduTrackAI"]

students_collection = db["students"]
attendance_collection = db["attendance"]
predictions_collection = db["predictions"]
ble_collection = db["ble_data"]

print("MongoDB connection configured successfully!")