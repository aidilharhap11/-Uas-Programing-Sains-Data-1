# Presentation Outline — Auto EDA Insight Dashboard

> Kerangka presentasi (±10–12 menit). Sesuaikan jumlah slide dengan kebutuhan.

---

## Slide 1 — Judul
- Auto EDA Insight Dashboard
- Nama / NIM · Mata Kuliah · Dosen Pengampu
- Tanggal presentasi

## Slide 2 — Latar Belakang & Masalah
- EDA manual lambat, berulang, dan rawan inkonsistensi.
- Kebutuhan: satu alat untuk statistik + visualisasi + insight + ekspor.

## Slide 3 — Tujuan Proyek
- Otomatiskan statistik deskriptif (numerik & kategorikal).
- Hasilkan visualisasi dan insight otomatis.
- Sediakan data cleaning dan ekspor laporan (PDF / Excel / JSON / HTML).

## Slide 4 — Tech Stack
- Backend: Flask, pandas, numpy, scipy, scikit-learn
- Pelaporan: matplotlib, reportlab
- Penyimpanan: SQLite
- Frontend: Jinja2 templates + dashboard SPA

## Slide 5 — Arsitektur Sistem
- Diagram alur: Upload → Load → Analisis → Dashboard → Ekspor
- `analysis_service.py` sebagai **orchestrator** yang merangkai modul:
  preprocessing · descriptive_stats · categorical_analysis · visualization ·
  time_series · insight_generator · export_report
- Tekankan: tiap modul punya tanggung jawab tunggal (clean architecture).

## Slide 6 — Demo 1: Upload & Statistik
- Screenshot: `screenshots/02_statistics.png`
- Tunjukkan statistik numerik (mean, median, std, outlier IQR, normality)
  dan kategorikal (unique, mode, missing).

## Slide 7 — Demo 2: Visualisasi
- Screenshot: `screenshots/03_visualizations.png`
- Histogram, korelasi heatmap, PCA + KMeans, Pareto, dsb. — semua dari data nyata.

## Slide 8 — Demo 3: Insight Otomatis
- Screenshot: `screenshots/04_insights.png`
- Soroti blok **Time Series**: Trend, Seasonality, Fluctuation, Anomaly
  yang dihitung dari data (bukan template statis).

## Slide 9 — Demo 4: Data Cleaning
- Fill missing (mean/median/mode), drop missing, remove duplicates,
  remove outliers (IQR), konversi tipe data.

## Slide 10 — Demo 5: Ekspor Laporan
- Screenshot: `screenshots/05_reports.png`
- PDF report, Excel (+ sheet statistik), JSON, dan **HTML Dashboard**
  (`dashboard_report.html`) yang berdiri sendiri.

## Slide 11 — Pengujian
- 3 berkas tes: `test_upload.py`, `test_statistics.py`, `test_visualization.py`
- Jalankan: `python -m unittest discover -s tests -v`
- Hasil: 15 tests, OK.

## Slide 12 — Kesimpulan & Pengembangan
- Aplikasi EDA otomatis end-to-end yang fungsional dan terstruktur.
- Rencana: model prediktif, dukungan sumber data lain, dashboard interaktif lanjutan.

## Slide 13 — Tanya Jawab
- Terima kasih · Sesi diskusi
