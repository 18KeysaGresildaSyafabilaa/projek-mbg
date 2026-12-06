import copy
import json
import os
from datetime import datetime
from flask import Flask, jsonify, render_template, request, send_from_directory
import qrcode

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "data_mbg_kelas.json")
QR_DIR = os.path.join(BASE_DIR, "qr_kelas")

DATA_AWAL = {
    "X TKJ 1": {"kuota": 36, "status": "Belum Ambil", "waktu": "-", "waktu_kembali": "-"},
    "X TKJ 2": {"kuota": 36, "status": "Belum Ambil", "waktu": "-", "waktu_kembali": "-"},
    "XI TKJ 1": {"kuota": 37, "status": "Belum Ambil", "waktu": "-", "waktu_kembali": "-"},
    "XI TKJ 2": {"kuota": 37, "status": "Belum Ambil", "waktu": "-", "waktu_kembali": "-"},
    "XII TKJ 1": {"kuota": 34, "status": "Belum Ambil", "waktu": "-", "waktu_kembali": "-"},
    "XII TKJ 2": {"kuota": 35, "status": "Belum Ambil", "waktu": "-", "waktu_kembali": "-"},
}


def muat_data():
    """Membaca data distribusi MBG dari file JSON atau membuat data awal."""
    if not os.path.exists(DB_FILE):
        data_awal = copy.deepcopy(DATA_AWAL)
        simpan_data(data_awal)
        return data_awal

    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        data = copy.deepcopy(DATA_AWAL)
        simpan_data(data)
        return data

    for info in data.values():
        info.setdefault("status", "Belum Ambil")
        info.setdefault("waktu", "-")
        info.setdefault("waktu_kembali", "-")
    return data


def simpan_data(data):
    """Menyimpan data distribusi MBG ke file JSON."""
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def buat_qr_kelas(data):
    """Membuat gambar QR Code otomatis untuk setiap kelas jika belum ada."""
    os.makedirs(QR_DIR, exist_ok=True)
    for nama_kelas in data.keys():
        file_path = os.path.join(QR_DIR, f"{nama_kelas.replace(' ', '_')}.png")
        if not os.path.exists(file_path):
            qr = qrcode.make(nama_kelas)
            qr.save(file_path)


def hitung_ringkasan(data):
    """Menghitung ringkasan status pengambilan dan pengembalian wadah MBG."""
    total_kelas = len(data)
    sudah_ambil = sum(
        1
        for info in data.values()
        if info.get("status") in ("Sudah Ambil", "Sudah Kembali")
    )
    sudah_kembali = sum(
        1 for info in data.values() if info.get("status") == "Sudah Kembali"
    )
    belum_ambil = total_kelas - sudah_ambil
    total_porsi = sum(info.get("kuota", 0) for info in data.values())
    porsi_terambil = sum(
        info.get("kuota", 0)
        for info in data.values()
        if info.get("status") in ("Sudah Ambil", "Sudah Kembali")
    )
    return {
        "total_kelas": total_kelas,
        "sudah_ambil": sudah_ambil,
        "sudah_kembali": sudah_kembali,
        "belum_ambil": belum_ambil,
        "total_porsi": total_porsi,
        "porsi_terambil": porsi_terambil,
    }


@app.route("/")
def index():
    data = muat_data()
    buat_qr_kelas(data)
    kelas_list = [
        {
            "nama": kelas,
            "kuota": info.get("kuota", 0),
            "status": info.get("status", "Belum Ambil"),
            "waktu": info.get("waktu", "-"),
            "waktu_kembali": info.get("waktu_kembali", "-"),
            "qr_file": f"{kelas.replace(' ', '_')}.png",
        }
        for kelas, info in data.items()
    ]
    ringkasan = hitung_ringkasan(data)
    return render_template(
        "index.html", data=data, kelas_list=kelas_list, ringkasan=ringkasan
    )


@app.route("/qr/<path:filename>")
def serve_qr(filename):
    """Menyajikan file gambar QR Code kelas dari folder qr_kelas."""
    return send_from_directory(QR_DIR, filename)


def proses_ambil(data, nama_kelas, waktu_sekarang):
    """Memproses transaksi pengambilan jatah MBG untuk sebuah kelas."""
    status_sekarang = data[nama_kelas]["status"]
    if status_sekarang == "Sudah Ambil":
        waktu_ambil = data[nama_kelas].get("waktu", "-")
        return {
            "status": "warning",
            "message": f"Peringatan Double Claim: Kelas {nama_kelas} SUDAH mengambil jatah MBG hari ini ({waktu_ambil}).",
        }, 200

    if status_sekarang == "Sudah Kembali":
        waktu_ambil = data[nama_kelas].get("waktu", "-")
        waktu_kembali = data[nama_kelas].get("waktu_kembali", "-")
        return {
            "status": "warning",
            "message": f"Kelas {nama_kelas} sudah mengambil ({waktu_ambil}) dan sudah mengembalikan wadah ({waktu_kembali}) hari ini.",
        }, 200

    data[nama_kelas]["status"] = "Sudah Ambil"
    data[nama_kelas]["waktu"] = waktu_sekarang
    simpan_data(data)
    return {
        "status": "success",
        "message": f"Pengambilan MBG untuk {nama_kelas} ({data[nama_kelas]['kuota']} porsi) BERHASIL pada {waktu_sekarang}!",
        "data": data,
    }, 200


def proses_kembali(data, nama_kelas, waktu_sekarang):
    """Memproses transaksi pengembalian wadah/ompreng MBG untuk sebuah kelas."""
    status_sekarang = data[nama_kelas]["status"]
    if status_sekarang == "Belum Ambil":
        return {
            "status": "error",
            "message": f"Gagal Kembali: Kelas {nama_kelas} BELUM mengambil MBG hari ini.",
        }, 400

    if status_sekarang == "Sudah Kembali":
        waktu_kembali = data[nama_kelas].get("waktu_kembali", "-")
        return {
            "status": "warning",
            "message": f"Peringatan Double Return: Wadah MBG kelas {nama_kelas} SUDAH dikembalikan hari ini ({waktu_kembali}).",
        }, 200

    data[nama_kelas]["status"] = "Sudah Kembali"
    data[nama_kelas]["waktu_kembali"] = waktu_sekarang
    simpan_data(data)
    return {
        "status": "success",
        "message": f"Pengembalian wadah MBG untuk {nama_kelas} ({data[nama_kelas]['kuota']} wadah) BERHASIL pada {waktu_sekarang}!",
        "data": data,
    }, 200


@app.route("/api/scan", methods=["POST"])
def api_scan():
    payload = request.get_json(silent=True) or {}
    nama_kelas = str(payload.get("kelas", "")).strip()
    mode = str(payload.get("mode", "ambil")).strip().lower()

    if mode not in ("ambil", "kembali"):
        return jsonify({
            "status": "error",
            "message": "Mode transaksi tidak valid. Gunakan 'ambil' atau 'kembali'.",
        }), 400

    if not nama_kelas:
        return jsonify({
            "status": "error",
            "message": "Input kosong: kode QR atau nama kelas tidak boleh kosong.",
        }), 400

    data = muat_data()

    if nama_kelas not in data:
        return jsonify({
            "status": "error",
            "message": f"Kode QR '{nama_kelas}' tidak terdaftar di sistem.",
        }), 404

    waktu_sekarang = datetime.now().strftime("%H:%M:%S")
    if mode == "ambil":
        hasil, kode_http = proses_ambil(data, nama_kelas, waktu_sekarang)
    else:
        hasil, kode_http = proses_kembali(data, nama_kelas, waktu_sekarang)
    return jsonify(hasil), kode_http


@app.route("/api/reset", methods=["POST"])
def api_reset():
    data = muat_data()
    for kelas in data:
        data[kelas]["status"] = "Belum Ambil"
        data[kelas]["waktu"] = "-"
        data[kelas]["waktu_kembali"] = "-"
    simpan_data(data)

    return jsonify({
        "status": "success",
        "message": "Semua status kelas berhasil direset menjadi 'Belum Ambil'.",
        "data": data,
    })


if __name__ == "__main__":
    app.run(debug=True)