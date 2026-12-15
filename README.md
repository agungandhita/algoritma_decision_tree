# SIMONSEM — Sistem Monitoring Kebutuhan Pendampingan Sosial dan Emosional Siswa

SIMONSEM adalah aplikasi web berbasis Flask dan MySQL yang digunakan untuk memantau kebutuhan pendampingan sosial dan emosional siswa di **SMK Plus Khoiriyah Hasyim Tebuireng** dengan metode klasifikasi **Decision Tree C4.5**.

---

## Fitur Utama Berdasarkan Peran

1. **Administrator (`admin`)**
   - Manajemen CRUD akun pengguna (tambah, lihat, ubah, aktif/nonaktif, dan hapus akun).
   - Manajemen data siswa (dengan anonimisasi kode siswa), master kelas, dan periode pemantauan akhir semester.
   - Pemantauan kelengkapan data dan rekam jejak aktivitas (*Audit Trail*).

2. **Guru Bimbingan Konseling (`guru_bk`)**
   - Input, revisi, dan impor data penilaian 12 indikator (4 aspek: *Interaksi Sosial*, *Regulasi Emosi*, *Empati*, *Kerja Sama*).
   - Melihat visualisasi pohon keputusan C4.5, perhitungan *Entropy*, *Information Gain*, *Split Information*, *Gain Ratio*, serta aturan **JIKA–MAKA**.
   - Evaluasi kesesuaian model dengan dataset menggunakan *Confusion Matrix* dan pengecekan per siswa pada data uji.
   - Melihat catatan pengamatan dari wali kelas dan mencetak laporan PDF/Excel.

3. **Wali Kelas (`wali_kelas`)**
   - Melihat daftar siswa khusus pada kelas yang diampu.
   - Mengisi dan melihat riwayat pengamatan perilaku siswa per periode.
   - Melihat ringkasan hasil klasifikasi siswa di kelasnya.

4. **Kepala Sekolah (`kepala_sekolah`)**
   - Melihat dashboard agregat (jumlah dan persentase siswa kategori *Baik* dan *Perlu Pendampingan*, distribusi per kelas dan per periode) tanpa menampilkan nama maupun catatan konseling individual.
   - Mengunduh laporan agregat dalam format PDF dan Excel.

---

## Metode & Pembagian Data (C4.5 + Rumus Slovin)

- **Populasi Data**: 200 siswa.
- **Pembagian Data (Rumus Slovin, batas kesalahan 5%)**:
  $$n = \frac{200}{1 + 200 \times (0.05)^2} = \frac{200}{1.5} \approx 133.33 \rightarrow 134 \text{ data latih}$$
  - **Data Latih**: 134 data.
  - **Data Uji**: $200 - 134 - 5 \text{ (data simulasi)} = 61$ data (diprioritaskan dari Angkatan 2025).
  - **Data Simulasi**: 5 baris pertama dataset asli (`S001`–`S005`) disisihkan khusus untuk mencoba prediksi C4.5. Tidak masuk data latih maupun uji (hanya 195 data dipakai latih + uji). Kelimanya tetap tampil di menu Penilaian Guru BK (badge *Simulasi*, filter *Jenis Data*, tombol ▶ untuk prediksi).
- **Persistensi Model**: Model C4.5 yang telah dilatih disimpan dalam format `.joblib` pada `app/ml/models/` (folder kode, tidak ditampilkan maupun dapat diunduh dari web).
- **Evaluasi**: Menggunakan *Confusion Matrix* dan akurasi untuk menguji kecocokan sistem terhadap dataset.
- **Periode Monitoring**: Tahunan (bukan bulanan/semesteran). Pencatatan dimulai **tahun 2026**: penilaian angkatan 2025 dilakukan pada akhir semester genap 2026 (kode periode `2026`).

---

## Fungsi Skrip di Folder `scripts/`

| File | Fungsi |
| :--- | :--- |
| `scripts/migrasi_pengamatan_indikator.py` | Migrasi non-destruktif: menambah kolom 12 indikator & prediksi C4.5 ke tabel `pengamatan` (wajib dijalankan sekali pada database lama). |
| `scripts/seed.py` | Inisialisasi skema tabel, akun demo, master kelas, periode akhir semester, impor dataset awal, dan pelatihan model C4.5 (`.joblib`). |
| `scripts/backup_db.py` | Membuat snapshot cadangan database dalam format JSON ke folder `backups/`. |
| `scripts/test_c45.py` | Verifikasi perhitungan matematis *Entropy*, *Gain Ratio*, dan aturan pohon C4.5 pada 5 data simulasi. |
| `scripts/test_app.py` | Pengujian integrasi dasar aplikasi Flask, koneksi MySQL, autentikasi, dan ekspor laporan. |
| `scripts/test_rbac_security.py` | Pengujian kontrol akses (*Role-Based Access Control*) untuk 4 peran dan proteksi IDOR. |
| `scripts/test_ui_consistency.py` | Pengujian konsistensi antarmuka dan ketersediaan elemen pada setiap halaman peran. |

---

## Panduan Instalasi

### 1. Prasyarat
- Python 3.11+
- MySQL 8.0+
- Git

### 2. Clone Repository & Setup Environment
```bash
git clone <url-repository>
cd algoritma
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Konfigurasi `.env`
Salin berkas `.env.example` menjadi `.env`, lalu sesuaikan koneksi database dan kunci keamanan:
```bash
cp .env.example .env
```
Contoh isi `.env`:
```env
FLASK_ENV=development
SECRET_KEY=ganti-dengan-secret-key-acak
WTF_CSRF_SECRET_KEY=ganti-dengan-csrf-key-acak
DATABASE_URL=mysql+pymysql://root:@127.0.0.1:3306/algoritma?charset=utf8mb4
```

### 4. Persiapan Database (Contoh Data)
Buat database `algoritma` di MySQL, lalu impor berkas contoh `database/simonsem_sample.sql`:
```bash
mysql -u root -e "CREATE DATABASE IF NOT EXISTS algoritma CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mysql -u root algoritma < database/simonsem_sample.sql
```
*(Berkas `database/simonsem_sample.sql` berisi struktur tabel lengkap dan data contoh anonim; tidak berisi data asli siswa maupun password asli).*

### 5. Menjalankan Aplikasi
```bash
python run.py
```
Buka browser pada alamat `http://127.0.0.1:5000`.

### Akun Demo (dari `database/simonsem_sample.sql`)
Seluruh akun demo menggunakan password: `Demo12345!`
- **Admin**: `admin`
- **Guru BK**: `gurubk`
- **Wali Kelas**: `walikelas1`
- **Kepala Sekolah**: `kepsek`
