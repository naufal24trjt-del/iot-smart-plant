
# ==========================================
# UAS PRAKTIKUM IoT
# SISTEM PENYIRAMAN TANAMAN OTOMATIS
# ESP32 + WIFI + MQTT EMQX + NODE-RED
# ==========================================

from machine import Pin, ADC, PWM, time_pulse_us
import network
import time
import ujson
from umqtt.simple import MQTTClient

# ==========================================
# 1. KONFIGURASI PIN
# ==========================================

soil = ADC(Pin(34))
soil.atten(ADC.ATTN_11DB)
soil.width(ADC.WIDTH_12BIT)

trig = Pin(5, Pin.OUT)
echo = Pin(18, Pin.IN)

led = Pin(2, Pin.OUT)

# BUZZER GPIO 26
buzzer = PWM(Pin(26))
buzzer.freq(2000)
buzzer.duty_u16(0)

# ==========================================
# 2. KONFIGURASI WIFI
# ==========================================

WIFI_SSID = "Wokwi-GUEST"
WIFI_PASSWORD = ""

# ==========================================
# 3. KONFIGURASI MQTT EMQX
# ==========================================

MQTT_BROKER = "broker.emqx.io"
MQTT_PORT = 1883

MQTT_CLIENT_ID = "ESP32_UAS_IOT"

NIM = "2420304020"

TOPIC_TELEMETRY = "trjt/uas/" + NIM + "/telemetry"
TOPIC_POMPA = "trjt/uas/" + NIM + "/pompa"
TOPIC_CONTROL = "trjt/uas/" + NIM + "/control/buzzer"

# ==========================================
# 4. VARIABEL SISTEM
# ==========================================

tinggi_tanaman = 0
pompa_status = False
buzzer_status = False

manual_buzzer_until = None

client = None

# ==========================================
# 5. KONEKSI WIFI
# (DIKEMBALIKAN KE PROGRAM AWAL)
# ==========================================

def koneksi_wifi():

    wifi = network.WLAN(network.STA_IF)
    wifi.active(True)

    if not wifi.isconnected():

        print("Menghubungkan ke WiFi...")

        wifi.connect(WIFI_SSID, WIFI_PASSWORD)

        timeout = 20
        mulai = time.time()

        while not wifi.isconnected():

            if time.time() - mulai > timeout:
                print("WiFi gagal terhubung")
                return False

            time.sleep(0.5)

    print("WiFi berhasil terhubung!")
    print("IP Address:", wifi.ifconfig()[0])

    return True


# ==========================================
# 6. KONTROL OUTPUT BUZZER
# ==========================================

def update_buzzer():

    global buzzer_status
    global manual_buzzer_until

    manual_aktif = False

    if manual_buzzer_until is not None:

        sekarang = time.ticks_ms()

        if time.ticks_diff(
            manual_buzzer_until, sekarang
        ) > 0:

            manual_aktif = True

        else:

            manual_buzzer_until = None
            print("Waktu manual selesai!")

    # Otomatis atau manual
    buzzer_status = pompa_status or manual_aktif

    if buzzer_status:
        buzzer.duty_u16(32768)
    else:
        buzzer.duty_u16(0)


# ==========================================
# 7. MENERIMA PERINTAH NODE-RED
# ==========================================

def terima_perintah(topic, pesan):

    global manual_buzzer_until

    print("--------------------------------")
    print("Perintah MQTT diterima!")
    print("Topic:", topic)
    print("Pesan:", pesan)

    if pesan == b"true":

        manual_buzzer_until = time.ticks_add(
            time.ticks_ms(), 10000
        )

        print("BUZZER MANUAL HIDUP")
        print("Durasi: 10 detik")

    elif pesan == b"false":

        manual_buzzer_until = None

        print("BUZZER MANUAL DIMATIKAN")

    else:

        print("Perintah tidak dikenali")

    update_buzzer()


# ==========================================
# 8. KONEKSI MQTT
# (METODE ASLI + SUBSCRIBE)
# ==========================================

def koneksi_mqtt():

    global client

    try:

        client = MQTTClient(
            client_id=MQTT_CLIENT_ID,
            server=MQTT_BROKER,
            port=MQTT_PORT,
            keepalive=60
        )

        # Tambahan: callback MQTT
        client.set_callback(terima_perintah)

        client.connect()

        # Tambahan: subscribe perintah Node-RED
        client.subscribe(TOPIC_CONTROL)

        print("Berhasil terhubung ke EMQX!")
        print("Broker:", MQTT_BROKER)
        print("Subscribe:", TOPIC_CONTROL)

        return True

    except Exception as e:

        print("Koneksi MQTT gagal:", e)

        client = None
        return False


# ==========================================
# 9. MEMBACA KELEMBAPAN
# ==========================================

def baca_kelembapan():

    nilai_adc = soil.read()

    persen = int((nilai_adc / 4095) * 100)

    persen = max(0, min(100, persen))

    return persen


# ==========================================
# 10. MEMBACA TINGGI TANAMAN
# ==========================================

def baca_tinggi_tanaman():

    trig.off()
    time.sleep_us(2)

    trig.on()
    time.sleep_us(10)
    trig.off()

    try:

        durasi = time_pulse_us(echo, 1, 30000)

        if durasi < 0:
            return None

        jarak = (durasi * 0.0343) / 2

        tinggi = 50 - jarak

        tinggi = max(0, min(50, tinggi))

        return round(tinggi, 1)

    except:

        return None


# ==========================================
# 11. MENENTUKAN THRESHOLD
# ==========================================

def tentukan_threshold(tinggi):

    if tinggi < 10:
        return 65, 75

    elif tinggi < 20:
        return 55, 65

    elif tinggi < 30:
        return 45, 55

    else:
        return 40, 50


# ==========================================
# 12. KONTROL BUZZER OTOMATIS
# ==========================================

def kontrol_pompa(kelembapan, threshold_on,
                  threshold_off):

    global pompa_status

    if kelembapan < threshold_on:

        pompa_status = True

    elif kelembapan >= threshold_off:

        pompa_status = False

    update_buzzer()


# ==========================================
# 13. MENGIRIM DATA MQTT
# ==========================================

def kirim_mqtt(kelembapan, tinggi,
               threshold_on, threshold_off):

    global client

    if client is None:
        return

    try:

        data = {
            "nim": NIM,
            "kelembapan": kelembapan,
            "tinggi_tanaman": tinggi,
            "status_pompa": pompa_status,
            "threshold_on": threshold_on,
            "threshold_off": threshold_off
        }

        payload = ujson.dumps(data)

        client.publish(
            TOPIC_TELEMETRY,
            payload.encode()
        )

        print("Data berhasil dikirim ke MQTT!")
        print("Payload:", payload)

    except Exception as e:

        print("Gagal mengirim MQTT:", e)

        try:
            client.disconnect()
        except:
            pass

        client = None


# ==========================================
# 14. PROGRAM UTAMA
# ==========================================

print("===================================")
print(" SISTEM PENYIRAMAN TANAMAN IoT")
print("===================================")

led.off()
buzzer.duty_u16(0)

# Koneksi awal WiFi
while not koneksi_wifi():
    time.sleep(3)
import ota
ota.cek_update()
# Koneksi awal MQTT
while not koneksi_mqtt():
    time.sleep(3)

waktu_kirim = time.ticks_ms()
waktu_led = time.ticks_ms()

# ==========================================
# 15. LOOP UTAMA
# ==========================================

while True:

    try:

        # Pastikan WiFi tetap terhubung
        wifi = network.WLAN(network.STA_IF)

        if not wifi.isconnected():

            print("WiFi terputus, menghubungkan ulang...")

            client = None

            while not koneksi_wifi():
                time.sleep(3)

        # Pastikan MQTT tetap terhubung
        if client is None:

            while not koneksi_mqtt():
                time.sleep(3)

        # Tambahan: periksa pesan MQTT
        try:

            client.check_msg()

        except Exception as e:

            print("MQTT terputus:", e)

            try:
                client.disconnect()
            except:
                pass

            client = None

        # Periksa timer buzzer
        update_buzzer()

        # Membaca sensor
        kelembapan = baca_kelembapan()

        tinggi = baca_tinggi_tanaman()

        if tinggi is not None:
            tinggi_tanaman = tinggi

        # Menentukan threshold
        threshold_on, threshold_off = (
            tentukan_threshold(tinggi_tanaman)
        )

        # Kontrol otomatis buzzer
        kontrol_pompa(
            kelembapan,
            threshold_on,
            threshold_off
        )

        sekarang = time.ticks_ms()

        # LED berkedip setiap 1 detik
        if time.ticks_diff(sekarang, waktu_led) >= 1000:

            led.value(not led.value())

            waktu_led = sekarang

        # Kirim MQTT setiap 3 detik
        if time.ticks_diff(sekarang, waktu_kirim) >= 3000:

            kirim_mqtt(
                kelembapan,
                tinggi_tanaman,
                threshold_on,
                threshold_off
            )

            waktu_kirim = time.ticks_ms()

        # Serial Monitor
        print("--------------------------------")
        print("Kelembapan:", kelembapan, "%")
        print("Tinggi:", tinggi_tanaman, "cm")
        print("Threshold ON:", threshold_on, "%")
        print("Threshold OFF:", threshold_off, "%")

        print(
            "Status Pompa:",
            "HIDUP" if pompa_status else "MATI"
        )

        print(
            "Status Buzzer:",
            "HIDUP" if buzzer_status else "MATI"
        )

        time.sleep(0.2)

    except Exception as e:

        print("Terjadi kesalahan:", e)
        time.sleep(2)
