/*
 * EduTrackAI - ESP32 Classroom BLE Scanner & Gateway
 * 
 * Hardware: ESP32 Development Board (NodeMCU / DevKit v1)
 * Purpose: Scans for student BLE tags (HM-10 / iBeacon / BLE Advertisements)
 *          Filters by RSSI threshold (-75 dBm)
 *          Transmits timestamped classroom presence to FastAPI Backend
 * 
 * Built-in Libraries Used (No extra downloads needed):
 *   - WiFi.h
 *   - HTTPClient.h
 *   - BLEDevice.h
 *   - BLEScan.h
 *   - BLEAdvertisedDevice.h
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <BLEDevice.h>
#include <BLEScan.h>
#include <BLEAdvertisedDevice.h>

// ==========================================
// CONFIGURATION: WI-FI & BACKEND
// ==========================================
const char* WIFI_SSID     = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// Target laptop backend API endpoint
const char* BACKEND_URL   = "http://10.190.7.49:8000/events/hardware";

// Classroom Device Identifier
const char* CLASSROOM_ID  = "ESP32_ROOM_101";

// RSSI Filter: Signals weaker than -75 dBm are considered outside the room
const int   RSSI_THRESHOLD = -75;

// Scan duration in seconds
const int   SCAN_TIME_SECONDS = 3;

// Minimum seconds between reports for the SAME student tag (debouncing)
const unsigned long REPORT_INTERVAL_MS = 25000; // 25 seconds

// Onboard LED pin (GPIO 2 on most ESP32 boards)
#define LED_PIN 2

// ==========================================
// STUDENT IDENTIFIER RESOLUTION
// ==========================================
struct TagCache {
  String studentId;
  unsigned long lastReported;
};

#define MAX_TAGS 20
TagCache reportedTags[MAX_TAGS];
int tagCount = 0;

BLEScan* pBLEScan;

void sendPresenceToBackend(String studentId, int rssi);
bool isDebounced(String studentId);

// ==========================================
// BLE ADVERTISED DEVICE CALLBACK
// ==========================================
class MyAdvertisedDeviceCallbacks : public BLEAdvertisedDeviceCallbacks {
  void onResult(BLEAdvertisedDevice advertisedDevice) {
    int rssi = advertisedDevice.getRSSI();
    String devName = "";
    if (advertisedDevice.haveName()) {
      devName = advertisedDevice.getName().c_str();
    }
    String macAddr = advertisedDevice.getAddress().toString().c_str();

    // Check if device matches EduTrack criteria
    String studentId = "";

    // 1. If device name contains "STU" or "EDU"
    if (devName.indexOf("STU") >= 0 || devName.indexOf("EDU") >= 0) {
      studentId = devName;
    }
    // 2. Default HM-10 factory name is "HMSoft"
    else if (devName.equalsIgnoreCase("HMSoft") || devName.indexOf("HM") >= 0) {
      studentId = "STU0001"; // Map default HM-10 tag to STU0001 for demonstration
    }
    // 3. Known test tag MAC matching
    else if (macAddr.equalsIgnoreCase("04:5A:3B:C2:11") || macAddr.indexOf("HM-10") >= 0) {
      studentId = "STU0001";
    }

    if (studentId.length() > 0) {
      Serial.printf("[BLE DETECT] Name: '%s' | MAC: %s | RSSI: %d dBm\n", 
                    devName.c_str(), macAddr.c_str(), rssi);

      if (rssi >= RSSI_THRESHOLD) {
        if (!isDebounced(studentId)) {
          Serial.printf("[CLASSROOM] Valid presence for %s. Reporting to backend...\n", studentId.c_str());
          sendPresenceToBackend(studentId, rssi);
        } else {
          Serial.printf("[DEBOUNCE] %s recently reported. Skipping duplicate.\n", studentId.c_str());
        }
      } else {
        Serial.printf("[FILTERED] Weak signal (%d dBm below threshold). Student outside door.\n", rssi);
      }
    }
  }
};

// ==========================================
// DEBOUNCE CACHE
// ==========================================
bool isDebounced(String studentId) {
  unsigned long now = millis();
  for (int i = 0; i < tagCount; i++) {
    if (reportedTags[i].studentId == studentId) {
      if (now - reportedTags[i].lastReported < REPORT_INTERVAL_MS) {
        return true;
      }
      reportedTags[i].lastReported = now;
      return false;
    }
  }
  if (tagCount < MAX_TAGS) {
    reportedTags[tagCount].studentId = studentId;
    reportedTags[tagCount].lastReported = now;
    tagCount++;
  }
  return false;
}

// ==========================================
// HTTP TRANSMISSION TO FASTAPI BACKEND
// ==========================================
void sendPresenceToBackend(String studentId, int rssi) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[ERROR] Cannot send HTTP: Wi-Fi disconnected!");
    return;
  }

  digitalWrite(LED_PIN, HIGH);

  HTTPClient http;
  http.begin(BACKEND_URL);
  http.addHeader("Content-Type", "application/json");

  String jsonPayload = "{";
  jsonPayload += "\"student_id\":\"" + studentId + "\",";
  jsonPayload += "\"event_type\":\"classroom_presence\",";
  jsonPayload += "\"device_id\":\"" + String(CLASSROOM_ID) + "\",";
  jsonPayload += "\"metadata\":{\"rssi\":" + String(rssi) + "}";
  jsonPayload += "}";

  Serial.println("[HTTP POST] Sending payload: " + jsonPayload);
  int httpResponseCode = http.POST(jsonPayload);

  if (httpResponseCode > 0) {
    String response = http.getString();
    Serial.printf("[HTTP SUCCESS] Code %d: %s\n", httpResponseCode, response.c_str());
  } else {
    Serial.printf("[HTTP ERROR] Failed, error code: %s\n", http.errorToString(httpResponseCode).c_str());
  }

  http.end();
  digitalWrite(LED_PIN, LOW);
}

// ==========================================
// SETUP
// ==========================================
void setup() {
  Serial.begin(115200);
  delay(1000);
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);

  Serial.println("\n==============================================");
  Serial.println("  EduTrackAI - ESP32 Classroom BLE Gateway    ");
  Serial.println("==============================================");

  Serial.printf("[WIFI] Connecting to '%s'...\n", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 25) {
    delay(500);
    Serial.print(".");
    attempts++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\n[WIFI] Connected successfully!");
    Serial.print("[WIFI] ESP32 IP Address: ");
    Serial.println(WiFi.localIP());
    Serial.printf("[WIFI] Backend Target: %s\n", BACKEND_URL);
  } else {
    Serial.println("\n[WIFI WARNING] Could not connect to Wi-Fi. Will retry during scan loop.");
  }

  Serial.println("[BLE] Initializing BLE Scanner...");
  BLEDevice::init("");
  pBLEScan = BLEDevice::getScan();
  pBLEScan->setAdvertisedDeviceCallbacks(new MyAdvertisedDeviceCallbacks());
  pBLEScan->setActiveScan(true);
  pBLEScan->setInterval(100);
  pBLEScan->setWindow(99);

  Serial.println("[SYSTEM READY] Starting classroom surveillance...");
}

// ==========================================
// MAIN LOOP
// ==========================================
void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[WIFI] Connection lost. Reconnecting...");
    WiFi.reconnect();
  }

  Serial.printf("\n[BLE SCAN] Scanning for %d seconds...\n", SCAN_TIME_SECONDS);
  BLEScanResults* foundDevices = pBLEScan->start(SCAN_TIME_SECONDS, false);
  Serial.printf("[BLE SCAN] Scan complete. Found %d devices.\n", foundDevices->getCount());
  pBLEScan->clearResults();

  delay(2000);
}
