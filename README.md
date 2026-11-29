### From farm to export — every harvest, every kilogram, fully traceable.

FarmTrace is an offline-first agricultural traceability and cooperative management platform designed to digitize farmer harvest collection, field weigh-ins, quality tracking and export batch consolidation.

Built with Python, FastAPI, SQLite, JavaScript and Progressive Web App technologies.

---

## 🚀 Project Overview

Agricultural cooperatives often rely on manual harvest registers, paper weigh-in slips and disconnected spreadsheets.

These processes create challenges involving:

- Missing farmer-level harvest records.
- Disputed collection weights.
- Incomplete farm origin information.
- Difficult export batch consolidation.
- Poor visibility into harvest quality.
- Delayed synchronization from remote collection centres.

FarmTrace provides a centralized digital traceability system that connects individual farmers to export-ready harvest lots.

---

## ✨ Core Features

### 1. Offline-First Field Weigh-In

- Farmer identification and crop registration.
- Gross, tare and calculated net weight.
- Moisture and quality grade capture.
- GPS farm coordinates.
- IndexedDB offline storage.
- Automatic synchronization when connectivity returns.
- Duplicate synchronization protection.

### 2. Farmer Registry

- Unique farmer identification codes.
- Farmer contact information.
- Cooperative membership.
- Farm and plot identification.
- GPS location information.

### 3. Export Batch Management

- Export lot creation.
- Crop-specific lot assignment.
- Container references.
- Farmer-level batch consolidation.
- Total net weight calculations.

### 4. Traceability Engine

- Farmer-to-harvest record relationships.
- Farm GPS traceability.
- Individual weigh-in history.
- Export lot manifests.
- JSON and CSV exports.
- QR-based manifest access.

### 5. Quality & Anomaly Detection

- Negative net-weight checks.
- Unusually high harvest weight alerts.
- Moisture threshold warnings.
- Missing GPS detection.
- Data verification flags.

---

## 🛠 Technology Stack

| Layer | Technology |
|---|---|
| Frontend | HTML5 |
| Styling | CSS3 |
| Interactivity | Vanilla JavaScript |
| Offline Storage | IndexedDB |
| PWA | Service Workers |
| Backend | Python |
| API | FastAPI |
| Database | SQLite |
| ORM | SQLAlchemy |
| Validation | Pydantic |
| QR Generation | Python qrcode |
| Data Export | CSV / JSON |
| Version Control | Git & GitHub |

---

## 📁 Project Structure

```text
farmtrace-cooperative-traceability/
│
├── app/
│   ├── __init__.py
│   ├── database.py
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   └── services.py
│
├── frontend/
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   ├── manifest.webmanifest
│   └── sw.js
│
├── scripts/
│   ├── run_windows.bat
│   └── run_unix.sh
│
├── data/
│   └── .gitkeep
│
├── requirements.txt
├── seed.py
├── README.md
└── .gitignore
```

---

## ⚙️ Installation

### Requirements

- Python 3.10+
- Git
- Visual Studio Code
- Modern web browser

### 1. Clone repository

```bash
git clone https://github.com/Regalson001/farmtrace-cooperative-traceability.git

cd farmtrace-cooperative-traceability
```

### 2. Create virtual environment

Windows:

```powershell
py -m venv .venv

.venv\Scripts\Activate.ps1
```

Linux / macOS:

```bash
python3 -m venv .venv

source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Populate sample farmers

```bash
python seed.py
```

### 5. Start the application

```bash
uvicorn app.main:app --reload
```

### 6. Open application

Frontend:

http://127.0.0.1:8000

API documentation:

http://127.0.0.1:8000/docs

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/health | API health |
| GET | /api/farmers | List farmers |
| POST | /api/farmers | Register farmer |
| GET | /api/farmers/{id} | Farmer details |
| GET | /api/weigh-ins | List weigh-ins |
| POST | /api/weigh-ins | Record harvest |
| GET | /api/lots | List export lots |
| POST | /api/lots | Create export lot |
| POST | /api/lots/{id}/weigh-ins/{slip_id} | Assign weigh-in |
| GET | /api/lots/{id}/manifest | JSON manifest |
| GET | /api/lots/{id}/manifest.csv | CSV manifest |
| GET | /api/lots/{id}/qr | QR image |

---

## 🔄 System Workflow

1. Register cooperative farmers.
2. Capture individual harvest weigh-ins.
3. Record crop quality and GPS information.
4. Store records offline when connectivity is unavailable.
5. Synchronize pending records with the central API.
6. Create export lots.
7. Consolidate farmer weigh-ins.
8. Detect data anomalies.
9. Generate traceability manifests.
10. Access lot manifests through QR codes.

---

## 🔐 Production Roadmap

Future development opportunities:

- Role-based access control.
- JWT authentication.
- PostgreSQL deployment.
- AWS cloud infrastructure.
- Automated backup and recovery.
- Audit trails and immutable event history.
- Advanced quality validation.
- Interactive farm mapping.
- SMS notifications.
- Exporter and inspector portals.
- Official regulatory integration.

---

## ⚠️ Compliance Disclaimer

FarmTrace is a traceability prototype. Its generated manifests are not official phytosanitary certificates, export permits or regulatory approvals.

Actual export requirements must be validated against the applicable Kenyan authorities, destination-market rules and buyer requirements.

---

## 👨‍💻 Developer

**Stephen Oyugi Nyarangi**

AI Automation Engineer | Software Developer | AI Systems Integration Specialist

GitHub: https://github.com/Regalson001

LinkedIn: https://www.linkedin.com/in/stephenoyugi

---

## 📜 License

MIT License
