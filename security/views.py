import os
import time
import json
import base64
import threading
import numpy as np
import cv2

from django.conf import settings
from django.shortcuts import render, get_object_or_404
from django.http import StreamingHttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import AuthorizedUser, AccessLog

# ─────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────
HIGH_CONF = 85       # confidence >= 85  → GRANTED
MID_CONF  = 60       # confidence 60-84  → VERIFY
COOLDOWN  = 5        # seconds between repeated log entries for same face
CAMERA_INDEX = 0     # 0 = default webcam

KNOWN_FACES_DIR = str(settings.KNOWN_FACES_DIR)
UNKNOWN_FACES_DIR = str(settings.UNKNOWN_FACES_DIR)
RECOGNIZER_PATH  = str(settings.RECOGNIZER_PATH)

# ─────────────────────────────────────────────
# GLOBALS
# ─────────────────────────────────────────────
known_names = []
recognizer  = cv2.face.LBPHFaceRecognizer_create()
face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
)
db_loaded   = False
last_seen   = {}
_lock       = threading.Lock()

latest_result = {
    'status': 'SCANNING',
    'name': '',
    'confidence': 0,
    'timestamp': '',
    'faces': 0,
}


# ─────────────────────────────────────────────
# DATABASE HELPERS
# ─────────────────────────────────────────────
def load_database():
    """Load authorized users from Django DB and trained model."""
    global known_names, db_loaded
    users = list(AuthorizedUser.objects.order_by('label'))
    known_names = [u.name for u in users]
    if os.path.exists(RECOGNIZER_PATH) and known_names:
        recognizer.read(RECOGNIZER_PATH)
        db_loaded = True
    else:
        db_loaded = False


def train_and_save():
    """Re-train LBPH recognizer from all stored face images."""
    global known_names, db_loaded
    faces, labels = [], []

    users = list(AuthorizedUser.objects.order_by('label'))
    for user in users:
        user_dir = os.path.join(KNOWN_FACES_DIR, str(user.label))
        if not os.path.exists(user_dir):
            continue
        for fname in os.listdir(user_dir):
            img_path = os.path.join(user_dir, fname)
            img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
            if img is not None:
                faces.append(cv2.resize(img, (200, 200)))
                labels.append(user.label)

    if faces:
        recognizer.train(faces, np.array(labels))
        os.makedirs(os.path.dirname(RECOGNIZER_PATH), exist_ok=True)
        recognizer.save(RECOGNIZER_PATH)
        known_names = [u.name for u in users]
        db_loaded = True


def log_event(name, status, confidence=None):
    """Save access event to Django database."""
    AccessLog.objects.create(
        user_name=name,
        status=status,
        confidence=confidence,
    )


# ─────────────────────────────────────────────
# CAMERA THREAD
# ─────────────────────────────────────────────
class CameraStream:
    """Background thread to continuously read camera frames."""
    _instance = None

    def __init__(self):
        self.cap = cv2.VideoCapture(CAMERA_INDEX)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.frame = None
        self.running = True
        threading.Thread(target=self._update, daemon=True).start()

    def _update(self):
        while self.running:
            ret, frame = self.cap.read()
            if ret:
                self.frame = frame
            time.sleep(0.01)

    def get_frame(self):
        return self.frame

    def release(self):
        self.running = False
        self.cap.release()

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance


# ─────────────────────────────────────────────
# FACE PROCESSING
# ─────────────────────────────────────────────
def preprocess_face(gray, x, y, w, h):
    return cv2.resize(gray[y:y+h, x:x+w], (200, 200))


def process_frame(frame):
    """Detect and recognize faces in a frame, update latest_result."""
    global latest_result
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces_rect = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5)

    with _lock:
        latest_result['faces'] = len(faces_rect)

    for (x, y, w, h) in faces_rect:
        name       = 'Unknown'
        status     = 'DENIED'
        confidence = 0

        if db_loaded and known_names:
            try:
                label, dist = recognizer.predict(preprocess_face(gray, x, y, w, h))
                confidence  = int(max(0, min(100, 100 * (1 - dist / 100))))

                if confidence >= HIGH_CONF:
                    name   = known_names[label]
                    status = 'GRANTED'
                elif confidence >= MID_CONF:
                    name   = known_names[label]
                    status = 'VERIFY'
            except Exception:
                pass

        # Cooldown-based logging
        now = time.time()
        key = name if status == 'GRANTED' else f'unknown_{x}'
        if key not in last_seen or now - last_seen[key] > COOLDOWN:
            last_seen[key] = now
            if status == 'GRANTED':
                log_event(name, 'GRANTED', confidence)
            elif status == 'VERIFY':
                log_event(name, 'VERIFY', confidence)
            else:
                # Save snapshot of unknown face
                os.makedirs(UNKNOWN_FACES_DIR, exist_ok=True)
                snapshot = os.path.join(UNKNOWN_FACES_DIR, f'unknown_{int(now)}.jpg')
                cv2.imwrite(snapshot, frame)
                log_event('Unknown', 'DENIED')

        # Draw bounding box
        color = (0, 255, 0) if status == 'GRANTED' else (0, 0, 255) if status == 'DENIED' else (0, 165, 255)
        cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
        label_text = f'{name} {confidence}%' if confidence else name
        cv2.putText(frame, label_text, (x, y - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
        cv2.putText(frame, status, (x, y + h + 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

        with _lock:
            latest_result.update({
                'status': status,
                'name': name,
                'confidence': confidence,
                'timestamp': time.strftime('%H:%M:%S'),
            })

    if len(faces_rect) == 0:
        with _lock:
            latest_result['status'] = 'SCANNING'
            latest_result['name']   = ''

    return frame


def gen_frames():
    """Generator that yields MJPEG frames for StreamingHttpResponse."""
    load_database()
    camera = CameraStream.get_instance()
    while True:
        frame = camera.get_frame()
        if frame is None:
            time.sleep(0.05)
            continue
        frame = process_frame(frame)
        ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if not ret:
            continue
        yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' +
               buffer.tobytes() + b'\r\n')


# ─────────────────────────────────────────────
# DJANGO VIEWS
# ─────────────────────────────────────────────
def index(request):
    """Home / Dashboard page."""
    context = {
        'total_users': AuthorizedUser.objects.count(),
        'granted_count': AccessLog.objects.filter(status='GRANTED').count(),
        'denied_count':  AccessLog.objects.filter(status='DENIED').count(),
        'recent_logs':   AccessLog.objects.order_by('-timestamp')[:5],
    }
    return render(request, 'security/index.html', context)


def scan(request):
    """Live scan page."""
    return render(request, 'security/scan.html')


def register_user(request):
    """Register new user page."""
    users = AuthorizedUser.objects.all()
    return render(request, 'security/register.html', {'users': users})


def view_logs(request):
    """Access logs page."""
    logs = AccessLog.objects.order_by('-timestamp')[:200]
    return render(request, 'security/logs.html', {
        'logs': logs,
        'granted_count': AccessLog.objects.filter(status='GRANTED').count(),
        'denied_count':  AccessLog.objects.filter(status='DENIED').count(),
    })


def video_feed(request):
    """MJPEG streaming response."""
    return StreamingHttpResponse(
        gen_frames(),
        content_type='multipart/x-mixed-replace; boundary=frame'
    )


def status_view(request):
    """JSON endpoint for latest recognition result."""
    with _lock:
        data = dict(latest_result)
    return JsonResponse(data)


@csrf_exempt
@require_POST
def capture_and_register(request):
    """
    Receive base64 image + name from JS, save 30 face crops,
    re-train model, and store user in Django DB.
    """
    try:
        body   = json.loads(request.body)
        name   = body.get('name', '').strip()
        images = body.get('images', [])   # list of base64 strings

        if not name:
            return JsonResponse({'success': False, 'error': 'Name is required.'})
        if not images:
            return JsonResponse({'success': False, 'error': 'No images received.'})

        # Assign next available label
        existing = AuthorizedUser.objects.order_by('-label').first()
        label = (existing.label + 1) if existing else 0

        user_dir = os.path.join(KNOWN_FACES_DIR, str(label))
        os.makedirs(user_dir, exist_ok=True)

        saved = 0
        for i, img_b64 in enumerate(images):
            # Strip data URL prefix if present
            if ',' in img_b64:
                img_b64 = img_b64.split(',')[1]
            img_bytes = base64.b64decode(img_b64)
            img_arr   = np.frombuffer(img_bytes, dtype=np.uint8)
            img       = cv2.imdecode(img_arr, cv2.IMREAD_COLOR)
            if img is None:
                continue

            gray  = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.1, 5)

            if len(faces) > 0:
                x, y, w, h = faces[0]
                face_crop = cv2.resize(gray[y:y+h, x:x+w], (200, 200))
                cv2.imwrite(os.path.join(user_dir, f'face_{i}.jpg'), face_crop)
                saved += 1
            else:
                # Save raw grayscale even without detection
                cv2.imwrite(os.path.join(user_dir, f'raw_{i}.jpg'),
                            cv2.resize(gray, (200, 200)))
                saved += 1

        if saved == 0:
            return JsonResponse({'success': False, 'error': 'No usable face images captured.'})

        # Save to DB
        AuthorizedUser.objects.create(name=name, label=label)

        # Re-train in background thread
        threading.Thread(target=train_and_save, daemon=True).start()

        return JsonResponse({'success': True,
                             'message': f'{name} registered successfully with {saved} images!'})

    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@csrf_exempt
def delete_user(request, user_id):
    """Delete a registered user and their face images."""
    if request.method == 'POST':
        user = get_object_or_404(AuthorizedUser, id=user_id)
        user_dir = os.path.join(KNOWN_FACES_DIR, str(user.label))
        import shutil
        if os.path.exists(user_dir):
            shutil.rmtree(user_dir)
        user.delete()
        threading.Thread(target=train_and_save, daemon=True).start()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False})
