import firebase_admin
from firebase_admin import credentials, db
from ultralytics import YOLO
import requests
import json
import time
import datetime
import cv2
import numpy as np
import threading
from flask import Flask, Response
from flask_cors import CORS

# ================= โซนตั้งค่า (CONFIG) =================

FIREBASE_KEY_PATH = "serviceAccountKey.json" 
FIREBASE_DB_URL = "https://smartfarm-aa520-default-rtdb.asia-southeast1.firebasedatabase.app/"

# LINE Config
LINE_ACCESS_TOKEN = "8koZkpLowvlL5AvlKhBp8xlBN0tSgvakKz/LuWTe6dq+UwBVWkaLLSXADsOzeZGM6XRrC+XLfLQ2aG1g6QSqllRvUHLB/0lLOtYuJBD2ka5EDagM9gxNi/NF9FHtffUpl5sc6RzWQ6hy2ijNDHWxAQdB04t89/1O/w1cDnyilFU="
LINE_USER_ID = "U1f6cca53f771472ce1619211638d207a"

THINGSPEAK_API_KEY = "G9RVN524VC9BM084"
ESP_CAM_URL = "http://172.20.10.5/capture" 
HOST_IP = "0.0.0.0" 
PORT = 5001 

# ======================================================

app = Flask(__name__)
CORS(app)

# เริ่มต้น Firebase
if not firebase_admin._apps:
    try:
        cred = credentials.Certificate(FIREBASE_KEY_PATH)
        firebase_admin.initialize_app(cred, {
            'databaseURL': FIREBASE_DB_URL
        })
        print("✅ Firebase Initialized")
    except Exception as e:
        print(f"❌ Firebase Error: {e}")
        exit(1)

# โหลด AI Model
try:
    model = YOLO('best.pt')
    print("✅ YOLO Model Loaded")
except Exception as e:
    model = None
    print(f"❌ YOLO Error: {e}")

last_line_alert_time = 0

# ----------------- ฟังก์ชันส่ง LINE (ข้อความอย่างเดียว) -----------------

def process_alert_background():
    """ส่งข้อความแจ้งเตือนเข้า LINE (ทำงานเบื้องหลัง)"""
    try:
        print(f"📲 กำลังส่งข้อความ LINE Alert...")
        
        # ข้อความที่จะส่ง
        msg_text = f"🚨 แจ้งเตือน!\n⚠️ ตรวจพบศัตรูพืชในแปลงเกษตร\nเวลา: {datetime.datetime.now().strftime('%H:%M:%S')}"
        
        url = 'https://api.line.me/v2/bot/message/push'
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {LINE_ACCESS_TOKEN}'
        }
        
        payload = {
            "to": LINE_USER_ID,
            "messages": [{"type": "text", "text": msg_text}]
        }
        
        requests.post(url, headers=headers, data=json.dumps(payload), timeout=10)
        print("✅ LINE Sent (Text Only)")
        
    except Exception as e:
        print(f"❌ Alert Logic Error: {e}")

def send_to_thingspeak(soil, temp, hum, rain, light, uv):
    try:
        url = "https://api.thingspeak.com/update"
        params = {
            'api_key': THINGSPEAK_API_KEY,
            'field1': soil, 'field2': temp, 'field3': hum,
            'field4': rain, 'field5': light, 'field6': uv
        }
        response = requests.get(url, params=params, timeout=5)
        
        # เช็คว่าส่งผ่านไหม (200 = OK)
        if response.status_code == 200:
            print(f"📊 ThingSpeak Updated: Entry ID {response.text}")
        else:
            print(f"⚠️ ThingSpeak Failed: {response.status_code} - {response.text}")
            
    except Exception as e:
        print(f"❌ Connection Error to ThingSpeak: {e}")

# ----------------- THREAD 1: Video Streaming + AI -----------------
def generate_frames():
    global last_line_alert_time
    
    while True:
        try:
            response = requests.get(ESP_CAM_URL, timeout=3)
            if response.status_code == 200:
                img_array = np.array(bytearray(response.content), dtype=np.uint8)
                frame = cv2.imdecode(img_array, -1)
                
                found_something = False
                
                if model:
                    # ตรวจจับภาพ
                    results = model(frame, conf=0.45, verbose=False)
                    
                    # วาดกรอบสี่เหลี่ยมลงในภาพ (เพื่อให้หน้าเว็บเห็นกรอบ)
                    frame_annotated = results[0].plot() 
                    
                    # เช็คว่าเจออะไรไหม (ไม่สนใจชื่อ class สนแค่ว่าเจอไหม)
                    if len(results[0].boxes) > 0:
                        found_something = True
                    
                    if found_something:
                        # 1. อัปเดต Firebase (ส่งคำว่า "ศัตรูพืช" ไปโชว์หน้าเว็บ)
                        try:
                            db.reference('/farm/monitor').update({
                                "found": True,
                                "objects": "ศัตรูพืช",  # <--- แก้ตรงนี้ครับ ให้ขึ้นคำนี้คำเดียว
                                "last_update": datetime.datetime.now().strftime("%H:%M:%S")
                            })
                        except: pass

                        # 2. ส่ง LINE (Cooldown 30 วินาที)
                        if time.time() - last_line_alert_time > 30:
                            last_line_alert_time = time.time()
                            t_alert = threading.Thread(target=process_alert_background)
                            t_alert.start()
                            
                    else:
                        # กรณีไม่เจออะไรเลย
                        try:
                            db.reference('/farm/monitor').update({
                                "found": False,
                                "objects": "ปกติ",
                                "last_update": datetime.datetime.now().strftime("%H:%M:%S")
                            })
                        except: pass
                            
                else:
                    frame_annotated = frame

                # ส่งภาพวิดีโอ (Video Stream) กลับไปที่หน้าเว็บ
                ret, buffer = cv2.imencode('.jpg', frame_annotated)
                frame_bytes = buffer.tobytes()
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            else:
                time.sleep(0.5)
        except Exception as e:
            time.sleep(0.5)

# ----------------- THREAD 2: Sensor Loop -----------------
def sensor_loop():
    print("📡 Sensor Thread Started...")
    last_ts_time = 0
    
    while True:
        try:
            ref = db.reference('/farm/latest')
            data = ref.get()
            
            # เช็คว่า data ไม่ใช่ None และผ่านไป 20 วินาทีหรือยัง
            if data and (time.time() - last_ts_time > 15):
                
                # ตรวจสอบว่ามีข้อมูลสำคัญครบไหม (กันกราฟดิ่งลง 0)
                required_keys = ['soil', 'temp', 'hum', 'rain']
                if not all(key in data for key in required_keys):
                    print("⚠️ รอข้อมูลให้ครบทุกค่าก่อนส่ง...")
                    time.sleep(2)
                    continue

                try:
                    # แปลงค่าเป็นตัวเลข
                    soil = float(data['soil'])
                    temp = float(data['temp'])
                    hum = float(data['hum'])
                    rain = float(data['rain'])
                    light = float(data.get('light', 0))
                    uv = float(data.get('uv', 0))

                    # --- จุดเช็คค่าผิดปกติ (Filter) ---
                    # ถ้าอุณหภูมิเกิน 100 (เป็นไปไม่ได้) หรือเป็น 0 (ผิดปกติ) ไม่ต้องส่ง
                    if temp > 100 or temp == 0:
                        print(f"⚠️ ค่าอุณหภูมิผิดปกติ ({temp}) ข้ามการส่งรอบนี้")
                        continue
                        
                    # ถ้าความชื้นดินเป็น 0 (สายหลุด/ไฟไม่เข้า) ไม่ต้องส่ง
                    if soil == 0:
                        print("⚠️ ค่าความชื้นดินเป็น 0 ข้ามการส่งรอบนี้")
                        continue

                    # ส่งข้อมูลเข้า ThingSpeak
                    send_to_thingspeak(soil, temp, hum, rain, light, uv)
                    print(f"✅ ThingSpeak Updated: T={temp}, Soil={soil}, Rain={rain}")
                    
                    last_ts_time = time.time()

                except ValueError:
                    print("⚠️ ข้อมูลไม่ใช่ตัวเลข")
                    continue
                
        except Exception as e:
            print(f"❌ Error: {e}")
        
        time.sleep(2)

# ----------------- MAIN -----------------
@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/')
def index():
    return "Smart Farm Gateway Running... <br> <a href='/video_feed'>View Camera</a>"

if __name__ == '__main__':
    t = threading.Thread(target=sensor_loop)
    t.daemon = True 
    t.start()
    
    print(f"🚀 Server running at http://localhost:{PORT}")
    app.run(host=HOST_IP, port=PORT, debug=False, threaded=True)