# Project Report — Auto EDA Insight Dashboard

> Template laporan proyek. Lengkapi bagian yang ditandai _[isi di sini]_.

---

## 1. Cover / Identitas
- **Judul Proyek:** Auto EDA Insight Dashboard
- **Nama / NIM:** _[isi di sini]_
- **Mata Kuliah / Kelas:** _[isi di sini]_
- **Dosen Pengampu:** _[isi di sini]_
- **Tanggal:** _[isi di sini]_

---

## 2. Pendahuluan

### 2.1 Latar Belakang
_[Jelaskan mengapa proses EDA manual memakan waktu dan bagaimana otomatisasi
membantu — 1–2 paragraf.]_

### 2.2 Rumusan Masalah
- Bagaimana mengotomatiskan analisis statistik deskriptif pada dataset?
- Bagaimana menyajikan visualisasi dan insight secara otomatis?

### 2.3 Tujuan
- Membangun aplikasi web untuk EDA otomatis.
- Menyediakan statistik, visualisasi, insight, dan ekspor laporan.

---

## 3. Tinjauan / Dasar Teori
_[Ringkas teori: statistik deskriptif (mean, median, modus, std, skewness,
kurtosis), metode IQR untuk outlier, PCA & KMeans, analisis time-series
(trend, seasonality, fluctuation, anomaly).]_

---

## 4. Metodologi & Arsitektur Sistem

### 4.1 Arsitektur
Aplikasi menggunakan **Flask** dengan dashboard server-rendered. Lapisan
layanan dipecah menjadi modul-modul dengan tanggung jawab tunggal yang
diorkestrasi oleh `analysis_service.py`:

| Modul | Tanggung jawab |
|-------|----------------|
| `preprocessing.py` | load data, info dataset, preview, cleaning |
| `descriptive_stats.py` | statistik numerik |
| `categorical_analysis.py` | statistik kategorikal |
| `visualization.py` | data untuk grafik |
| `time_series.py` | deteksi datetime + analisis time-series |
| `insight_generator.py` | insight otomatis (termasuk time-series) |
| `export_report.py` | dashboard HTML + helper ekspor + PDF |

### 4.2 Alur Data
Upload → Load (`preprocessing.load_dataframe`) → Analisis
(`analysis_service.full_analysis`) → Tampilkan di dashboard → Ekspor
(PDF / Excel / JSON / HTML).

### 4.3 Teknologi
_[Sebutkan: Flask, pandas, numpy, scipy, scikit-learn, matplotlib, reportlab.]_

---

## 5. Implementasi

### 5.1 Fitur Utama
- Upload dataset (CSV/XLSX/JSON/TXT)
- Statistik numerik & kategorikal
- Visualisasi (histogram, korelasi, PCA, dsb.)
- Insight otomatis + analisis time-series
- Data cleaning
- Ekspor PDF, Excel, JSON, dan HTML Dashboard

### 5.2 Cuplikan Hasil
_[Sisipkan screenshot dari folder `docs/screenshots/`.]_

| Tampilan | Gambar |
|----------|--------|
| Dashboard | `screenshots/01_dashboard.png` |
| Statistik | `screenshots/02_statistics.png` |
| Visualisasi | `screenshots/03_visualizations.png` |
| Insight | `screenshots/04_insights.png` |
| Laporan/Ekspor | `screenshots/05_reports.png` |

---

## 6. Pengujian

Pengujian unit menggunakan `unittest` (kompatibel `pytest`):

```bash
python -m unittest discover -s tests -v
```

| Berkas Tes | Cakupan |
|------------|---------|
| `test_upload.py` | load CSV & XLSX |
| `test_statistics.py` | statistik numerik & kategorikal |
| `test_visualization.py` | data grafik + keberadaan berkas output |

**Hasil:** _[isi: jumlah tes lulus, mis. "15 tests, OK"]_

---

## 7. Kesimpulan & Saran
_[Ringkas apa yang dicapai dan rencana pengembangan: model prediktif,
dukungan database lain, dsb.]_

---

## 8. Referensi
_[Daftar pustaka / dokumentasi pustaka yang digunakan.]_
