import os
import json
import uuid
import copy
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")

class LocalCursor:
    def __init__(self, items, projection=None):
        self.items = items
        self.projection = projection or {}

    def sort(self, key_or_list, direction=1):
        if isinstance(key_or_list, list):
            key, direction = key_or_list[0]
        else:
            key = key_or_list
        reverse = (direction == -1)
        self.items.sort(key=lambda x: str(x.get(key, "")), reverse=reverse)
        return self

    def __iter__(self):
        for item in self.items:
            doc = copy.deepcopy(item)
            if self.projection.get("_id") == 0:
                doc.pop("_id", None)
            yield doc

    def __len__(self):
        return len(self.items)

class LocalDeleteResult:
    def __init__(self, count):
        self.deleted_count = count

class LocalInsertResult:
    def __init__(self, doc_id):
        self.inserted_id = doc_id

class LocalCollection:
    def __init__(self, name, storage_dir):
        self.name = name
        self.file_path = storage_dir / f"{name}.json"
        self._load()

    def _load(self):
        if self.file_path.exists():
            try:
                with open(self.file_path, "r", encoding="utf-8") as f:
                    self.data = json.load(f)
            except Exception:
                self.data = []
        else:
            self.data = []

    def _save(self):
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, default=str)

    def _matches(self, doc, query):
        if not query:
            return True
        for k, v in query.items():
            if k == "_id" and isinstance(v, dict) and "" in v:
                if doc.get("_id") not in v[""]:
                    return False
            elif isinstance(v, dict) and "" in v:
                if (k in doc) != v[""]:
                    return False
            else:
                if str(doc.get(k, "")) != str(v):
                    return False
        return True

    def insert_one(self, doc):
        record = copy.deepcopy(doc)
        if "_id" not in record:
            record["_id"] = str(uuid.uuid4())
        self.data.append(record)
        self._save()
        return LocalInsertResult(record["_id"])

    def find(self, query=None, projection=None):
        query = query or {}
        matched = [d for d in self.data if self._matches(d, query)]
        return LocalCursor(matched, projection)

    def find_one(self, query=None, projection=None, sort=None):
        cursor = self.find(query, projection)
        if sort:
            cursor.sort(sort)
        items = list(cursor)
        return items[0] if items else None

    def count_documents(self, query=None):
        return len(list(self.find(query)))

    def delete_many(self, query=None):
        query = query or {}
        initial_len = len(self.data)
        self.data = [d for d in self.data if not self._matches(d, query)]
        deleted = initial_len - len(self.data)
        if deleted > 0:
            self._save()
        return LocalDeleteResult(deleted)

    def distinct(self, field):
        values = set()
        for d in self.data:
            if field in d:
                values.add(d[field])
        return list(values)

# Initialize storage (Cloud MongoDB with seamless Local Offline Fallback)
use_local = False
try:
    if not MONGODB_URI:
        raise ValueError("MONGODB_URI not found in environment.")
    from pymongo import MongoClient
    client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=2500)
    client.admin.command("ping")
    db = client["EduTrackAI"]
    students_collection = db["students"]
    attendance_collection = db["attendance"]
    predictions_collection = db["predictions"]
    ble_collection = db["ble_data"]
    print("Connected to Cloud MongoDB successfully!")
except Exception as e:
    use_local = True
    storage_dir = Path(__file__).resolve().parent / "local_data"
    print(f"[*] Cloud MongoDB offline ({e}).")
    print(f"[*] Activated Offline Local Database Engine at: {storage_dir}")
    students_collection = LocalCollection("students", storage_dir)
    attendance_collection = LocalCollection("attendance", storage_dir)
    predictions_collection = LocalCollection("predictions", storage_dir)
    ble_collection = LocalCollection("ble_data", storage_dir)
