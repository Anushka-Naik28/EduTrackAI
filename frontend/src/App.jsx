import { useEffect, useState } from 'react'
import './App.css'

function App() {
  const [stats, setStats] = useState({
    total_students: 0,
    total_attendance_records: 0,
    total_predictions: 0,
    risk_summary: {
      low: 0,
      medium: 0,
      high: 0,
    },
  })
  const [students, setStudents] = useState([])
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedStudent, setSelectedStudent] = useState(null)
  const [predictionStudentId, setPredictionStudentId] = useState("STU0001")
  const [isLoggedIn, setIsLoggedIn] = useState(false)
  const [activePage, setActivePage] = useState('dashboard')
  const [darkMode, setDarkMode] = useState(false)
  const [userRole, setUserRole] = useState('')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [predictionStudent, setPredictionStudent] = useState(null)
  const [predictionError, setPredictionError] = useState('')
  const [reports, setReports] = useState([])
  const [reportSearch, setReportSearch] = useState('')
  const [aiModel, setAiModel] = useState('SAINT Deep Learning Model')
  const [riskThreshold, setRiskThreshold] = useState(70)
  const [notificationsEnabled, setNotificationsEnabled] = useState(true)
  const [autoSync, setAutoSync] = useState(true)
  const [settingsSavedMessage, setSettingsSavedMessage] = useState('')
  const [attendanceMessage, setAttendanceMessage] = useState('')
  const [hardwareStatus, setHardwareStatus] = useState(null)
  const [recentEvents, setRecentEvents] = useState([])

  const handleMarkAttendance = async (studentId, status = 'Present') => {
    try {
      const today = new Date()
      const dateStr = today.toISOString().split('T')[0]
      const timeStr = today.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })

      const response = await fetch('http://127.0.0.1:8000/attendance', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          student_id: studentId,
          date: dateStr,
          time: timeStr,
          status: status
        })
      })

      if (response.ok) {
        setAttendanceMessage(`Attendance (${status}) marked for ${studentId}!`)
        setTimeout(() => setAttendanceMessage(''), 3500)

        fetch('http://127.0.0.1:8000/dashboard/stats')
          .then((res) => res.json())
          .then((data) => setStats(data))
          .catch((err) => console.error('Stats update error:', err))
      }
    } catch (error) {
      console.error('Mark attendance error:', error)
    }
  }
  useEffect(() => {

    fetch('http://127.0.0.1:8000/dashboard/stats')
      .then((response) => response.json())
      .then((data) => setStats(data))
      .catch((error) => console.error('Backend connection error:', error))

    fetch('http://127.0.0.1:8000/students')
      .then((response) => response.json())
      .then((data) => {
        const list = Array.isArray(data) ? data : data.students || []
        setStudents(list)
        if (list.length > 0) {
          const match = list.find((s) => s.student_id === 'STU0001') || list[0]
          setPredictionStudent(match)
        }
      })
      .catch((error) => console.error('Students fetch error:', error))
    fetch('http://127.0.0.1:8000/predictions')
      .then((response) => response.json())
      .then((data) => {
        setReports(data.predictions || [])
      })
      .catch((error) => {
        console.error('Reports fetch error:', error)
      })

    const loadHardware = () => {
      fetch('http://127.0.0.1:8000/hardware/status')
        .then((res) => res.json())
        .then((data) => setHardwareStatus(data))
        .catch(() => {})

      fetch('http://127.0.0.1:8000/events/hardware?limit=8')
        .then((res) => res.json())
        .then((data) => setRecentEvents(data.events || []))
        .catch(() => {})
    }

    loadHardware()
    const timer = setInterval(loadHardware, 4000)
    return () => clearInterval(timer)
  }, [])
  const handleLogin = () => {
    if (
      username === 'admin' &&
      password === 'admin123' &&
      userRole === 'admin'
    ) {
      setIsLoggedIn(true)
      setActivePage('dashboard')
    } else if (
      username === 'faculty' &&
      password === 'faculty123' &&
      userRole === 'faculty'
    ) {
      setIsLoggedIn(true)
      setActivePage('dashboard')
    } else {
      alert('Invalid username, password, or role')
    }
  }
  const [predictionResult, setPredictionResult] = useState(null);
  const handlePrediction = async () => {
    let target = predictionStudent
    if (!target && predictionStudentId && students.length > 0) {
      target = students.find((s) => s.student_id.toUpperCase() === predictionStudentId.trim().toUpperCase())
      if (target) {
        setPredictionStudent(target)
      }
    }
    if (!target) {
      setPredictionError('Please select a student from the Students page first.')
      return
    }

    setPredictionError('')
    setPredictionResult(null)

    const studentData = {
      student_id: target.student_id,

      Course: Number(target.Course),

      Previous_qualification: Number(
        target['Previous qualification']
      ),

      Previous_qualification_grade: Number(
        target['Previous qualification (grade)']
      ),

      Admission_grade: Number(
        target['Admission grade']
      ),

      Displaced: Number(target.Displaced),

      Debtor: Number(target.Debtor),

      Tuition_fees_up_to_date: Number(
        target['Tuition fees up to date']
      ),

      Scholarship_holder: Number(
        target['Scholarship holder']
      ),

      Age_at_enrollment: Number(
        target['Age at enrollment']
      ),

      International: Number(target.International),

      Curricular_units_1st_sem_enrolled: Number(
        target['Curricular units 1st sem (enrolled)']
      ),

      Curricular_units_1st_sem_evaluations: Number(
        target['Curricular units 1st sem (evaluations)']
      ),

      Curricular_units_1st_sem_approved: Number(
        target['Curricular units 1st sem (approved)']
      ),

      Curricular_units_1st_sem_grade: Number(
        target['Curricular units 1st sem (grade)']
      ),

      Curricular_units_1st_sem_without_evaluations: Number(
        target['Curricular units 1st sem (without evaluations)']
      ),
    }

    console.log('Course being sent:', studentData.Course)

    try {
      const response = await fetch('http://127.0.0.1:8000/predict', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(studentData),
      })

      const responseData = await response.json()

      if (!response.ok) {
        console.error('Backend validation error:', responseData)
        throw new Error(
          responseData.detail
            ? JSON.stringify(responseData.detail)
            : 'Prediction request failed'
        )
      }

      setPredictionResult(responseData)
    } catch (error) {
      console.error('Prediction error:', error)
      setPredictionError(error.message)
    }
  }
  const riskLevel = predictionResult
    ? predictionResult.dropout_probability >= 0.7
      ? 'High Risk'
      : predictionResult.dropout_probability >= 0.4
        ? 'Medium Risk'
        : 'Low Risk'
    : null
  const filteredStudents = (students || []).filter((student) => {
    const search = searchTerm.toLowerCase()

    return (
      student.student_id.toLowerCase().includes(search) ||
      String(student.Course).toLowerCase().includes(search)
    )
  })
  const getRiskLevel = (dropoutProbability) => {
    if (dropoutProbability >= 0.7) {
      return 'High Risk'
    }

    if (dropoutProbability >= 0.4) {
      return 'Medium Risk'
    }

    return 'Low Risk'
  }
  const filteredReports = (reports || []).filter((report) => {
    const search = reportSearch.toLowerCase();

    return (
      String(report.student_id || "")
        .toLowerCase()
        .includes(search) ||
      String(report.course || "")
        .toLowerCase()
        .includes(search) ||
      String(report.prediction?.prediction || "")
        .toLowerCase()
        .includes(search)
    );
  });
  if (!isLoggedIn) {
    return (
      <div className={`login-page ${darkMode ? 'dark-mode' : ''}`}>
        <div className="login-card">
          <div className="login-logo">🎓</div>

          <div className="brand">
            <h1>
              EduTrack<span>AI</span>
            </h1>

            <p>
              AI-powered student academic-risk and dropout prediction
            </p>
          </div>

          <select
            value={userRole}
            onChange={(event) => setUserRole(event.target.value)}
          >
            <option value="">Select Role</option>
            <option value="admin">Admin</option>
            <option value="faculty">Faculty</option>
          </select>

          <input
            type="text"
            placeholder="Username"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
          />

          <input
            type="password"
            placeholder="Password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />

          <button onClick={handleLogin}>
            Login
          </button>

          <small>Demo login for project presentation</small>
        </div>
      </div>
    )
  }
  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          🎓 <span>EduTrack<span className="brand-blue">AI</span></span>
        </div>

        <nav>
          <a
            href="#dashboard"
            className={activePage === 'dashboard' ? 'active' : ''}
            onClick={() => setActivePage('dashboard')}
          >
            🏠 Dashboard
          </a>

          <a
            href="#students"
            className={activePage === 'students' ? 'active' : ''}
            onClick={() => setActivePage('students')}
          >
            👥 Students
          </a>

          <a
            href="#performance"
            className={activePage === 'performance' ? 'active' : ''}
            onClick={() => setActivePage('performance')}
          >
            📊 Performance
          </a>

          <a
            href="#risk"
            className={activePage === 'risk' ? 'active' : ''}
            onClick={() => setActivePage('risk')}
          >
            🛡️ Risk Prediction
          </a>
          <button
            className={`sidebar-link ${activePage === 'reports' ? 'active' : ''
              }`}
            onClick={() => setActivePage('reports')}
          >
            📄 Reports
          </button>

          <button
            className={`sidebar-link ${activePage === 'settings' ? 'active' : ''}`}
            onClick={() => setActivePage('settings')}
          >
            ⚙️ Settings
          </button>
        </nav>
        <button
          className="logout-btn"
          onClick={() => {
            setIsLoggedIn(false)
            setUserRole('')
            setUsername('')
            setPassword('')
            setActivePage('dashboard')
          }}

        >
          <span>🚪</span>
          <span>Logout</span>
        </button>
        <div className="sidebar-bottom">
          <div className="sidebar-decoration">🎓</div>
          <p>Better insights.<br />Brighter futures.</p>
        </div>
      </aside>

      <main className="content">
        {activePage === 'dashboard' && (
          <section className="home-page">
            {/* Top Dashboard Hero Banner */}
            <div className="dashboard-hero">
              <div className="hero-content">
                <span className="hero-badge">👋 AI-Powered Monitoring System</span>
                <h1>
                  EduTrack<span className="hero-highlight">AI</span>
                </h1>
                <p>
                  Identify student dropout risk early with deep-learning predictions,
                  comprehensive academic analytics, and actionable intervention insights.
                </p>
                <div className="hero-tags">
                  <span className="tag-pill">📈 Real-time Analytics</span>
                  <span className="tag-pill">🤖 SAINT Deep Learning</span>
                  <span className="tag-pill">🛡️ Early Risk Intervention</span>
                </div>
              </div>
              <div className="hero-actions">
                <button className="hero-btn primary" onClick={() => setActivePage('students')}>
                  👥 View Students
                </button>
                <button className="hero-btn secondary" onClick={() => setActivePage('risk')}>
                  🛡️ Run Prediction
                </button>
              </div>
            </div>

            {/* Metrics Overview Grid */}
            <div className="dashboard-metrics-grid">
              <div className="metric-card metric-indigo">
                <div className="metric-header">
                  <span className="metric-title">Total Students</span>
                  <span className="metric-icon-bg">👥</span>
                </div>
                <div className="metric-value">{stats.total_students ? stats.total_students.toLocaleString() : 0}</div>
                <div className="metric-subtext">Registered academic profiles</div>
              </div>

              <div className="metric-card metric-emerald">
                <div className="metric-header">
                  <span className="metric-title">Attendance Records</span>
                  <span className="metric-icon-bg">📊</span>
                </div>
                <div className="metric-value">{stats.total_attendance_records ? stats.total_attendance_records.toLocaleString() : 0}</div>
                <div className="metric-subtext">Collected attendance data points</div>
              </div>

              <div className="metric-card metric-amber">
                <div className="metric-header">
                  <span className="metric-title">Predictions Generated</span>
                  <span className="metric-icon-bg">🛡️</span>
                </div>
                <div className="metric-value">{stats.total_predictions ? stats.total_predictions.toLocaleString() : 0}</div>
                <div className="metric-subtext">AI risk reports produced</div>
              </div>

              <div className="metric-card metric-violet">
                <div className="metric-header">
                  <span className="metric-title">AI Prediction Engine</span>
                  <span className="metric-icon-bg">🤖</span>
                </div>
                <div className="metric-value">SAINT v2.4</div>
                <div className="metric-subtext">Neural Transformer Model</div>
              </div>
            </div>

            {/* Middle Row: System Overview + Quick Navigation */}
            <div className="dashboard-middle-grid">
              <div className="overview-panel">
                <div className="panel-header-row">
                  <h2>🎯 Platform Overview</h2>
                  <span className="status-pill active">System Active</span>
                </div>
                <p>
                  EduTrackAI analyzes student academic performance, attendance trends, and demographics to identify early signs of academic risk. Powered by the <strong>SAINT Deep Learning Model</strong>, it helps educators deliver timely support before dropouts occur.
                </p>

                <div className="workflow-steps">
                  <div className="step-item">
                    <span className="step-num">1</span>
                    <div>
                      <strong>Search Records</strong>
                      <p>Browse student profiles in the Students directory.</p>
                    </div>
                  </div>
                  <div className="step-item">
                    <span className="step-num">2</span>
                    <div>
                      <strong>Generate Risk Score</strong>
                      <p>Run AI prediction to evaluate dropout probability.</p>
                    </div>
                  </div>
                  <div className="step-item">
                    <span className="step-num">3</span>
                    <div>
                      <strong>Track Reports</strong>
                      <p>Review comprehensive risk logs and export reports.</p>
                    </div>
                  </div>
                </div>
              </div>

              <div className="quick-actions-panel">
                <h2>⚡ Quick Actions</h2>
                <div className="actions-list">
                  <div className="action-tile" onClick={() => setActivePage('students')}>
                    <div className="tile-icon">👥</div>
                    <div>
                      <strong>Student Directory</strong>
                      <p>View & search 4,400+ student profiles</p>
                    </div>
                    <span className="tile-arrow">➔</span>
                  </div>

                  <div className="action-tile" onClick={() => setActivePage('risk')}>
                    <div className="tile-icon">🛡️</div>
                    <div>
                      <strong>Risk Prediction</strong>
                      <p>Calculate dropout probability</p>
                    </div>
                    <span className="tile-arrow">➔</span>
                  </div>

                  <div className="action-tile" onClick={() => setActivePage('performance')}>
                    <div className="tile-icon">📊</div>
                    <div>
                      <strong>Performance Analytics</strong>
                      <p>View academic risk distribution</p>
                    </div>
                    <span className="tile-arrow">➔</span>
                  </div>

                  <div className="action-tile" onClick={() => setActivePage('reports')}>
                    <div className="tile-icon">📄</div>
                    <div>
                      <strong>Prediction Reports</strong>
                      <p>Access stored prediction logs</p>
                    </div>
                    <span className="tile-arrow">➔</span>
                  </div>
                </div>
              </div>
            </div>
                      {/* IoT Hardware Gateway & Live Sensor Stream */}
            <div className="hardware-gateway-section">
              <div className="hardware-section-header">
                <h2>📡 IoT Hardware Gateway & Sensor Hub</h2>
                <span className="status-pill active">
                  {hardwareStatus?.gateway_status === 'ONLINE' ? 'Gateway Active (Online)' : 'Connecting...'}
                </span>
              </div>

              <div className="sensor-grid">
                <div className="sensor-card">
                  <div className="sensor-header">
                    <span className="sensor-title">🏷️ RC522 RFID Gate</span>
                    <span className="sensor-badge active">Active</span>
                  </div>
                  <div className="sensor-detail-item">
                    <span>Protocol:</span>
                    <span className="sensor-detail-val">SPI / Emulated Bus</span>
                  </div>
                  <div className="sensor-detail-item">
                    <span>Debounce:</span>
                    <span className="sensor-detail-val">10s Anti-Collision</span>
                  </div>
                  <div className="sensor-detail-item">
                    <span>Active Tags:</span>
                    <span className="sensor-detail-val">{hardwareStatus?.registered_rfid_cards || 6} Student Cards</span>
                  </div>
                </div>

                <div className="sensor-card">
                  <div className="sensor-header">
                    <span className="sensor-title">📶 ESP32 BLE Presence</span>
                    <span className="sensor-badge active">Active</span>
                  </div>
                  <div className="sensor-detail-item">
                    <span>Protocol:</span>
                    <span className="sensor-detail-val">BLE Beacon Proximity</span>
                  </div>
                  <div className="sensor-detail-item">
                    <span>RSSI Cutoff:</span>
                    <span className="sensor-detail-val">{'> -75 dBm (In-Class)'}</span>
                  </div>
                  <div className="sensor-detail-item">
                    <span>Hallway Filter:</span>
                    <span className="sensor-detail-val">Noise Discarded</span>
                  </div>
                </div>

                <div className="sensor-card">
                  <div className="sensor-header">
                    <span className="sensor-title">📱 SIM800L GSM Module</span>
                    <span className="sensor-badge active">Active</span>
                  </div>
                  <div className="sensor-detail-item">
                    <span>Protocol:</span>
                    <span className="sensor-detail-val">UART AT Commands</span>
                  </div>
                  <div className="sensor-detail-item">
                    <span>Baudrate:</span>
                    <span className="sensor-detail-val">9600 bps</span>
                  </div>
                  <div className="sensor-detail-item">
                    <span>Alerts Dispatched:</span>
                    <span className="sensor-detail-val">{hardwareStatus?.total_sms_dispatched || 0} SMS Logs</span>
                  </div>
                </div>
              </div>

              <div className="hardware-feed-header">
                <h3>⚡ Live Physical Event Stream ({recentEvents.length} Recent Events)</h3>
                <span className="metric-subtext">Auto-refreshing every 4s</span>
              </div>

              <div className="table-container">
                <table>
                  <thead>
                    <tr>
                      <th>Timestamp</th>
                      <th>Student ID</th>
                      <th>Sensor / Device</th>
                      <th>Event Type</th>
                      <th>Status / Proximity</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recentEvents.length === 0 ? (
                      <tr>
                        <td colSpan="5" style={{ textAlign: 'center', padding: '1.5rem', color: '#94a3b8' }}>
                          No physical events recorded yet. Tap a student card in the simulator to see it here live!
                        </td>
                      </tr>
                    ) : (
                      recentEvents.map((evt, idx) => (
                        <tr key={idx}>
                          <td style={{ fontFamily: 'monospace', fontSize: '0.85rem' }}>{evt.timestamp}</td>
                          <td style={{ fontWeight: 600, color: '#f8fafc' }}>{evt.student_id}</td>
                          <td>{evt.device_id}</td>
                          <td>
                            <span className={`event-badge ${evt.event_type === 'gate_entry' ? 'entry' : evt.event_type === 'gate_exit' ? 'exit' : 'ble'}`}>
                              {evt.event_type === 'gate_entry' ? 'GATE ENTRY' : evt.event_type === 'gate_exit' ? 'GATE EXIT' : 'CLASSROOM BLE'}
                            </span>
                          </td>
                          <td style={{ color: '#34d399', fontWeight: 500 }}>
                            {evt.event_type === 'classroom_presence' ? `In Class (RSSI: ${evt.metadata?.rssi || -60} dBm)` : 'Verified & Synced'}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        )}
        {activePage === 'students' && (
          <section className="page-section">
            <div className="page-header">
              <div>
                <h1>Students</h1>
                <p>View and manage student records</p>
              </div>
            </div>

            <div className="students-card">
              <div className="table-header">
                <h2>Student Records</h2>

                <input
                  type="text"
                  placeholder="Search students..."
                  value={searchTerm}
                  onChange={(event) => setSearchTerm(event.target.value)}
                />
              </div>

              <div className="table-container">
                <table>
                  <thead>
                    <tr>
                      <th>Student ID</th>
                      <th>Course</th>
                      <th>Risk Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {filteredStudents.map((student) => (
                      <tr key={student.student_id}>
                        <td>{student.student_id}</td>
                        <td>{student.Course}</td>
                        <td>
                          <span className="status-badge pending">
                            Not Predicted
                          </span>
                        </td>
                        <td>
                          <div className="action-btn-group">
                            <button
                              className="view-btn"
                              onClick={() => setSelectedStudent(student)}
                            >
                              View
                            </button>
                            <button
                              className="mark-attendance-btn"
                              onClick={() => handleMarkAttendance(student.student_id, 'Present')}
                            >
                              ✔ Attendance
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        )}

        {selectedStudent && (
          <div className="student-modal">
            <div className="student-modal-card">
              <button
                className="close-modal"
                onClick={() => setSelectedStudent(null)}
              >
                ✕
              </button>

              <h2>Student Details</h2>

              {attendanceMessage && (
                <div className="attendance-alert">
                  ✅ {attendanceMessage}
                </div>
              )}

              <p>
                <strong>Student ID:</strong>{' '}
                {selectedStudent.student_id}
              </p>

              <p>
                <strong>Course:</strong>{' '}
                {selectedStudent.Course}
              </p>

              <p>
                <strong>Academic Information:</strong>{' '}
                Available in dataset
              </p>

              <div className="modal-actions-row">
                <button
                  className="mark-attendance-btn"
                  onClick={() => handleMarkAttendance(selectedStudent.student_id, 'Present')}
                >
                  ✔ Mark Present
                </button>
                <button
                  className="predict-modal-btn"
                  onClick={() => {
                    setPredictionStudent(selectedStudent)
                    setPredictionStudentId(selectedStudent.student_id)
                    setPredictionResult(null)
                    setPredictionError('')
                    setSelectedStudent(null)
                    setActivePage('risk')
                  }}
                >
                  Predict Risk
                </button>
              </div>
            </div>
          </div>
        )}
        {activePage === 'risk' && (
          <section className="page-section">
            <div className="page-header">
              <h1>Risk Prediction</h1>
              <p>Generate an AI-based student dropout-risk prediction.</p>
            </div>

            <div className="prediction-card">
              <h2>Student Prediction</h2>

              <label>Student ID</label>
              <input
                type="text"
                value={predictionStudentId}
                onChange={(event) =>
                  setPredictionStudentId(event.target.value)
                }
                placeholder="Enter student ID"
              />

              <label>Course</label>

              <input
                type="text"
                value={predictionStudent?.Course ?? ''}
                readOnly
              />
              <button
                className="predict-btn"
                onClick={handlePrediction}
              >
                Generate Prediction
              </button>
              {predictionError && (
                <p className="error-message">
                  {predictionError}
                </p>
              )}

              {predictionResult && (
                <div className="prediction-result">
                  <h3>Prediction Result</h3>

                  <p>
                    <strong>Risk Level:</strong>{' '}
                    <span
                      className={`risk-badge ${riskLevel === 'High Risk'
                        ? 'high-risk'
                        : riskLevel === 'Medium Risk'
                          ? 'medium-risk'
                          : 'low-risk'
                        }`}
                    >
                      {riskLevel}
                    </span>
                  </p>

                  <p>
                    <strong>Dropout Probability:</strong>{' '}
                    {(predictionResult.dropout_probability * 100).toFixed(2)}%
                  </p>
                </div>
              )}
            </div>
          </section>
        )}
        {activePage === 'performance' && (
          <section className="page-section">
            <div className="page-header">
              <h1>Performance</h1>
              <p>Overview of student academic and prediction performance.</p>
            </div>

            <div className="performance-grid">
              <div className="performance-card">
                <h3>Total Students</h3>
                <h2>{stats.total_students}</h2>
                <p>Students available for analysis</p>
              </div>

              <div className="performance-card">
                <h3>Attendance Records</h3>
                <h2>{stats.total_attendance_records}</h2>
                <p>Attendance data collected</p>
              </div>

              <div className="performance-card">
                <h3>Total Predictions</h3>
                <h2>{stats.total_predictions}</h2>
                <p>Risk predictions generated</p>
              </div>
            </div>

            <div className="students-card">
              <h2>Risk Distribution</h2>

              <div className="risk-summary">
                <div className="risk-summary-item low">
                  <span>Low Risk</span>
                  <strong>{stats.risk_summary.low}</strong>
                </div>

                <div className="risk-summary-item medium">
                  <span>Medium Risk</span>
                  <strong>{stats.risk_summary.medium}</strong>
                </div>

                <div className="risk-summary-item high">
                  <span>High Risk</span>
                  <strong>{stats.risk_summary.high}</strong>
                </div>
              </div>
            </div>
          </section>
        )}
        {activePage === 'reports' && (
          <section className="page-section">
            <div className="page-header">
              <div>
                <h1>Reports</h1>
                <p>View all generated student risk predictions.</p>
              </div>
            </div>

            <div className="reports-table-wrapper">
              <table className="reports-table">
                <thead>
                  <tr>
                    <th>Student ID</th>
                    <th>Course</th>
                    <th>Prediction</th>
                    <th>Risk Level</th>
                    <th>Dropout</th>
                    <th>Enrolled</th>
                    <th>Graduate</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredReports.map((report, index) => (
                    <tr key={report.student_id || index}>
                      <td>{report.student_id || "N/A"}</td>

                      <td>{report.course || "N/A"}</td>

                      <td>
                        <span className="prediction-text">
                          {report.prediction?.prediction || "N/A"}
                        </span>
                      </td>

                      <td>
                        <span
                          className={`risk-badge ${report.prediction?.risk_level?.toLowerCase() || "unknown"
                            }`}
                        >
                          {report.prediction?.risk_level || "Unknown"}
                        </span>
                      </td>

                      <td>
                        {report.prediction?.probabilities?.Dropout !== undefined
                          ? `${(
                            report.prediction.probabilities.Dropout * 100
                          ).toFixed(1)}%`
                          : "N/A"}
                      </td>

                      <td>
                        {report.prediction?.probabilities?.Enrolled !== undefined
                          ? `${(
                            report.prediction.probabilities.Enrolled * 100
                          ).toFixed(1)}%`
                          : "N/A"}
                      </td>

                      <td>
                        {report.prediction?.probabilities?.Graduate !== undefined
                          ? `${(
                            report.prediction.probabilities.Graduate * 100
                          ).toFixed(1)}%`
                          : "N/A"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}
        {activePage === 'settings' && (
          <section className="page-section">
            <div className="page-header">
              <div>
                <h1>Settings</h1>
                <p>Manage AI prediction models, threshold sensitivity, and system preferences.</p>
              </div>
            </div>

            {settingsSavedMessage && (
              <div className="settings-alert-success">
                ✅ {settingsSavedMessage}
              </div>
            )}

            <div className="settings-grid">
              <div className="settings-card">
                <h2>🤖 AI Model & Algorithm Settings</h2>

                <label>Prediction Engine</label>
                <select
                  value={aiModel}
                  onChange={(e) => setAiModel(e.target.value)}
                >
                  <option value="SAINT Deep Learning Model">SAINT Deep Learning Model (Default Transformer)</option>
                  <option value="Random Forest Classifier">Random Forest Classifier (Baseline)</option>
                  <option value="XGBoost Classifier">XGBoost Classifier (Gradient Boosting)</option>
                </select>

                <label>Dropout Sensitivity Threshold ({riskThreshold}%)</label>
                <input
                  type="range"
                  min="50"
                  max="90"
                  value={riskThreshold}
                  onChange={(e) => setRiskThreshold(e.target.value)}
                  className="settings-slider"
                />
                <p className="setting-description">
                  Students with predicted dropout probability above {riskThreshold}% will be flagged as High Risk.
                </p>
              </div>

              <div className="settings-card">
                <h2>👤 Preferences & Account Info</h2>

                <div className="setting-info-row">
                  <span>Current User:</span>
                  <strong>{username || 'Admin User'}</strong>
                </div>

                <div className="setting-info-row">
                  <span>Assigned Role:</span>
                  <span className="user-role-badge">{userRole ? userRole.toUpperCase() : 'ADMIN'}</span>
                </div>

                <div className="setting-toggle-row">
                  <div>
                    <strong>System Alerts</strong>
                    <p className="setting-description">Alert on high-risk student detection.</p>
                  </div>
                  <input
                    type="checkbox"
                    checked={notificationsEnabled}
                    onChange={(e) => setNotificationsEnabled(e.target.checked)}
                    className="toggle-checkbox"
                  />
                </div>

                <div className="setting-toggle-row">
                  <div>
                    <strong>MongoDB Auto Sync</strong>
                    <p className="setting-description">Keep student dataset synchronized in real-time.</p>
                  </div>
                  <input
                    type="checkbox"
                    checked={autoSync}
                    onChange={(e) => setAutoSync(e.target.checked)}
                    className="toggle-checkbox"
                  />
                </div>

                <button
                  className="save-settings-btn"
                  onClick={() => {
                    setSettingsSavedMessage('Settings saved successfully!')
                    setTimeout(() => setSettingsSavedMessage(''), 3500)
                  }}
                >
                  💾 Save Preferences
                </button>
              </div>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}

export default App;