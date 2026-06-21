/* =========================================================
   PERBAIKAN 6 — LANGUAGE SWITCHER (Landing Page)
   Switcher ID/EN pada landing page. Pilihan disimpan ke
   localStorage dengan key 'lang' — SAMA dengan yang dipakai
   dashboard — sehingga bahasa yang dipilih di sini langsung
   diterapkan saat masuk dashboard, dan sebaliknya.
   ========================================================= */
(function () {
    "use strict";

    var LKEY = "lang";

    /* Teks dwibahasa landing page. Default HTML = Indonesia (tetap tampil
       walau JS gagal). data-i18n menunjuk ke key di kamus ini. */
    var DICT = {
        "subtitle": {
            id: "Platform analisis data otomatis untuk upload dataset, data cleaning, statistik deskriptif, visualisasi interaktif, insight otomatis, dan export report menggunakan Python, Flask, Pandas, dan Plotly.",
            en: "An automated data analysis platform for dataset upload, data cleaning, descriptive statistics, interactive visualization, automatic insights, and report export using Python, Flask, Pandas, and Plotly."
        },
        "scroll": {
            id: "Scroll untuk melihat informasi lebih lanjut",
            en: "Scroll to see more"
        },
        "teamSection":    { id: "Kelompok Kami",    en: "Our Team" },
        "membersSection": { id: "Anggota Kelompok", en: "Team Members" },
        "enterBtn":       { id: "Masuk Dashboard",  en: "Enter Dashboard" },
        "groupName":      { id: "Nama Kelompok",    en: "Group Name" },
        "course":         { id: "Mata Kuliah",      en: "Course" },
        "lecturer":       { id: "Dosen Pengampu",   en: "Lecturer" }
    };

    function currentLang() {
        try { return localStorage.getItem(LKEY) === "en" ? "en" : "id"; }
        catch (e) { return "id"; }
    }

    function applyLanguage() {
        var lang = currentLang();
        document.querySelectorAll("[data-i18n]").forEach(function (el) {
            var key = el.getAttribute("data-i18n");
            var rec = DICT[key];
            if (rec && rec[lang] != null) el.textContent = rec[lang];
        });
        // Tandai tombol bahasa yang aktif
        document.querySelectorAll(".lang-btn").forEach(function (b) {
            b.classList.toggle("active", b.getAttribute("data-lang") === lang);
        });
        try { document.documentElement.setAttribute("lang", lang); } catch (e) {}
    }

    function setLanguage(lang) {
        lang = (lang === "en") ? "en" : "id";
        try { localStorage.setItem(LKEY, lang); } catch (e) {}
        applyLanguage();
        // Jaga konsistensi dengan engine bahasa global (darkmode.js) jika ada,
        // sehingga state bahasa seragam di seluruh aplikasi.
        if (window.AppLang && typeof window.AppLang.set === "function") {
            try { window.AppLang.set(lang); } catch (e) {}
        }
    }

    // Ekspos global agar tombol pill (onclick="setLanguage('id')") berfungsi.
    window.setLanguage = setLanguage;
    window.applyLanguage = applyLanguage;

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", applyLanguage);
    } else {
        applyLanguage();
    }
})();


/* =========================================================
   LANDING PAGE — SMART AUTO SCROLL (REVISI 41)
   Satu klik langsung membawa pengguna ke AREA UTAMA di bawah
   Hero Section — bagian yang berisi Informasi Proyek, Mata Kuliah,
   Tim Pengembang, dan tombol "Masuk Dashboard" — tanpa perlu scroll
   panjang secara manual. Posisi akhir scroll diletakkan dekat tombol
   Enter Dashboard agar mudah ditemukan. Klik lagi saat sudah di bawah
   akan kembali ke atas (Hero).
   ========================================================= */
(function () {
    "use strict";

    function ready(fn) {
        if (document.readyState !== "loading") fn();
        else document.addEventListener("DOMContentLoaded", fn);
    }

    ready(function () {
        var indicator = document.querySelector(".scroll-indicator");
        if (!indicator) return;

        /* Area utama: mulai dari blok "Kelompok Kami" (informasi proyek,
           mata kuliah, tim) sampai tombol Enter Dashboard. */
        function mainSection() {
            return document.getElementById("section-kelompok") ||
                   document.querySelector(".section-title");
        }
        function enterButton() {
            return document.querySelector(".hero-buttons");
        }

        function nearBottom() {
            var scrolled = window.scrollY || document.documentElement.scrollTop || 0;
            var docH = document.documentElement.scrollHeight - window.innerHeight;
            return docH > 0 && scrolled / docH > 0.82;
        }

        indicator.addEventListener("click", function (e) {
            e.preventDefault();

            // Sudah di bagian bawah → kembali ke Hero (atas).
            if (nearBottom()) {
                window.scrollTo({ top: 0, behavior: "smooth" });
                return;
            }

            // Smooth scroll LANGSUNG ke area utama. Tombol Enter Dashboard
            // ditempatkan dekat akhir scroll (block:"center") sehingga area
            // informasi utama + tombol terlihat sekaligus.
            var enter = enterButton();
            var main = mainSection();
            var target = enter || main;
            if (target && typeof target.scrollIntoView === "function") {
                target.scrollIntoView({
                    behavior: "smooth",
                    block: enter ? "center" : "start"
                });
            }
        });

        /* Sembunyikan indikator saat sudah mendekati bagian bawah halaman
           agar tidak membingungkan, tampilkan lagi saat di atas. */
        function toggleIndicator() {
            var scrolled = (window.scrollY || document.documentElement.scrollTop || 0);
            var docH = document.documentElement.scrollHeight - window.innerHeight;
            var atBottom = docH > 0 && scrolled / docH > 0.92;
            indicator.style.opacity = atBottom ? "0" : "";
            indicator.style.pointerEvents = atBottom ? "none" : "";
        }
        window.addEventListener("scroll", toggleIndicator, { passive: true });
        toggleIndicator();
    });
})();
