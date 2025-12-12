// นำเข้า Library Firebase
import { initializeApp } from "https://www.gstatic.com/firebasejs/10.7.1/firebase-app.js";
import { getDatabase, ref, onValue, set } from "https://www.gstatic.com/firebasejs/10.7.1/firebase-database.js";

// Config Firebase ของคุณ
const firebaseConfig = {
    apiKey: "AIzaSyC-twA4LXnzUE4MORA7_1jpWh1gncOUaWs",
    authDomain: "smartfarm-aa520.firebaseapp.com",
    databaseURL: "https://smartfarm-aa520-default-rtdb.asia-southeast1.firebasedatabase.app/",
    projectId: "smartfarm-aa520",
    storageBucket: "smartfarm-aa520.firebasestorage.app",
    messagingSenderId: "364665339206",
    appId: "1:364665339206:web:00d16c110cfa4d9d363947",
    measurementId: "G-G2N01RLGQX"
};

// เริ่มต้นใช้งาน Firebase
const app = initializeApp(firebaseConfig);
const db = getDatabase(app);

// ฟังก์ชันอัปเดตหน้าจอ (UI Update)
function updateSensorData(humidity, light, temp, isWaterLow) {
    // อัปเดตค่าตัวเลขบนหน้าเว็บ
    const humidElem = document.getElementById('humid-val');
    const lightElem = document.getElementById('light-val');
    const tempElem = document.getElementById('temp-val');
    const statusBox = document.getElementById('water-status');

    if (humidElem) humidElem.innerText = (humidity !== undefined ? humidity : "--") + "%";
    if (lightElem) lightElem.innerText = (light !== undefined ? light : "--") + " Lux";
    if (tempElem) tempElem.innerText = (temp !== undefined ? temp : "--") + "°C";

    // เช็คสถานะน้ำ (1 หรือ true = ขาดน้ำ)
    if (statusBox) {
        if (isWaterLow == 1 || isWaterLow === true || isWaterLow === "1") {
            statusBox.innerText = "ขาดน้ำ!";
            statusBox.className = "value status-bad";
        } else {
            statusBox.innerText = "ปกติ";
            statusBox.className = "value status-good";
        }
    }
}

// -------------------------------------------------------------------
// ส่วนการดึงข้อมูล Realtime จาก Path: farm/lastest
// -------------------------------------------------------------------
const dbRef = ref(db, 'farm/lastest'); 

onValue(dbRef, (snapshot) => {
    const data = snapshot.val();
    if (data) {
        console.log("ได้รับข้อมูลจาก farm/lastest:", data);
        updateSensorData(data.humidity, data.light, data.temp, data.water_low);
    } else {
        console.log("ไม่พบข้อมูลใน path farm/lastest");
    }
}, (error) => {
    console.error("Error reading data:", error);
});

// -------------------------------------------------------------------
// ส่วนการทำงานปุ่มกด (ส่งค่ากลับไปที่ Root)
// -------------------------------------------------------------------
const btnWater = document.getElementById('btn-water');
const btnShade = document.getElementById('btn-shade');

if (btnWater) {
    btnWater.addEventListener('click', () => {
        // ส่งค่า 1 ไปที่ pump_status
        set(ref(db, 'pump_status'), 1)
            .then(() => alert("💧 ส่งคำสั่งรดน้ำแล้ว"))
            .catch((e) => alert("Error: " + e));
    });
}

if (btnShade) {
    btnShade.addEventListener('click', () => {
        // ส่งค่า 1 ไปที่ shade_status
        set(ref(db, 'shade_status'), 1)
            .then(() => alert("🌑 ส่งคำสั่งปิดกันแสงแล้ว"))
            .catch((e) => alert("Error: " + e));
    });
}