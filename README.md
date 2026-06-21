# Auto EDA Insight Dashboard

Dashboard analisis data eksploratif (EDA) otomatis berbasis **Flask** dengan tampilan
modern (gaya Power BI / Metabase / AdminLTE): sidebar + topbar, dark/light mode, dan
visualisasi interaktif memakai Plotly. Semua statistik dan grafik dihitung dari
**data asli** yang Anda unggah (tidak ada data simulasi).

## Fitur

- **Upload Dataset** — CSV, Excel (.xlsx/.xls), JSON, TXT.
- **Data Preview**
  - *Preview Data*: Rows, Columns, Missing Values, Duplicate Rows, tabel dataset, dan View Full Dataset.
  - *Data Cleaning*: Fill Missing (Mean / Median / Mode), Drop Missing, Remove Duplicate, Remove Outlier (IQR), Convert Data Type.
- **Numerical Statistics** — mean, median, modus, std, varians, min/max, skewness, kurtosis, outlier (IQR), uji normalitas (Shapiro).
- **Categorical Statistics** — jumlah kategori unik, modus, frekuensi.
- **Visualisasi** (data nyata): Univariate, Bivariate (dengan garis regresi), Multivariate (correlation heatmap + pairplot), Time Series (dengan moving average).
- **Insight Generator** — ringkasan otomatis temuan utama dataset.
- **PDF Report** — Dataset Information, Statistics, Visualizations, Insights, Conclusion.
- **Download Dataset** — Original CSV, Cleaned CSV, Excel (multi-sheet), JSON.
- **User Authentication** — register, login, logout (password di-hash dengan Werkzeug, SQLite).
- **Profile Settings** — tab Profile (Full Name, Email, Profile Photo), Security (ganti password), Preferences (tema). Foto profil tampil di topbar; jika belum ada, memakai avatar default.

## Cara Menjalankan

```bash
# 1. (opsional) buat virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. install dependensi
pip install -r requirements.txt

# 3. jalankan aplikasi
python app.py
```

Buka browser ke **http://localhost:5000**.

### Akun Demo

| Email             | Password  | Role          |
|-------------------|-----------|---------------|
| demo@autoeda.id   | demo123   | Administrator |

Anda juga bisa membuat akun baru lewat halaman **Register**.

## Struktur Proyek

```
AUTO_EDA_INSIGHT_REVISED/
├── app.py                       # Aplikasi Flask (routing + API)
├── requirements.txt
├── backend/
│   ├── database/
│   │   └── auth_db.py           # SQLite users.db + autentikasi
│   └── services/
│       ├── analysis_service.py  # statistik & data grafik (data asli)
│       ├── cleaning_service.py  # operasi data cleaning
│       └── report_service.py    # generator PDF (reportlab + matplotlib)
├── frontend/
│   ├── templates/               # dashboard, login, register, settings
│   └── static/                  # css, js (charts.js, dashboard.js), images, uploads/avatars
├── data/                        # raw / cleaned / processed
├── database/                    # users.db (dibuat otomatis)
└── outputs/                     # reports (PDF) & exported_files
```

## Catatan Teknis

- Dataset aktif disimpan per-user di `data/cleaned/work_<user_id>.csv`; setiap operasi
  cleaning memperbarui file kerja ini dan menghitung ulang statistik.
- Semua grafik mengambil data nyata lewat endpoint `/api/chart/...` (tidak ada `Math.random`).
- Kompatibel dengan pandas 2.x dan 3.x (deteksi kolom datetime memakai API pandas native).
