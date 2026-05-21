# Smart Gate Security System — Django + OpenCV
# NIET Greater Noida | B.Tech Mathematics & Computing

## ===================== SETUP IN PYCHARM =====================

### STEP 1 — Open Project in PyCharm
1. Launch PyCharm
2. File > Open > Select the `gate_security` folder (the one with manage.py)

### STEP 2 — Create Virtual Environment
1. File > Settings > Project > Python Interpreter
2. Click the gear icon > Add Interpreter > Add Local Interpreter
3. Select "Virtualenv Environment" > New > Choose base Python 3.8+
4. Click OK

### STEP 3 — Install Dependencies
Open PyCharm Terminal (bottom panel) and run:

    pip install -r requirements.txt

If OpenCV install fails, try:
    pip install opencv-python==4.9.0.80
    pip install opencv-contrib-python==4.9.0.80

### STEP 4 — Apply Migrations (create database)
In PyCharm Terminal:

    python manage.py makemigrations
    python manage.py migrate

### STEP 5 — Create Admin Account (optional)
    python manage.py createsuperuser

### STEP 6 — Run the Server
In PyCharm Terminal:

    python manage.py runserver

OR in PyCharm:
  - Click the green Run button (top right)
  - Select "manage.py" configuration
  - PyCharm will auto-detect Django and prompt to configure

### STEP 7 — Open in Browser

    Main App:     http://127.0.0.1:8000/
    Live Scan:    http://127.0.0.1:8000/scan/
    Register:     http://127.0.0.1:8000/register/
    Logs:         http://127.0.0.1:8000/logs/
    Admin Panel:  http://127.0.0.1:8000/admin/

## ===================== PROJECT STRUCTURE =====================

gate_security/              ← Open THIS folder in PyCharm
├── manage.py
├── requirements.txt
├── db.sqlite3              ← Created after migrations
├── gate_security/          ← Django project settings
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── security/               ← Main app
│   ├── models.py           ← AuthorizedUser, AccessLog
│   ├── views.py            ← All logic + OpenCV
│   ├── urls.py             ← URL routing
│   ├── admin.py            ← Admin panel setup
│   └── templates/
│       └── security/
│           ├── base.html
│           ├── index.html  ← Dashboard
│           ├── scan.html   ← Live face scan
│           ├── register.html
│           └── logs.html
└── media/
    ├── known_faces/        ← Training images (auto-created)
    ├── unknown_faces/      ← Snapshots of denied faces
    └── recognizer.yml      ← Trained LBPH model

## ===================== HOW TO USE =====================

1. Go to http://127.0.0.1:8000/register/
2. Enter a name, click "Start Capture" — hold still for 30 shots
3. Click "Register User" — model trains automatically
4. Go to http://127.0.0.1:8000/scan/ — face should be recognized
5. Check http://127.0.0.1:8000/logs/ for all access events

## ===================== TROUBLESHOOTING =====================

Camera not working:
  - Try changing CAMERA_INDEX = 1 in views.py (line ~20)
  - Ensure no other app is using the webcam

OpenCV LBPH not found:
  - Use: pip install opencv-contrib-python==4.9.0.80
  - NOT opencv-python (that version lacks the face module)

ModuleNotFoundError:
  - Make sure virtual environment is active in PyCharm
  - Run: pip install -r requirements.txt again

Port already in use:
  - python manage.py runserver 8080
  - Then open http://127.0.0.1:8080/
