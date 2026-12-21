import urequests
import os
import time
import machine

GITHUB_RAW = "https://raw.githubusercontent.com/naufal24trjt-del/iot-smart-plant/main/"

def cek_update():
    print("Memeriksa pembaruan OTA...")

    try:
        # Membaca versi terbaru dari GitHub
        response = urequests.get(GITHUB_RAW + "version.txt")
        versi_baru = response.text.strip()
        response.close()

        # Membaca versi lokal
        try:
            with open("version.txt", "r") as file:
                versi_lokal = file.read().strip()
        except:
            versi_lokal = "1.0"

        print("Versi lokal:", versi_lokal)
        print("Versi GitHub:", versi_baru)

        if versi_baru != versi_lokal:
            print("Pembaruan ditemukan!")

            response = urequests.get(GITHUB_RAW + "main.py")
            kode_baru = response.text
            response.close()

            # Simpan program baru
            with open("main_new.py", "w") as file:
                file.write(kode_baru)

            # Ganti program utama
            try:
                os.remove("main_old.py")
            except:
                pass

            os.rename("main.py", "main_old.py")
            os.rename("main_new.py", "main.py")

            with open("version.txt", "w") as file:
                file.write(versi_baru)

            print("OTA berhasil!")
            print("ESP32 akan restart...")
            time.sleep(2)
            machine.reset()

        else:
            print("Program sudah versi terbaru.")

    except Exception as e:
        print("OTA gagal:", e)
