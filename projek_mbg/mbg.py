import copy
import json
import os
from datetime import datetime
import tkinter as tk
from tkinter import messagebox, ttk
import cv2
import qrcode
from PIL import Image, ImageTk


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
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def buat_qr_kelas(data):
    """Membuat file gambar QR code untuk setiap kelas secara otomatis."""
    os.makedirs(QR_DIR, exist_ok=True)
    for nama_kelas in data.keys():
        file_path = os.path.join(QR_DIR, f"{nama_kelas.replace(' ', '_')}.png")
        if not os.path.exists(file_path):
            qr = qrcode.make(nama_kelas)
            qr.save(file_path)


class AppMBG:

    def __init__(self, root):
        self.root = root
        self.root.title("Sistem Verifikasi QR Code MBG Per Kelas")
        self.root.geometry("850x500")

        self.data = muat_data()
        buat_qr_kelas(self.data)

        self.detector = cv2.QRCodeDetector()
        self.cap = None
        self.is_scanning = False
        self.last_scanned = ""

        self.setup_gui()

    def setup_gui(self):
        
        left_frame = tk.Frame(self.root, width=400)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)

        
        right_frame = tk.Frame(self.root, width=400)
        right_frame.pack(
            side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10, pady=10
        )

       
        self.mode_var = tk.StringVar(value="ambil")

        tk.Label(
            left_frame, text="Scanner QR Code", font=("Helvetica", 14, "bold")
        ).pack(pady=5)

        mode_frame = tk.Frame(left_frame)
        mode_frame.pack(pady=4)
        tk.Radiobutton(
            mode_frame, text="Ambil MBG", variable=self.mode_var, value="ambil"
        ).pack(side=tk.LEFT, padx=8)
        tk.Radiobutton(
            mode_frame, text="Kembalikan Wadah", variable=self.mode_var, value="kembali"
        ).pack(side=tk.LEFT, padx=8)

        self.lbl_kamera = tk.Label(
            left_frame, text="Kamera Nonaktif", bg="black", fg="white"
        )
        self.lbl_kamera.pack(fill=tk.BOTH, expand=True, pady=5)

        self.btn_scan = tk.Button(
            left_frame,
            text="Buka Kamera",
            bg="#F5103D",
            fg="white",
            font=("Helvetica", 11, "bold"),
            command=self.toggle_kamera,
        )
        self.btn_scan.pack(pady=5)

      
        tk.Label(
            right_frame,
            text="Status Pengambilan MBG",
            font=("Helvetica", 14, "bold"),
        ).pack(pady=5)

        columns = ("kelas", "kuota", "status", "waktu", "waktu_kembali")
        self.tree = ttk.Treeview(right_frame, columns=columns, show="headings")
        self.tree.heading("kelas", text="Nama Kelas")
        self.tree.heading("kuota", text="Jumlah Porsi")
        self.tree.heading("status", text="Status")
        self.tree.heading("waktu", text="Waktu Ambil")
        self.tree.heading("waktu_kembali", text="Waktu Kembali")

        self.tree.column("kelas", width=85, anchor=tk.CENTER)
        self.tree.column("kuota", width=80, anchor=tk.CENTER)
        self.tree.column("status", width=105, anchor=tk.CENTER)
        self.tree.column("waktu", width=80, anchor=tk.CENTER)
        self.tree.column("waktu_kembali", width=85, anchor=tk.CENTER)

        self.tree.pack(fill=tk.BOTH, expand=True, pady=5)

        btn_reset = tk.Button(
            right_frame,
            text="Reset Status Harian",
            bg="#f44336",
            fg="white",
            font=("Helvetica", 10, "bold"),
            command=self.reset_status,
        )
        btn_reset.pack(pady=5)

        self.perbarui_tabel()

    def perbarui_tabel(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        for kelas, detail in self.data.items():
            self.tree.insert(
                "",
                tk.END,
                values=(
                    kelas,
                    f"{detail['kuota']} Porsi",
                    detail["status"],
                    detail.get("waktu", "-"),
                    detail.get("waktu_kembali", "-"),
                ),
            )

    def toggle_kamera(self):
        if not self.is_scanning:
            self.cap = cv2.VideoCapture(0)
            if not self.cap.isOpened():
                self.cap.release()
                self.cap = None
                messagebox.showerror(
                    "Kamera Tidak Tersedia",
                    "Kamera tidak terdeteksi atau sedang dipakai aplikasi lain.",
                )
                return
            self.is_scanning = True
            self.btn_scan.config(text="Tutup Kamera", bg="#f44336")
            self.proses_kamera()
        else:
            self.hentikan_kamera()

    def hentikan_kamera(self):
        self.is_scanning = False
        if self.cap:
            self.cap.release()
        self.lbl_kamera.config(image="", text="Kamera Nonaktif")
        self.btn_scan.config(text="Buka Kamera", bg="#2196F3")

    def proses_kamera(self):
        if self.is_scanning and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                data_qr, bbox, _ = self.detector.detectAndDecode(frame)
                if data_qr and data_qr != self.last_scanned:
                    self.last_scanned = data_qr
                    self.proses_qr(data_qr)

                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                img = Image.fromarray(frame_rgb)
                img = img.resize((380, 260))
                imgtk = ImageTk.PhotoImage(image=img)
                self.lbl_kamera.imgtk = imgtk
                self.lbl_kamera.config(image=imgtk)

            self.root.after(20, self.proses_kamera)

    def proses_qr(self, nama_kelas):
        nama_kelas = str(nama_kelas).strip()
        if nama_kelas not in self.data:
            messagebox.showerror(
                "QR Tidak Dikenal",
                f"Kode QR '{nama_kelas}' tidak terdaftar di sistem.",
            )
            self.root.after(3000, self.reset_last_scanned)
            return

        status_sekarang = self.data[nama_kelas]["status"]
        waktu_sekarang = datetime.now().strftime("%H:%M:%S")
        mode = self.mode_var.get()

        if mode == "ambil":
            if status_sekarang in ("Sudah Ambil", "Sudah Kembali"):
                waktu_ambil = self.data[nama_kelas].get("waktu", "-")
                messagebox.showwarning(
                    "Peringatan Double Claim",
                    f"Kelas {nama_kelas} SUDAH mengambil jatah MBG hari ini ({waktu_ambil})!",
                )
            else:
                self.data[nama_kelas]["status"] = "Sudah Ambil"
                self.data[nama_kelas]["waktu"] = waktu_sekarang
                simpan_data(self.data)
                self.perbarui_tabel()
                messagebox.showinfo(
                    "Berhasil",
                    f"Pengambilan MBG untuk {nama_kelas} ({self.data[nama_kelas]['kuota']} porsi) BERHASIL pada {waktu_sekarang}!",
                )
        else:
            if status_sekarang == "Belum Ambil":
                messagebox.showerror(
                    "Gagal Kembali",
                    f"Kelas {nama_kelas} BELUM mengambil MBG hari ini.",
                )
            elif status_sekarang == "Sudah Kembali":
                waktu_kembali = self.data[nama_kelas].get("waktu_kembali", "-")
                messagebox.showwarning(
                    "Peringatan Double Return",
                    f"Wadah MBG kelas {nama_kelas} SUDAH dikembalikan hari ini ({waktu_kembali})!",
                )
            else:
                self.data[nama_kelas]["status"] = "Sudah Kembali"
                self.data[nama_kelas]["waktu_kembali"] = waktu_sekarang
                simpan_data(self.data)
                self.perbarui_tabel()
                messagebox.showinfo(
                    "Berhasil",
                    f"Pengembalian wadah MBG untuk {nama_kelas} BERHASIL pada {waktu_sekarang}!",
                )

        # Reset penanda scan setelah 3 detik
        self.root.after(3000, self.reset_last_scanned)

    def reset_last_scanned(self):
        self.last_scanned = ""

    def reset_status(self):
        if messagebox.askyesno(
            "Konfirmasi Reset",
            "Reset semua status kelas menjadi 'Belum Ambil' untuk hari baru?",
        ):
            for kelas in self.data:
                self.data[kelas]["status"] = "Belum Ambil"
                self.data[kelas]["waktu"] = "-"
                self.data[kelas]["waktu_kembali"] = "-"
            simpan_data(self.data)
            self.perbarui_tabel()


if __name__ == "__main__":
    root = tk.Tk()
    app = AppMBG(root)
    root.mainloop()