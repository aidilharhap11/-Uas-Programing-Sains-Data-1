/* =====================================================================
   GLOBAL THEME + LANGUAGE CONTROLLER  —  REVISI TAMBAHAN TERAKHIR
   ---------------------------------------------------------------------
   Two responsibilities, shared by EVERY page of the app
   (landing, login, register, upload, settings, dashboard …):

   1) THEME  — Dark / Light mode is global. The choice is stored in
      localStorage under "theme" (same key the dashboard already uses)
      and re-applied on every page load.

   2) LANGUAGE — Indonesia (id) / English (en) is global. The choice is
      stored in localStorage under "lang". A single English→Indonesian
      dictionary drives the whole UI by walking the DOM, so EVERY visible
      string (headings, buttons, labels, tables, empty states, toasts,
      notifications, modals, dropdowns, settings, cleaning log, chart
      placeholders …) follows the selected language — no mixed language.

   The engine stores each element's ORIGINAL English text the first time
   it sees it, so switching back to English is loss-less. A MutationObserver
   re-translates content rendered dynamically by the other scripts.
   ===================================================================== */
(function () {
    "use strict";

    /* =================================================================
       1. THEME
       ================================================================= */
    var TKEY = "theme";
    function tStored() { try { return localStorage.getItem(TKEY); } catch (e) { return null; } }
    function tSave(v) { try { localStorage.setItem(TKEY, v); } catch (e) {} }

    function applyTheme(theme) {
        var light = theme === "light";
        var b = document.body;
        if (!b) return;
        b.classList.toggle("light-mode", light);
        if (typeof window.applyChartTheme === "function") setTimeout(window.applyChartTheme, 50);
        try { document.dispatchEvent(new CustomEvent("themechange", { detail: { theme: light ? "light" : "dark" } })); } catch (e) {}
        syncFab(light);
    }

    var AppTheme = {
        get: function () { return tStored() === "light" ? "light" : "dark"; },
        set: function (theme) { var t = theme === "light" ? "light" : "dark"; tSave(t); applyTheme(t); },
        toggle: function () { this.set(this.get() === "light" ? "dark" : "light"); }
    };
    window.AppTheme = AppTheme;

    if (document.body) applyTheme(AppTheme.get());
    else document.addEventListener("DOMContentLoaded", function () { applyTheme(AppTheme.get()); });

    /* REVISI 30 — aktifkan transisi tema setelah render awal selesai supaya
       pemuatan halaman pertama tidak berkedip; perpindahan tema setelahnya
       baru beranimasi halus dan serempak. */
    function enableThemeAnim() {
        if (document.body) {
            requestAnimationFrame(function () {
                requestAnimationFrame(function () {
                    document.body.classList.add("theme-anim-ready");
                });
            });
        }
    }
    if (document.readyState === "complete" || document.readyState === "interactive") enableThemeAnim();
    else document.addEventListener("DOMContentLoaded", enableThemeAnim);

    /* floating theme toggle on pages without a built-in one */
    var fab = null;
    function syncFab(light) {
        if (!fab) return;
        fab.innerHTML = light ? '<i class="fa-solid fa-sun"></i>' : '<i class="fa-solid fa-moon"></i>';
        fab.setAttribute("title", light ? "Switch to Dark Mode" : "Switch to Light Mode");
    }
    function injectFab() {
        if (document.getElementById("themeToggle")) return;
        if (document.querySelector(".global-theme-fab")) return;
        fab = document.createElement("button");
        fab.className = "global-theme-fab";
        fab.type = "button";
        fab.setAttribute("aria-label", "Toggle theme");
        fab.setAttribute("data-no-i18n", "1");
        fab.addEventListener("click", function () { AppTheme.toggle(); });
        document.body.appendChild(fab);
        syncFab(document.body.classList.contains("light-mode"));
    }

    /* =================================================================
       2. LANGUAGE  (global English -> Indonesian dictionary)
       ================================================================= */
    var LKEY = "lang";
    var lang = "id";
    try { lang = localStorage.getItem(LKEY) || "id"; } catch (e) {}

    /* English (source in templates) -> Indonesian */
    var DICT = {
        /* ---- sidebar / section labels ---- */
        "MAIN": "UTAMA", "STATISTICS": "STATISTIK", "VISUALIZATIONS": "VISUALISASI",
        "INSIGHTS": "INSIGHT", "OUTPUT": "OUTPUT",
        "Dashboard": "Dasbor", "Upload Data": "Unggah Data", "Data Preview": "Pratinjau Data",
        "Preview Data": "Pratinjau Data", "Data Cleaning": "Pembersihan Data",
        "Descriptive Stats": "Statistik Deskriptif", "Numerical Statistics": "Statistik Numerik",
        "Categorical Statistics": "Statistik Kategorik", "Visualizations": "Visualisasi",
        "Overview (Auto)": "Ikhtisar (Otomatis)", "Univariate": "Univariat", "Bivariate": "Bivariat",
        "Multivariate": "Multivariat", "Time Series": "Deret Waktu", "Interpretation": "Interpretasi",
        "Dataset History": "Riwayat Dataset", "Reports": "Laporan", "Download": "Unduh", "Settings": "Pengaturan",

        /* ---- interpretation table (REVISI 1) ---- */
        "Interpretation Table": "Tabel Interpretasi",
        "Structured interpretation of your dataset, ready for presentation.":
            "Interpretasi terstruktur dari dataset Anda, siap untuk presentasi.",
        "Analysis Type": "Jenis Analisis", "Variable": "Variabel", "Result": "Hasil",
        "Auto Insight Generator": "Generator Insight Otomatis",
        "Send Feedback": "Kritik & Saran",

        /* ---- topbar ---- */
        "Search pages, statistics, columns…": "Cari halaman, statistik, kolom…",
        "Collapse / expand sidebar": "Ciutkan / bentangkan bilah sisi",
        "Language / Bahasa": "Bahasa / Language",
        "Notifications": "Notifikasi", "Mark all read": "Tandai sudah dibaca", "Clear all": "Hapus semua",
        "Profile": "Profil", "Logout": "Keluar", "Guest": "Tamu", "Analyst": "Analis",
        "You're all caught up.": "Semua sudah terbaca.", "just now": "baru saja",

        /* ---- dashboard executive summary ---- */
        "Auto EDA Insight Dashboard": "Dasbor Auto EDA Insight",
        "Executive summary — everything important about your dataset on one page":
            "Ringkasan eksekutif — semua hal penting tentang dataset Anda dalam satu halaman",
        "No Dataset Loaded": "Belum Ada Dataset Dimuat",
        "Upload a CSV, XLSX, XLS, or TXT file to start automated analysis.":
            "Unggah berkas CSV, XLSX, XLS, atau TXT untuk memulai analisis otomatis.",
        "Upload Dataset": "Unggah Dataset",
        "Key Metrics": "Metrik Utama", "Dataset Information": "Informasi Dataset",
        "Statistics Summary": "Ringkasan Statistik", "Visualization Preview": "Pratinjau Visualisasi",
        "Insights": "Insight", "Quick Actions": "Aksi Cepat", "Recent Datasets": "Dataset Terbaru",
        "View all →": "Lihat semua →", "Detail →": "Detail →",
        "Total Rows": "Total Baris", "Records": "Catatan", "Total Columns": "Total Kolom",
        "Detected Columns": "Kolom Terdeteksi", "Numerical": "Numerik", "Numeric Columns": "Kolom Numerik",
        "Categorical": "Kategorik", "Categorical Columns": "Kolom Kategorik",
        "Missing Values": "Nilai Hilang", "Null Cells": "Sel Kosong", "Quality Score": "Skor Kualitas",
        "No Data": "Tidak Ada Data", "File Name": "Nama Berkas", "Rows": "Baris", "Columns": "Kolom",
        "Duplicate Rows": "Baris Duplikat", "Upload Date": "Tanggal Unggah",
        "Data Quality Score": "Skor Kualitas Data",
        "Upload a dataset to compute its quality score.": "Unggah dataset untuk menghitung skor kualitasnya.",
        "Overall Grade": "Nilai Keseluruhan", "Completeness": "Kelengkapan", "Clean Columns": "Kolom Bersih",
        "Column": "Kolom", "Mean": "Rata-rata", "Median": "Median", "Std": "Std", "Variance": "Varians",
        "Outliers": "Pencilan", "Unique": "Unik", "Mode": "Modus", "Missing %": "Hilang %",
        "No numeric columns.": "Tidak ada kolom numerik.", "No categorical columns.": "Tidak ada kolom kategorik.",
        "Visualization Overview": "Ikhtisar Visualisasi", "Klik chart untuk memperbesar": "Klik chart untuk memperbesar",
        "Buka semua →": "Buka semua →", "Histogram": "Histogram", "Boxplot": "Boxplot", "Pie Chart": "Diagram Lingkaran",
        "Heatmap": "Peta Panas", "Scatter": "Sebar", "Bar Chart": "Diagram Batang",
        "Missing Value Overview": "Ikhtisar Nilai Hilang",
        "No missing values detected — your dataset is complete.": "Tidak ada nilai hilang — dataset Anda lengkap.",
        "Top Insights": "Insight Teratas", "Automatic Insights": "Insight Otomatis",
        "Data Preview": "Pratinjau Data", "View Full Dataset": "Lihat Dataset Penuh",
        "Generate PDF Report": "Buat Laporan PDF", "Full EDA report": "Laporan EDA lengkap",
        "Download Dataset": "Unduh Dataset", "Open Data Cleaning": "Buka Pembersihan Data",
        "Fix & clean data": "Perbaiki & bersihkan data", "Open Visualization": "Buka Visualisasi",
        "Explore charts": "Jelajahi grafik", "Add a new dataset": "Tambah dataset baru",
        "Statistics": "Statistik", "Descriptive summaries": "Ringkasan deskriptif",
        "Recent Activity": "Aktivitas Terbaru", "Dataset Uploaded": "Dataset Diunggah",
        "Statistics Generated": "Statistik Dihasilkan", "Visualization Generated": "Visualisasi Dihasilkan",
        "Univariate, Bivariate, Multivariate & Time Series ready": "Univariat, Bivariat, Multivariat & Deret Waktu siap",
        "Report Available": "Laporan Tersedia", "Generate the PDF EDA report anytime": "Buat laporan EDA PDF kapan saja",
        "Upload a dataset to populate the executive summary.": "Unggah dataset untuk mengisi ringkasan eksekutif.",
        "No dataset history yet. Upload a dataset to populate this list.":
            "Belum ada riwayat dataset. Unggah dataset untuk mengisi daftar ini.",

        /* ---- preview / cleaning ---- */
        "Dataset overview, structure and a snapshot of the records":
            "Ikhtisar dataset, struktur, dan cuplikan catatan",
        "Total Records": "Total Catatan", "Total Features": "Total Fitur", "Exact Duplicates": "Duplikat Persis",
        "Dataset Table (Top 10 Rows)": "Tabel Dataset (10 Baris Teratas)", "No Data Available": "Tidak Ada Data Tersedia",
        "Upload a dataset to preview the data.": "Unggah dataset untuk melihat pratinjau data.",
        "Clean your dataset — changes apply to the working copy and feed all analyses":
            "Bersihkan dataset Anda — perubahan diterapkan pada salinan kerja dan memengaruhi semua analisis",
        "Current Records": "Catatan Saat Ini", "Missing": "Hilang", "Duplicates": "Duplikat",
        "IQR Detected": "Terdeteksi IQR", "Features": "Fitur", "Click to clean": "Klik untuk membersihkan",
        "Cleaning Operations": "Operasi Pembersihan", "Fill Missing — Mean": "Isi Hilang — Rata-rata",
        "Fill Missing — Median": "Isi Hilang — Median", "Fill Missing — Mode": "Isi Hilang — Modus",
        "Numeric columns": "Kolom numerik", "All columns": "Semua kolom", "Drop Missing": "Hapus Hilang",
        "Remove null rows": "Hapus baris kosong", "Remove Duplicates": "Hapus Duplikat",
        "Exact duplicate rows": "Baris duplikat persis", "Remove Outliers": "Hapus Pencilan", "IQR method": "Metode IQR",
        "Convert Data Type": "Konversi Tipe Data", "Target Type": "Tipe Target", "Integer": "Integer",
        "Float": "Float", "String": "String", "Category": "Kategori", "Datetime": "Datetime", "Convert": "Konversi",
        "Cleaning Log": "Log Pembersihan", "No operations yet. Apply a cleaning step above.":
            "Belum ada operasi. Terapkan langkah pembersihan di atas.",
        "Download Cleaned CSV": "Unduh CSV Bersih", "Upload a dataset to start cleaning.": "Unggah dataset untuk mulai membersihkan.",
        "Missing Values — Interactive Cleaning": "Nilai Hilang — Pembersihan Interaktif",
        "Duplicate Rows — Interactive Cleaning": "Baris Duplikat — Pembersihan Interaktif",
        "Outliers — Interactive Cleaning": "Pencilan — Pembersihan Interaktif",
        "Outliers (IQR)": "Pencilan (IQR)", "Select at least one column first.": "Pilih minimal satu kolom dulu.",
        "Operation failed.": "Operasi gagal.", "Data updated": "Data diperbarui",
        "Could not reload dataset.": "Tidak dapat memuat ulang dataset.", "History entry deleted.": "Entri riwayat dihapus.",
        "Could not delete entry.": "Tidak dapat menghapus entri.", "Could not open dataset.": "Tidak dapat membuka dataset.",

        /* ---- numerical / categorical pages ---- */
        "Descriptive statistics for all numeric columns": "Statistik deskriptif untuk semua kolom numerik",
        "Numerical Summary Table": "Tabel Ringkasan Numerik", "Std Dev": "Simpangan Baku", "Min": "Min", "Max": "Maks",
        "Skewness": "Kemiringan", "Kurtosis": "Kurtosis", "Normality": "Normalitas", "Normal": "Normal",
        "Non-Normal": "Tidak Normal", "No Numerical Data": "Tidak Ada Data Numerik",
        "Upload a dataset with numeric columns.": "Unggah dataset dengan kolom numerik.",
        "Frequency, mode, and distribution of categorical columns":
            "Frekuensi, modus, dan distribusi kolom kategorik",
        "Categorical Summary Table": "Tabel Ringkasan Kategorik", "Unique Categories": "Kategori Unik",
        "Mode Frequency": "Frekuensi Modus", "Mode %": "Modus %", "Missing Count": "Jumlah Hilang",
        "No Categorical Data": "Tidak Ada Data Kategorik",
        "Upload a dataset with text/categorical columns.": "Unggah dataset dengan kolom teks/kategorik.",

        /* ---- visualization pages ---- */
        "Visualization": "Visualisasi",
        "Two modes — pick a single variable, or see an automatic overview of the whole dataset":
            "Dua mode — pilih satu variabel, atau lihat ikhtisar otomatis seluruh dataset",
        "Per Variable": "Per Variabel", "Overview Visualization": "Visualisasi Ikhtisar",
        "Generated automatically from the whole dataset — use the filter below to focus on a single chart type.":
            "Dihasilkan otomatis dari seluruh dataset — gunakan filter di bawah untuk fokus pada satu jenis grafik.",
        "Filter:": "Filter:", "All": "Semua", "QQ Plot": "Plot QQ", "Count Plot": "Plot Hitung", "Pareto": "Pareto",
        "Histograms — All Numeric Columns": "Histogram — Semua Kolom Numerik",
        "Boxplot — First Numeric Column": "Boxplot — Kolom Numerik Pertama",
        "Distribution Summary (standardized)": "Ringkasan Distribusi (terstandar)",
        "QQ Plot — Normality (First Numeric)": "Plot QQ — Normalitas (Numerik Pertama)",
        "Scatter — First Two Numeric Columns": "Sebar — Dua Kolom Numerik Pertama",
        "Correlation Heatmap": "Peta Panas Korelasi", "Pie Chart — First Categorical Column": "Diagram Lingkaran — Kolom Kategorik Pertama",
        "Pareto Chart — First Categorical Column": "Diagram Pareto — Kolom Kategorik Pertama",
        "Count Plot — All Categorical Columns": "Plot Hitung — Semua Kolom Kategorik",
        "Time Series — Auto Detected": "Deret Waktu — Terdeteksi Otomatis",
        "Missing Value Visualization": "Visualisasi Nilai Hilang", "Outlier Overview (IQR)": "Ikhtisar Pencilan (IQR)",
        "Pairplot (Scatter Matrix)": "Pairplot (Matriks Sebar)", "No chart for this filter": "Tidak ada grafik untuk filter ini",
        "This dataset has no column suitable for the selected visualization.":
            "Dataset ini tidak memiliki kolom yang cocok untuk visualisasi yang dipilih.",
        "Upload a dataset to see the automatic overview.": "Unggah dataset untuk melihat ikhtisar otomatis.",
        "Univariate Visualization": "Visualisasi Univariat",
        "Distribution of a single variable — Histogram, Boxplot, KDE, Violin, QQ and category charts":
            "Distribusi satu variabel — Histogram, Boxplot, KDE, Violin, QQ dan grafik kategori",
        "Visualization Filter": "Filter Visualisasi", "Visualization Type": "Jenis Visualisasi",
        "All Visualization": "Semua Visualisasi", "Density Plot (KDE)": "Plot Densitas (KDE)", "Violin Plot": "Plot Violin",
        "Pareto Chart": "Diagram Pareto", "Count Plot / Bar Chart": "Plot Hitung / Diagram Batang", "Donut Chart": "Diagram Donat",
        "Numeric Variable": "Variabel Numerik", "Categorical Variable": "Variabel Kategorik",
        "QQ Plot (Normality)": "Plot QQ (Normalitas)",
        "Bivariate Visualization": "Visualisasi Bivariat",
        "Relationship between two variables — numeric↔numeric, categorical↔numeric and categorical↔categorical":
            "Hubungan antara dua variabel — numerik↔numerik, kategorik↔numerik dan kategorik↔kategorik",
        "Numerical vs Numerical": "Numerik vs Numerik", "Select Axes": "Pilih Sumbu", "X Axis": "Sumbu X", "Y Axis": "Sumbu Y",
        "Scatter Plot": "Plot Sebar", "Regression Plot": "Plot Regresi", "Joint Plot": "Plot Gabungan",
        "Categorical vs Numerical": "Kategorik vs Numerik", "Numeric": "Numerik",
        "Boxplot by Category": "Boxplot per Kategori", "Violin by Category": "Violin per Kategori",
        "Grouped Bar (Mean)": "Batang Berkelompok (Rata-rata)", "Strip Plot": "Plot Strip", "Swarm-style Plot": "Plot Gaya Swarm",
        "Categorical vs Categorical": "Kategorik vs Kategorik", "Category A": "Kategori A", "Category B": "Kategori B",
        "Grouped Count": "Hitung Berkelompok", "Stacked Bar": "Batang Bertumpuk", "Heatmap Crosstab": "Peta Panas Tabulasi Silang",
        "Mosaic (Proportion)": "Mosaik (Proporsi)",
        "Multivariate Visualization": "Visualisasi Multivariat",
        "Patterns across many variables — correlation, pair plot, bubble, parallel coordinates & feature relationships":
            "Pola lintas banyak variabel — korelasi, pair plot, gelembung, koordinat paralel & hubungan fitur",
        "Bubble Chart (4 variables)": "Diagram Gelembung (4 variabel)", "Pair Plot (Scatter Matrix)": "Pair Plot (Matriks Sebar)",
        "Parallel Coordinates": "Koordinat Paralel", "Top Feature Correlations": "Korelasi Fitur Teratas",
        "Strongest Relationship (Scatter)": "Hubungan Terkuat (Sebar)",
        "Time Series Visualization": "Visualisasi Deret Waktu",
        "Line chart, trend, rolling/moving average and seasonal analysis — from the real datetime column":
            "Grafik garis, tren, rata-rata bergerak, dan analisis musiman — dari kolom datetime asli",
        "Select Series": "Pilih Seri", "Date Column": "Kolom Tanggal", "Value Column": "Kolom Nilai",
        "Line Chart + Trend + Moving Average": "Grafik Garis + Tren + Rata-rata Bergerak",
        "Seasonal — by Month": "Musiman — per Bulan", "Seasonal — by Weekday": "Musiman — per Hari",

        /* ---- interpretation / history / reports / download ---- */
        "Interpretation & Auto Insights": "Interpretasi & Insight Otomatis",
        "Automated findings generated from your dataset": "Temuan otomatis yang dihasilkan dari dataset Anda",
        "Auto Insight Generator": "Generator Insight Otomatis", "No Insights Available": "Tidak Ada Insight Tersedia",
        "Upload a dataset to generate interpretation.": "Unggah dataset untuk menghasilkan interpretasi.",
        "Datasets you have uploaded — reload a previous dataset or remove it from the list":
            "Dataset yang telah Anda unggah — muat ulang dataset sebelumnya atau hapus dari daftar",
        "Upload History": "Riwayat Unggah", "Dataset Name": "Nama Dataset", "Upload Time": "Waktu Unggah",
        "File Size": "Ukuran Berkas", "Actions": "Aksi",
        "Open this page to load your dataset history.": "Buka halaman ini untuk memuat riwayat dataset Anda.",
        "Refresh History": "Segarkan Riwayat", "Reload Dataset": "Muat Ulang Dataset", "Open Dataset": "Buka Dataset",
        "Delete History": "Hapus Riwayat",
        "Generate a complete PDF EDA report": "Buat laporan EDA PDF lengkap", "PDF Report Generator": "Generator Laporan PDF",
        "name, format, rows, columns, quality": "nama, format, baris, kolom, kualitas",
        "numerical & categorical summaries": "ringkasan numerik & kategorik",
        "histogram, boxplot, heatmap, correlation matrix, pie, scatter":
            "histogram, boxplot, peta panas, matriks korelasi, pie, sebar",
        "automated findings": "temuan otomatis", "Conclusion": "Kesimpulan",
        "quality assessment & next steps": "penilaian kualitas & langkah berikutnya",
        "Export HTML Dashboard": "Ekspor Dasbor HTML", "Upload a dataset first.": "Unggah dataset terlebih dahulu.",
        "Download Visualization": "Unduh Visualisasi",
        "Select one, several, or all visualizations, choose a format, then download.":
            "Pilih satu, beberapa, atau seluruh visualisasi, pilih format, lalu unduh.",
        "Correlation Matrix": "Matriks Korelasi", "Select All": "Pilih Semua", "Clear": "Kosongkan", "Format": "Format",
        "KDE Plot": "Plot KDE", "Violin Plot": "Plot Violin", "QQ Plot": "Plot QQ",
        "Distribution Plot": "Plot Distribusi", "Count Plot": "Plot Hitungan", "Pareto Chart": "Diagram Pareto",
        "Pie Chart": "Diagram Lingkaran", "Scatter Plot": "Plot Sebar", "Time Series": "Deret Waktu",
        "Trend Analysis": "Analisis Tren", "Category Distribution": "Distribusi Kategori",
        "Missing Value Visualization": "Visualisasi Nilai Hilang",
        "Memuat daftar visualisasi…": "Memuat daftar visualisasi…",
        "Tidak ada visualisasi yang tersedia untuk dataset ini.": "Tidak ada visualisasi yang tersedia untuk dataset ini.",
        "Download Selected Visualization": "Unduh Visualisasi Terpilih",
        "Export the original and cleaned dataset in multiple formats":
            "Ekspor dataset asli dan hasil pembersihan dalam berbagai format",
        "Export Options": "Opsi Ekspor", "Original Format": "Format Asli",
        "Cleaned export is offered in your original format first.": "Ekspor hasil pembersihan ditawarkan dalam format asli Anda terlebih dahulu.",
        "Original": "Asli", "The dataset as uploaded": "Dataset sebagaimana diunggah",
        "After cleaning operations": "Setelah operasi pembersihan", "Records format": "Format records",
        "Info · stats · charts · insights": "Info · statistik · grafik · insight", "Nothing to Download": "Tidak Ada yang Diunduh",
        "Preparing ": "Menyiapkan ", "Select at least one visualization.": "Pilih minimal satu visualisasi.",
        "Export failed.": "Ekspor gagal.", "Download ready.": "Unduhan siap.",
        "Visualization downloaded successfully": "Visualisasi berhasil diunduh",
        "Chart not ready yet — open the chart first.": "Grafik belum siap — buka grafik terlebih dahulu.",
        "Downloaded as ": "Diunduh sebagai ", "Chart saved as ": "Grafik disimpan sebagai ", "Download failed.": "Unduhan gagal.",

        /* ---- modals ---- */
        "Loading history…": "Memuat riwayat…", "Reloading dataset…": "Memuat ulang dataset…",
        "Opening dataset…": "Membuka dataset…", "Loading…": "Memuat…",
        "Chart": "Grafik", "Full Dataset": "Dataset Penuh", "Loading dataset…": "Memuat dataset…",
        "Search, sort and paginate without leaving the dashboard.": "Cari, urutkan, dan paginasi tanpa meninggalkan dasbor.",
        "Export buttons above the table · Press": "Tombol ekspor di atas tabel · Tekan", "to close": "untuk menutup",

        /* ---- settings ---- */
        "Back to Dashboard": "Kembali ke Dasbor",
        "Manage your profile, security and preferences": "Kelola profil, keamanan, dan preferensi Anda",
        "Security": "Keamanan", "Preferences": "Preferensi", "Profile Information": "Informasi Profil",
        "Profile Photo": "Foto Profil", "PNG / JPG. Shown on the topbar after upload.":
            "PNG / JPG. Ditampilkan di bilah atas setelah diunggah.",
        "Full Name": "Nama Lengkap", "Email": "Email", "Save Profile": "Simpan Profil",
        "Change Password": "Ubah Kata Sandi", "Current Password": "Kata Sandi Saat Ini",
        "New Password": "Kata Sandi Baru", "Update Password": "Perbarui Kata Sandi", "Appearance": "Tampilan",
        "Default Theme": "Tema Bawaan", "Dark": "Gelap", "Light": "Terang", "Save Preferences": "Simpan Preferensi",
        /* ---- delete account (Revisi 40) ---- */
        "Delete Account": "Hapus Akun", "Permanent Account Deletion": "Hapus Akun Permanen",
        "This action cannot be undone.": "Tindakan ini tidak dapat dibatalkan.",
        "All account data will be permanently deleted from the system.":
            "Seluruh data akun akan dihapus secara permanen dari sistem.",
        "Delete My Account": "Hapus Akun Saya", "Cancel": "Batal",
        "Confirm your identity to continue": "Konfirmasi identitas Anda untuk melanjutkan",
        "Enter Current Password": "Masukkan Password Saat Ini",
        "Profile and account information": "Profil dan informasi akun",
        "Uploaded dataset history": "Riwayat dataset yang diunggah",
        "Activity logs and notifications": "Log aktivitas dan notifikasi",
        "All settings and preferences": "Semua pengaturan dan preferensi",

        /* ---- upload page (English bits) ---- */
        "Select Dataset": "Pilih Dataset", "No file selected": "Belum ada berkas dipilih",
        "Back Dashboard": "Kembali ke Dasbor",

        /* ---- auth pages ---- */
        "Welcome Back": "Selamat Datang Kembali", "Login": "Masuk", "Password": "Kata Sandi",
        "Remember Me": "Ingat Saya", "Create Account": "Buat Akun", "Join Auto EDA Insight": "Bergabung dengan Auto EDA Insight",
        "Register": "Daftar", "Masuk Dashboard": "Masuk Dasbor",

        /* ---- chart placeholder / availability messages ---- */
        "No data": "Tidak ada data", "No chartable columns yet.": "Belum ada kolom yang dapat digrafikkan.",
        "Preview unavailable.": "Pratinjau tidak tersedia.", "Not enough data for this chart.": "Data tidak cukup untuk grafik ini.",
        "Correlation heatmap unavailable.": "Peta panas korelasi tidak tersedia.",
        "Correlation data unavailable.": "Data korelasi tidak tersedia.", "Correlation unavailable.": "Korelasi tidak tersedia.",
        "Bubble chart unavailable.": "Diagram gelembung tidak tersedia.", "Pair plot unavailable.": "Pair plot tidak tersedia.",
        "Pairplot unavailable.": "Pairplot tidak tersedia.", "Parallel coordinates unavailable.": "Koordinat paralel tidak tersedia.",
        "Top correlations unavailable.": "Korelasi teratas tidak tersedia.", "No correlated pair found.": "Tidak ditemukan pasangan berkorelasi.",
        "Scatter unavailable.": "Plot sebar tidak tersedia.", "Scatter plot unavailable.": "Plot sebar tidak tersedia.",
        "Scatter unavailable for the strongest pair.": "Plot sebar tidak tersedia untuk pasangan terkuat.",
        "Boxplot unavailable.": "Boxplot tidak tersedia.", "Distribution chart unavailable.": "Grafik distribusi tidak tersedia.",
        "QQ plot unavailable.": "Plot QQ tidak tersedia.", "Not enough data for a QQ plot.": "Data tidak cukup untuk plot QQ.",
        "Pie chart unavailable.": "Diagram lingkaran tidak tersedia.", "Pareto chart unavailable.": "Diagram pareto tidak tersedia.",
        "Missing-value chart unavailable.": "Grafik nilai hilang tidak tersedia.", "Outlier chart unavailable.": "Grafik pencilan tidak tersedia.",
        "Time series unavailable.": "Deret waktu tidak tersedia.", "Need a date column and a numeric column.": "Perlu kolom tanggal dan kolom numerik.",
        "No date-like column detected for a time series.": "Tidak ada kolom bertipe tanggal terdeteksi untuk deret waktu.",
        "Pick a date column and a numeric value column.": "Pilih kolom tanggal dan kolom nilai numerik.",
        "No numeric columns to plot.": "Tidak ada kolom numerik untuk digrafikkan.",
        "No numeric columns to scan.": "Tidak ada kolom numerik untuk dipindai.",
        "Need numeric columns with variance.": "Perlu kolom numerik dengan varians.",
        "No data in the first numeric column.": "Tidak ada data di kolom numerik pertama.",
        "No categorical columns to plot.": "Tidak ada kolom kategorik untuk digrafikkan.",
        "No categories to plot.": "Tidak ada kategori untuk digrafikkan.",
        "Not enough paired data for a scatter plot.": "Data berpasangan tidak cukup untuk plot sebar.",
        "No monthly seasonality (single period).": "Tidak ada musiman bulanan (periode tunggal).",
        "No weekday seasonality available.": "Tidak ada musiman harian tersedia.",
        "Conversion failed.": "Konversi gagal.", "Missing cells": "Sel hilang", "Moving Avg": "Rata-rata Bergerak",
        "Cumulative %": "Kumulatif %", "Correlation (r)": "Korelasi (r)",
        "Theoretical Quantiles": "Kuantil Teoretis", "Sample Quantiles": "Kuantil Sampel",

        /* ---- About Us / Tentang Kami (REVISI 8) ---- */
        "About Us": "Tentang Kami", "INFO": "INFO",
        "Project description, academic information, and the team behind Auto EDA Insight Dashboard":
            "Deskripsi proyek, informasi akademik, dan tim di balik Auto EDA Insight Dashboard",
        "Project Description": "Deskripsi Proyek",
        "Project Name": "Nama Proyek", "Project Purpose": "Tujuan Proyek",
        "Auto EDA System Summary": "Ringkasan Sistem Auto EDA",
        "To help users perform Exploratory Data Analysis (EDA) automatically, interactively, and in a user-friendly way — covering dataset upload, data cleaning, descriptive statistics, interactive visualizations, automatic insights, and report export.":
            "Membantu pengguna melakukan Exploratory Data Analysis (EDA) secara otomatis, interaktif, dan user-friendly — mencakup unggah dataset, pembersihan data, statistik deskriptif, visualisasi interaktif, insight otomatis, dan ekspor laporan.",
        "Auto EDA Insight Dashboard is a web-based data analysis platform built with Python, Flask, Pandas, and Plotly. The system reads a dataset, automatically analyzes its structure and quality, generates statistics and visualizations, and produces ready-to-present insights and reports — all from a single dashboard.":
            "Auto EDA Insight Dashboard adalah platform analisis data berbasis web yang dibangun dengan Python, Flask, Pandas, dan Plotly. Sistem membaca dataset, menganalisis struktur dan kualitasnya secara otomatis, menghasilkan statistik dan visualisasi, serta menghasilkan insight dan laporan yang siap dipresentasikan — semuanya dari satu dasbor.",
        "Academic Information": "Informasi Akademik",
        "Program": "Program", "Type": "Jenis",
        "Final Semester Exam (UAS) — Semester 2": "Ujian Akhir Semester (UAS) — Semester 2",
        "Course": "Mata Kuliah", "Data Science Programming 1": "Data Science Programming 1",
        "Lecturer": "Dosen Pengampu", "Institution": "Institusi",
        "Study Program": "Program Studi", "Data Science": "Sains Data",
        "This Auto EDA Insight Dashboard project was developed as part of the Final Semester Exam (UAS) assignment for Semester 2 in the Data Science Programming 1 course, taught by Mr. Bakti in the Data Science Study Program, Institut Teknologi Sains Bandung (ITSB). The system is designed to help users perform Exploratory Data Analysis (EDA) automatically, interactively, and in a user-friendly way.":
            "Proyek Auto EDA Insight Dashboard ini dikembangkan sebagai bagian dari tugas Ujian Akhir Semester (UAS) Semester 2 untuk mata kuliah Data Science Programming 1 yang diajarkan oleh Mr. Bakti pada Program Studi Sains Data, Institut Teknologi Sains Bandung (ITSB). Sistem ini dirancang untuk membantu pengguna melakukan Exploratory Data Analysis (EDA) secara otomatis, interaktif, dan user-friendly.",
        "Group Photo": "Foto Kelompok",
        "Place the file at": "Letakkan file di",
        "Group Members": "Anggota Kelompok",
        "Feedback & Suggestions": "Kritik & Saran",
        "We would love to hear your feedback and suggestions to help us improve Auto EDA Insight Dashboard. Your input is highly valuable for the development of this project.":
            "Kami sangat ingin mendengar kritik dan saran Anda untuk membantu kami meningkatkan Auto EDA Insight Dashboard. Masukan Anda sangat berharga bagi pengembangan proyek ini.",
        "Send Feedback & Suggestions": "Kirim Kritik & Saran",

        /* ---- PERBAIKAN 1 — Settings (SPA) ---- */
        "Manage your profile, security, and preferences": "Kelola profil, keamanan, dan preferensi Anda",
        "Security": "Keamanan", "Preferences": "Preferensi",
        "Profile Information": "Informasi Profil", "Profile Photo": "Foto Profil",
        "PNG / JPG. Shown on the topbar after upload.": "PNG / JPG. Ditampilkan pada topbar setelah diunggah.",
        "Full Name": "Nama Lengkap", "Save Profile": "Simpan Profil",
        "Change Password": "Ganti Password", "Current Password": "Password Saat Ini",
        "New Password": "Password Baru", "Update Password": "Perbarui Password",
        "Language": "Bahasa", "Display Language": "Bahasa Tampilan",
        "Language changes apply instantly and are saved in your browser.":
            "Perubahan bahasa langsung diterapkan dan tersimpan di peramban Anda.",
        "Appearance": "Tampilan", "Default Theme": "Tema Default",
        "Dark": "Gelap", "Light": "Terang", "Save Preferences": "Simpan Preferensi",

        /* ---- PERBAIKAN 4 — Quality Score explanation ---- */
        "How to read the Quality Score:": "Cara membaca Quality Score:",
        "very clean data, ready for analysis": "Data sangat bersih, siap analisis",
        "fairly clean, minor fixes needed": "Data cukup bersih, sedikit perbaikan",
        "needs cleaning before analysis": "Data perlu dibersihkan sebelum analisis",
        "many issues, thorough cleaning required": "Data memiliki banyak masalah, perlu cleaning menyeluruh",
        "Score is computed from: percentage of missing values, number of duplicates, and data-type consistency.":
            "Skor dihitung dari: persentase missing values, jumlah duplikat, dan konsistensi tipe data.",

        /* ---- PERBAIKAN 5 — Help / usage guide ---- */
        "Auto EDA Dashboard User Guide": "Panduan Penggunaan Auto EDA Dashboard",
        "Steps:": "Langkah-langkah:", "Statistics": "Statistik", "Visualization": "Visualisasi",
        "click \"Upload Data\" in the sidebar, choose a CSV/XLSX/XLS/TXT file":
            "Klik \"Upload Data\" di sidebar, pilih file CSV/XLSX/XLS/TXT",
        "view your dataset in the \"Preview Data\" tab": "Lihat isi dataset di tab \"Preview Data\"",
        "clean the data: remove duplicates, fill missing values, and more":
            "Bersihkan data: hapus duplikat, isi missing values, dll",
        "view Numerical and Categorical Statistics": "Lihat Numerical Statistics dan Categorical Statistics",
        "explore charts: Overview, Univariate, Bivariate, Multivariate, Time Series":
            "Eksplorasi chart: Overview, Univariate, Bivariate, Multivariate, Time Series",
        "read automatic insights from your dataset": "Baca insight otomatis dari dataset Anda",
        "generate a PDF report or export the HTML dashboard": "Generate PDF report atau export HTML dashboard",
        "download the cleaned dataset in the format you choose":
            "Unduh dataset yang sudah dibersihkan dalam format pilihan Anda",
        "Use Dataset History to reload a previous dataset": "Gunakan Dataset History untuk reload dataset sebelumnya",
        "Click a visualization thumbnail to enlarge the chart": "Klik thumbnail visualisasi untuk memperbesar chart",
        "Dark mode is available via the \uD83C\uDF19 button in the topbar": "Dark mode tersedia di tombol \uD83C\uDF19 di topbar",
        "Switch language (ID/EN) via the language button in the topbar":
            "Ganti bahasa (ID/EN) lewat tombol bahasa di topbar"
    };

    function translate(s) {
        if (s == null) return s;
        var key = String(s).trim();
        if (!key) return s;
        return (lang === "id" && DICT[key] != null) ? DICT[key] : (lang === "id" ? key : key);
    }

    /* skip text inside these (scripts, inputs, raw data cells, etc.) */
    var SKIP_TAGS = { SCRIPT: 1, STYLE: 1, NOSCRIPT: 1, TEXTAREA: 1, CODE: 1, svg: 1, SVG: 1 };
    function inSkipZone(node) {
        var el = node.parentNode;
        while (el && el.nodeType === 1) {
            var tag = el.tagName;
            if (SKIP_TAGS[tag]) return true;
            if (el.hasAttribute && (el.hasAttribute("data-no-i18n") || el.classList.contains("kpi-value") ||
                el.classList.contains("mname") || el.classList.contains("score") ||
                el.classList.contains("act-time") || el.classList.contains("notif-time"))) return true;
            // never touch raw data cells of any table (column values, numbers)
            if (tag === "TD") return true;
            el = el.parentNode;
        }
        return false;
    }

    /* WeakMap of original (English) raw text values for text nodes */
    var origMap = new WeakMap();

    function processTextNode(node) {
        var raw = node.nodeValue;
        if (!raw || !raw.trim()) return;
        if (inSkipZone(node)) return;
        var rec = origMap.get(node);
        if (!rec) {
            // first time we see it: current value is the (English) source
            var m = raw.match(/^(\s*)([\s\S]*?)(\s*)$/);
            rec = { pre: m[1], body: m[2], post: m[3] };
            origMap.set(node, rec);
        }
        var out = (lang === "id" && DICT[rec.body] != null) ? DICT[rec.body] : rec.body;
        var next = rec.pre + out + rec.post;
        if (node.nodeValue !== next) node.nodeValue = next;
    }

    function processAttr(el, attr) {
        if (!el.getAttribute) return;
        var dataKey = "data-i18n-o-" + attr;
        var orig = el.getAttribute(dataKey);
        if (orig == null) {
            var cur = el.getAttribute(attr);
            if (cur == null || !cur.trim()) return;
            orig = cur;
            el.setAttribute(dataKey, orig);
        }
        var out = (lang === "id" && DICT[orig.trim()] != null) ? DICT[orig.trim()] : orig;
        if (el.getAttribute(attr) !== out) el.setAttribute(attr, out);
    }

    function walk(root) {
        if (!root) return;
        // attributes (placeholder / title) on the root subtree
        var withAttr = root.querySelectorAll ? root.querySelectorAll("[placeholder],[title]") : [];
        for (var i = 0; i < withAttr.length; i++) {
            var el = withAttr[i];
            if (el.hasAttribute("data-no-i18n")) continue;
            if (el.hasAttribute("placeholder")) processAttr(el, "placeholder");
            if (el.hasAttribute("title")) processAttr(el, "title");
        }
        if (root.nodeType === 1 && root.hasAttribute && root.hasAttribute("placeholder")) processAttr(root, "placeholder");
        if (root.nodeType === 1 && root.hasAttribute && root.hasAttribute("title")) processAttr(root, "title");
        // text nodes
        var tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null, false);
        var batch = [], n;
        while ((n = tw.nextNode())) batch.push(n);
        for (var j = 0; j < batch.length; j++) processTextNode(batch[j]);
        if (root.nodeType === 3) processTextNode(root);
    }

    /* ---- mutation observer: translate dynamically-rendered content ---- */
    var observer = null;
    function startObserver() {
        if (observer || !window.MutationObserver) return;
        observer = new MutationObserver(function (muts) {
            stop();
            try {
                for (var i = 0; i < muts.length; i++) {
                    var mu = muts[i];
                    if (mu.type === "characterData") {
                        // app rewrote a text node in English -> re-baseline & translate
                        origMap.delete(mu.target);
                        processTextNode(mu.target);
                    } else if (mu.type === "childList") {
                        for (var k = 0; k < mu.addedNodes.length; k++) {
                            var nd = mu.addedNodes[k];
                            if (nd.nodeType === 1) walk(nd);
                            else if (nd.nodeType === 3) processTextNode(nd);
                        }
                    } else if (mu.type === "attributes") {
                        if (mu.attributeName === "placeholder") processAttr(mu.target, "placeholder");
                        if (mu.attributeName === "title") processAttr(mu.target, "title");
                    }
                }
            } catch (e) {}
            start();
        });
        start();
    }
    function start() {
        if (observer) observer.observe(document.body, {
            childList: true, subtree: true, characterData: true,
            attributes: true, attributeFilter: ["placeholder", "title"]
        });
    }
    function stop() { if (observer) observer.disconnect(); }

    function applyLang() {
        if (!document.body) return;
        stop();
        try { walk(document.body); } catch (e) {}
        document.querySelectorAll(".lang-btn").forEach(function (b) {
            b.classList.toggle("active", b.getAttribute("data-lang") === lang);
        });
        try { document.documentElement.setAttribute("lang", lang); } catch (e) {}
        start();
    }

    var AppLang = {
        get: function () { return lang; },
        set: function (l) {
            l = (l === "en") ? "en" : "id";
            lang = l;
            try { localStorage.setItem(LKEY, l); } catch (e) {}
            applyLang();
            if (typeof window.loadDashboardHistory === "function") { try { window.loadDashboardHistory(); } catch (e) {} }
        }
    };
    window.AppLang = AppLang;
    // backward-compatible global used by the language buttons + other scripts
    window.setLanguage = function (l) { AppLang.set(l); };
    window.applyI18n = applyLang;
    window.t = function (key) { return translate(key); };

    /* =================================================================
       BOOT
       ================================================================= */
    function ready() {
        applyTheme(AppTheme.get());
        injectFab();
        document.querySelectorAll("[data-global-theme-toggle]").forEach(function (el) {
            el.addEventListener("click", function (e) { e.preventDefault(); AppTheme.toggle(); });
        });
        startObserver();
        applyLang();
    }
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", ready);
    else ready();
})();
