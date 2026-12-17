# ParkirKu - Smart Parking System (Project Akhir PBO)

Aplikasi demonstrasi manajemen parkir berbasis Python, Flask, SQLite, dan prinsip Object-Oriented Programming (OOP).

## Fitur
- Dashboard kapasitas parkir, slot terisi/kosong, kendaraan aktif, dan pendapatan.
- Pendaftaran kendaraan masuk untuk Mobil dan Motor.
- Alokasi slot otomatis berdasarkan slot kosong pertama.
- E-ticket otomatis dibuat setelah kendaraan masuk dan dapat dicetak atau disimpan sebagai PDF.
- E-ticket dapat dibuka kembali dari daftar kendaraan aktif.
- Checkout langsung dari daftar kendaraan aktif tanpa mengetik ID tiket manual.
- Perhitungan biaya otomatis berdasarkan durasi parkir.
- Riwayat transaksi checkout.
- Penyimpanan data persisten menggunakan SQLite.

## Aturan tarif pada versi demonstrasi
- Mobil: Rp5.000 per jam.
- Motor: Rp3.000 per jam.
- Durasi dihitung dengan pembulatan ke atas dan minimum 1 jam. Contoh: parkir 20 menit dihitung 1 jam, sedangkan 1 jam 10 menit dihitung 2 jam.
- Kapasitas awal: 12 slot parkir.

Tarif dan kapasitas merupakan parameter simulasi proyek, bukan tarif resmi pengelola parkir tertentu.

## Kebutuhan
- Python 3.10 atau lebih baru.
- Flask 3.x.
- Browser modern.

## Menjalankan di Windows
Buka terminal di folder proyek, lalu jalankan:

```powershell
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r requirements.txt
py app.py
```

Buka `http://127.0.0.1:5000` pada browser.

Database `parking.db` dibuat otomatis saat aplikasi pertama kali dijalankan. File database tidak dimasukkan ke Git karena `.gitignore`.

## Alur e-ticket
1. Operator mendaftarkan jenis kendaraan dan nomor polisi.
2. Sistem mengalokasikan slot dan membuat e-ticket dengan ID unik.
3. Halaman e-ticket terbuka otomatis; operator dapat mencetak atau menyimpan sebagai PDF.
4. Saat kendaraan keluar, operator membuka daftar kendaraan aktif dan menekan tombol Checkout pada baris kendaraan yang sesuai.
5. Halaman bukti pembayaran menampilkan waktu keluar, durasi, dan total biaya.

## Menjalankan pengujian
Pengujian logika inti menggunakan `unittest` dan database sementara:

```powershell
py -m unittest discover -s tests -v
```

Terdapat 10 pengujian otomatis untuk tarif dan polymorphism, alokasi slot, plat aktif ganda, checkout, validasi tipe kendaraan, pengambilan e-ticket, tiket tidak ditemukan, dan kapasitas penuh.

## Struktur folder

```text
Smart_Parking_PBO/
├── app.py                  # Route Flask dan penghubung UI ke service
├── parking_core.py         # Class domain, service, repository SQLite
├── requirements.txt        # Dependensi aplikasi
├── templates/
│   ├── index.html          # Dashboard
│   └── ticket.html         # E-ticket dan bukti pembayaran
├── static/
│   └── style.css           # Tema dark dashboard responsif
├── tests/
│   └── test_parking.py     # Unit test
├── docs/
│   └── class_diagram.mmd   # Diagram class Mermaid
├── README.md
└── .gitignore
```

## Penerapan konsep OOP
1. **Abstraction:** `Vehicle` adalah abstract base class. Subclass wajib menyediakan `vehicle_type` dan `hourly_rate`.
2. **Encapsulation:** nomor polisi disimpan dalam atribut privat `__plate_number` dan diakses melalui property.
3. **Inheritance:** `Car` dan `Motorcycle` mewarisi `Vehicle`.
4. **Polymorphism:** method `calculate_fee()` memakai `hourly_rate` dari masing-masing subclass sehingga tarif kendaraan berbeda tanpa mengubah alur checkout.
5. **Composition / separation of concerns:** `ParkingService` menggunakan `ParkingRepository` untuk penyimpanan SQLite; route Flask tidak menulis SQL secara langsung.

## Diagram class
Lihat `docs/class_diagram.mmd`. File tersebut bisa dirender menggunakan Mermaid pada GitHub atau editor yang mendukung Mermaid.

## Catatan pengembangan
- Versi ini merupakan prototype akademik lokal, bukan sistem produksi.
- Belum ada autentikasi operator, pembayaran elektronik, sensor IoT, atau sinkronisasi multi-perangkat.
- Sebelum digunakan untuk operasional nyata, tambahkan autentikasi, konfigurasi secret key dari environment, pencatatan audit, backup, dan pengujian keamanan.

## Lisensi
Untuk keperluan pembelajaran dan demonstrasi akademik.
