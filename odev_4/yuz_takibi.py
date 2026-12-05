import cv2
import os
import sys
import time
import platform
import urllib.request
from collections import deque


MODEL_URL = ("https://github.com/opencv/opencv_zoo/raw/main/models/"
             "face_detection_yunet/face_detection_yunet_2023mar.onnx")
MODEL_PATH = "face_detection_yunet_2023mar.onnx"
MIN_MODEL_BYTES = 200_000  


def check_opencv():
    major, minor = (int(p) for p in cv2.__version__.split(".")[:2])
    if not hasattr(cv2, "FaceDetectorYN"):
        sys.exit(f"OpenCV {cv2.__version__} içinde FaceDetectorYN yok. "
                 "Çözüm: pip uninstall opencv-python opencv-contrib-python "
                 "opencv-python-headless -y && pip install -U opencv-python")
    if (major, minor) < (4, 8):
        sys.exit(f"OpenCV {cv2.__version__} çok eski; 2023mar modeli için >= 4.8 gerekli. "
                 "pip install -U opencv-python")


def ensure_model():
    
    if os.path.exists(MODEL_PATH) and os.path.getsize(MODEL_PATH) < MIN_MODEL_BYTES:
        print("Bozuk model dosyası bulundu, yeniden indiriliyor...")
        os.remove(MODEL_PATH)

    if not os.path.exists(MODEL_PATH):
        print("Yuz tespit modeli indiriliyor...")
        tmp = MODEL_PATH + ".part"
        try:
            urllib.request.urlretrieve(MODEL_URL, tmp)
        except Exception as e:
            sys.exit(f"İndirme başarısız: {e}")
        if os.path.getsize(tmp) < MIN_MODEL_BYTES:
            os.remove(tmp)
            sys.exit("İndirilen dosya geçerli bir model değil. Dosyayı tarayıcıdan "
                     f"elle indirip bu klasöre koyun:\n{MODEL_URL}")
        os.replace(tmp, MODEL_PATH)
        print("İndirme tamamlandı.")


def open_camera(index=0):
    
    backend = cv2.CAP_DSHOW if platform.system() == "Windows" else cv2.CAP_ANY
    cap = cv2.VideoCapture(index, backend)
    if not cap.isOpened():
        sys.exit("Kamera açılamadı! Başka bir uygulama kullanıyor olabilir.")
    
    for _ in range(10):
        ok, frame = cap.read()
        if ok and frame is not None:
            return cap, frame
        time.sleep(0.05)
    cap.release()
    sys.exit("Kameradan görüntü alınamadı!")


def main():
    check_opencv()
    ensure_model()
    cap, sample = open_camera(0)

    h0, w0 = sample.shape[:2]
    detector = cv2.FaceDetectorYN.create(MODEL_PATH, "", (w0, h0),
                                         score_threshold=0.7,
                                         nms_threshold=0.3,
                                         top_k=5000)
    input_size = (w0, h0)

    center_points = deque(maxlen=60)
    start_time = None

    try:
        while True:
            ok, image = cap.read()
            if not ok or image is None:
                break

            image = cv2.flip(image, 1)
            height, width = image.shape[:2]
            if (width, height) != input_size:  
                input_size = (width, height)
                detector.setInputSize(input_size)

            _, faces = detector.detect(image)

            if faces is not None and len(faces) > 0:
                best = max(faces, key=lambda f: f[2] * f[3])
                x, y, w, h = (int(v) for v in best[:4])

                
                x = max(0, x)
                y = max(0, y)
                w = min(w, width - x)
                h = min(h, height - y)

                cv2.rectangle(image, (x, y), (x + w, y + h), (0, 255, 0), 2)

                cx, cy = x + w // 2, y + h // 2
                center_points.append((cx, cy))
                cv2.putText(image, f"Merkez: ({cx}, {cy})", (15, 35),
                            cv2.FONT_HERSHEY_COMPLEX, 0.8, (0, 255, 0), 2)

                if start_time is None:
                    start_time = time.time()
                elapsed = time.time() - start_time
                cv2.putText(image, f"Sure: {elapsed:.1f} sn", (width - 220, 35),
                            cv2.FONT_HERSHEY_COMPLEX, 0.8, (255, 255, 0), 2)
            else:
                start_time = None
                center_points.clear()
                cv2.putText(image, "Sure: 0.0 sn", (width - 220, 35),
                            cv2.FONT_HERSHEY_COMPLEX, 0.8, (0, 0, 255), 2)

            for i in range(1, len(center_points)):
                cv2.line(image, center_points[i - 1], center_points[i], (0, 0, 255), 2)

            cv2.imshow("YODA IHA - Yuz Takip", image)
            key = cv2.waitKey(1) & 0xFF
            
            if key == ord("q") or cv2.getWindowProperty(
                    "YODA IHA - Yuz Takip", cv2.WND_PROP_VISIBLE) < 1:
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()