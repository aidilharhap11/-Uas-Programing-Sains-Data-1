// ======================
// DARK MODE
// ======================

const themeToggle = document.getElementById("themeToggle");

if (themeToggle) {
    const currentTheme = localStorage.getItem("theme");
    if (currentTheme === "light") {
        document.body.classList.add("light-mode");
        themeToggle.innerHTML = "☀️";
    }
    themeToggle.addEventListener("click", () => {
        document.body.classList.toggle("light-mode");
        if (document.body.classList.contains("light-mode")) {
            localStorage.setItem("theme", "light");
            themeToggle.innerHTML = "☀️";
        } else {
            localStorage.setItem("theme", "dark");
            themeToggle.innerHTML = "🌙";
        }
        // keep every rendered chart's text/grid colors in sync with the active theme
        if (typeof window.applyChartTheme === 'function') {
            setTimeout(window.applyChartTheme, 50);
        }
    });
}

// ======================
// PROFILE DROPDOWN
// REVISI 40 — Dropdown profil hanya dikendalikan oleh toggleProfileMenu()
// (dipanggil lewat onclick pada .profile-header). Handler ganda sebelumnya
// di sini ikut men-toggle 'show-menu', sehingga klik melakukan toggle DUA KALI
// (buka lalu langsung tutup) dan menu tidak pernah tampak. Cukup pastikan klik
// di dalam .profile-menu tidak menutup dropdown.
// ======================

const profileMenu = document.querySelector(".profile-menu");
if (profileMenu) {
    profileMenu.addEventListener("click", (e) => e.stopPropagation());
}

// ======================
// SPA PAGE SWITCHER
// ======================

function showPage(pageId, clickedEl) {
    // REVISI 19 — if the dataset changed, server-rendered pages (statistics,
    // insights, preview table, dashboard summary, reports) must be regenerated
    // to stay in sync. Persist the target page, then reload so the user lands
    // exactly on it with fresh data.
    var SERVER_PAGES = ['dashboard-page', 'preview-page', 'numerical-page',
        'categorical-page', 'interpretation-page', 'reports-page'];
    if (window._dataDirty && SERVER_PAGES.indexOf(pageId) !== -1) {
        window._dataDirty = false;
        try { localStorage.setItem('lastPage', pageId); } catch (e) {}
        try { window.location.reload(); } catch (e) {}
        return;
    }

    // Hide all pages
    document.querySelectorAll('.page-content').forEach(page => {
        page.classList.remove('active-page');
    });

    // Show target page
    const target = document.getElementById(pageId);
    if (target) {
        target.classList.add('active-page');
    }

    // Update active menu item — the highlight follows whichever page is open,
    // not just the Dashboard. Clear every previous active state first.
    document.querySelectorAll('.menu > li, .submenu li').forEach(item => {
        item.classList.remove('active-menu', 'active');
    });

    // Prefer the element the user actually clicked; otherwise look the menu
    // entry up by its data-page (covers init, search, in-page tabs, etc.).
    let menuEl = (clickedEl && clickedEl.hasAttribute('data-page')) ? clickedEl : null;
    if (!menuEl) {
        menuEl = document.querySelector(`.menu [data-page="${pageId}"]`);
    }
    if (menuEl) {
        menuEl.classList.add('active-menu');
        // If the active page lives inside a collapsible group, open that group
        // and highlight its parent button so the section is clearly current.
        const submenu = menuEl.closest('.submenu');
        if (submenu) {
            submenu.classList.add('submenu-open');
            const parentBtn = submenu.previousElementSibling;
            if (parentBtn && parentBtn.classList.contains('dropdown-btn')) {
                parentBtn.classList.add('active-menu');
                const chev = parentBtn.querySelector('.chevron');
                if (chev) chev.classList.add('rotate');
            }
        }
    }

    // Update page title in topbar
    const pageTitles = {
        'dashboard-page': 'Dashboard',
        'preview-page': 'Data Preview',
        'numerical-page': 'Numerical Statistics',
        'categorical-page': 'Categorical Statistics',
        'univariate-page': 'Univariate Visualization',
        'bivariate-page': 'Bivariate Visualization',
        'multivariate-page': 'Multivariate Visualization',
        'timeseries-page': 'Time Series',
        'overview-viz-page': 'Overview Visualization',
        'interpretation-page': 'Interpretation & Insights',
        'history-page': 'Dataset History',
        'reports-page': 'Reports',
        'download-page': 'Download',
        'settings-page': 'Settings',
        'about-page': 'About Us',
        'profile-page': 'Profile',
    };
    const breadcrumb = document.getElementById('current-page-title');
    if (breadcrumb && pageTitles[pageId]) {
        breadcrumb.textContent = pageTitles[pageId];
    }

    // Sync in-page tabs (Preview / Cleaning)
    document.querySelectorAll('.page-tab').forEach(t => {
        t.classList.toggle('active', t.getAttribute('data-tab-target') === pageId);
    });

    // Fix DataTables header alignment once the table becomes visible
    if (typeof window.adjustTables === 'function') {
        setTimeout(window.adjustTables, 60);
    }

    // Render charts for visualization pages reached programmatically
    if (typeof window.renderForPage === 'function') {
        setTimeout(() => window.renderForPage(pageId), 120);
    }

    // Persist last page
    try { localStorage.setItem('lastPage', pageId); } catch (e) {}

    // Always land at the top of the newly opened section. Without this, switching
    // from a long page (e.g. Dashboard) to a shorter one left the window scrolled
    // down, dumping the user at the bottom of the section they just opened.
    try {
        window.scrollTo(0, 0);
        document.documentElement.scrollTop = 0;
        document.body.scrollTop = 0;
        var ca = document.querySelector('.content-area');
        if (ca) ca.scrollTop = 0;
    } catch (e) {}
}

// ======================
// SIDEBAR DROPDOWN
// ======================

document.querySelectorAll(".dropdown-btn").forEach(btn => {
    btn.addEventListener("click", () => {
        const submenu = btn.nextElementSibling;
        if (submenu) {
            submenu.classList.toggle("submenu-open");
            const chevron = btn.querySelector('.chevron');
            if (chevron) chevron.classList.toggle("rotate");
        }
    });
});

// ======================
// INIT: restore last page from localStorage
// ======================

window.addEventListener('DOMContentLoaded', () => {
    // On a fresh login (?home=1) or right after an upload (?uploaded=1), always
    // open the Dashboard section — never restore a previously-viewed page.
    let params;
    try { params = new URLSearchParams(window.location.search); } catch (e) { params = null; }
    const forceHome = params && (params.has('home') || params.has('uploaded'));

    if (forceHome) {
        try { localStorage.setItem('lastPage', 'dashboard-page'); } catch (e) {}
        showPage('dashboard-page');
        // Drop the ?home flag from the URL (keep ?uploaded so the toast still fires).
        if (params.has('home')) {
            try {
                params.delete('home');
                const clean = window.location.pathname + (params.toString() ? '?' + params.toString() : '');
                window.history.replaceState({}, '', clean);
            } catch (e) {}
        }
        return;
    }

    const lastPage = localStorage.getItem('lastPage') || 'dashboard-page';
    const target = document.getElementById(lastPage);
    if (target) {
        showPage(lastPage);
    } else {
        showPage('dashboard-page');
    }
});

// Save page on navigation
document.querySelectorAll('[data-page]').forEach(el => {
    el.addEventListener('click', () => {
        const pg = el.getAttribute('data-page');
        if (pg) localStorage.setItem('lastPage', pg);
    });
});

// ======================
// NOTIFICATIONS
// ======================
function initNotifications() {
    const btn = document.getElementById('notifBtn');
    const dd = document.getElementById('notifDropdown');
    if (!btn || !dd) return;
    btn.addEventListener('click', (e) => {
        e.stopPropagation();
        closeAllDropdowns(dd);
        dd.classList.toggle('show');
    });
    dd.addEventListener('click', (e) => e.stopPropagation());
}

function clearNotifs(e) {
    if (e) e.stopPropagation();
    const list = document.getElementById('notifList');
    const badge = document.getElementById('notifBadge');
    if (list) list.innerHTML = '<div class="notif-empty"><i class="fa-solid fa-check-double" style="font-size:22px;color:var(--primary);display:block;margin-bottom:8px;"></i>You\'re all caught up.</div>';
    if (badge) badge.style.display = 'none';
}

// ======================
// REVISI 36 — PROFILE DROPDOWN MENU
// Klik area profile membuka dropdown (Settings / Logout), bukan langsung
// menuju halaman Settings. Mengikuti Dark Mode & Light Mode via CSS variables.
// ======================
function toggleProfileMenu(e) {
    if (e) e.stopPropagation();
    const menu = document.querySelector('.profile-menu');
    const wrap = document.getElementById('profileDropdown');
    if (!menu) return;
    if (typeof closeAllDropdowns === 'function') closeAllDropdowns(menu);
    const open = menu.classList.toggle('show-menu');
    if (wrap) wrap.classList.toggle('open', open);
    // klik di dalam menu tidak menutup dropdown
    menu.addEventListener('click', function (ev) { ev.stopPropagation(); });
}
window.toggleProfileMenu = toggleProfileMenu;

// ======================
// GLOBAL SEARCH
// ======================
const SEARCH_PAGES = [
    { label: 'Dashboard', page: 'dashboard-page', icon: 'fa-chart-line', kw: 'dashboard home overview kpi quality' },
    { label: 'Preview Data', page: 'preview-page', icon: 'fa-table', kw: 'preview data table rows records' },
    { label: 'Data Cleaning', page: 'cleaning-page', icon: 'fa-broom', kw: 'clean cleaning fill mean median mode duplicate outlier missing' },
    { label: 'Numerical Statistics', page: 'numerical-page', icon: 'fa-hashtag', kw: 'numerical numeric statistics mean std variance skew kurtosis' },
    { label: 'Categorical Statistics', page: 'categorical-page', icon: 'fa-tags', kw: 'categorical category frequency mode unique' },
    { label: 'Overview Visualization', page: 'overview-viz-page', icon: 'fa-layer-group', kw: 'visualization overview automatic auto histogram heatmap missing pairplot outlier distribution category all' },
    { label: 'Univariate Visualization', page: 'univariate-page', icon: 'fa-chart-simple', kw: 'visualization univariate per variable histogram boxplot density violin chart' },
    { label: 'Bivariate Visualization', page: 'bivariate-page', icon: 'fa-circle-dot', kw: 'visualization bivariate scatter regression bubble' },
    { label: 'Multivariate Visualization', page: 'multivariate-page', icon: 'fa-chart-area', kw: 'visualization multivariate correlation heatmap pairplot bubble parallel relationship' },
    { label: 'Time Series', page: 'timeseries-page', icon: 'fa-wave-square', kw: 'visualization time series trend moving average' },
    { label: 'Interpretation & Insights', page: 'interpretation-page', icon: 'fa-lightbulb', kw: 'insight interpretation auto findings' },
    { label: 'Reports', page: 'reports-page', icon: 'fa-file-pdf', kw: 'report pdf export generate' },
    { label: 'Download', page: 'download-page', icon: 'fa-download', kw: 'download export csv excel json original cleaned' },
    { label: 'About Us', page: 'about-page', icon: 'fa-circle-info', kw: 'about us team group members project academic feedback kritik saran tentang kami anggota kelompok' },
];

let SEARCH_COLUMNS = [];

function initSearch() {
    const input = document.getElementById('globalSearch');
    const box = document.getElementById('searchResults');
    if (!input || !box) return;

    // Pull dataset column names for advanced search (if a dataset is loaded)
    fetch('/api/columns').then(r => r.json()).then(c => {
        SEARCH_COLUMNS = [...(c.numeric || []), ...(c.categorical || []), ...(c.datetime || [])];
    }).catch(() => {});

    let active = -1;
    const run = () => {
        const q = input.value.trim().toLowerCase();
        if (!q) { box.classList.remove('show'); box.innerHTML = ''; return; }
        let html = '';

        // 1) Pages / sections
        const pages = SEARCH_PAGES.filter(p =>
            p.label.toLowerCase().includes(q) || p.kw.includes(q));
        if (pages.length) {
            html += '<div class="search-group-label">Pages</div>';
            pages.slice(0, 6).forEach(p => {
                html += `<button class="search-item" data-go="${p.page}"><i class="fa-solid ${p.icon}"></i> ${p.label}<small>page</small></button>`;
            });
        }

        // 2) Dataset columns -> jump to numerical/categorical stats
        const cols = SEARCH_COLUMNS.filter(c => String(c).toLowerCase().includes(q));
        if (cols.length) {
            html += '<div class="search-group-label">Dataset Columns</div>';
            cols.slice(0, 6).forEach(c => {
                html += `<button class="search-item" data-go="numerical-page"><i class="fa-solid fa-table-columns"></i> ${c}<small>column</small></button>`;
            });
        }

        // 3) Insights
        const ins = (window.SEARCH_INSIGHTS || []).filter(i => String(i).toLowerCase().includes(q));
        if (ins.length) {
            html += '<div class="search-group-label">Insights</div>';
            ins.slice(0, 4).forEach(i => {
                html += `<button class="search-item" data-go="interpretation-page"><i class="fa-solid fa-lightbulb"></i> ${i}<small>insight</small></button>`;
            });
        }

        if (!html) html = '<div class="search-empty">No matches found.</div>';
        box.innerHTML = html;
        box.classList.add('show');
        active = -1;

        box.querySelectorAll('.search-item').forEach(it => {
            it.addEventListener('click', () => {
                const go = it.getAttribute('data-go');
                if (go) showPage(go);
                box.classList.remove('show');
                input.value = '';
            });
        });
    };

    input.addEventListener('input', run);
    input.addEventListener('focus', () => { if (input.value.trim()) run(); });
    input.addEventListener('keydown', (e) => {
        const items = box.querySelectorAll('.search-item');
        if (!items.length) return;
        if (e.key === 'ArrowDown') { e.preventDefault(); active = (active + 1) % items.length; }
        else if (e.key === 'ArrowUp') { e.preventDefault(); active = (active - 1 + items.length) % items.length; }
        else if (e.key === 'Enter') { e.preventDefault(); (items[active] || items[0]).click(); return; }
        else return;
        items.forEach((it, i) => it.classList.toggle('active', i === active));
    });
}

// ======================
// CLOSE DROPDOWNS ON OUTSIDE CLICK
// ======================
function closeAllDropdowns(except) {
    [document.getElementById('notifDropdown'),
     document.getElementById('searchResults'),
     document.querySelector('.profile-menu')].forEach(el => {
        if (el && el !== except) { el.classList.remove('show'); el.classList.remove('show-menu'); }
    });
}

document.addEventListener('click', () => {
    const box = document.getElementById('searchResults');
    if (box) box.classList.remove('show');
    const dd = document.getElementById('notifDropdown');
    if (dd) dd.classList.remove('show');
    const pm = document.querySelector('.profile-menu');
    if (pm) pm.classList.remove('show-menu');
    const pw = document.getElementById('profileDropdown');
    if (pw) pw.classList.remove('open');
});

// ======================
// TOPBAR SHADOW ON SCROLL
// ======================
window.addEventListener('scroll', () => {
    const tb = document.querySelector('.topbar');
    if (tb) tb.classList.toggle('scrolled', window.scrollY > 4);
}, { passive: true });

// ======================
// INTERPRETATION TABLE (REVISI 1)
// Renders structured, bilingual interpretation rows as a formal table.
// Reacts to the global language toggle (window.AppLang).
// ======================
(function () {
    function currentLang() {
        try { if (window.AppLang && window.AppLang.get) return window.AppLang.get(); } catch (e) {}
        try { return localStorage.getItem('lang') || 'id'; } catch (e) {}
        return 'id';
    }

    function esc(s) {
        return String(s == null ? '' : s)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;')
            .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    function renderInterpTable() {
        var body = document.getElementById('interp-table-body');
        var dataEl = document.getElementById('interp-data');
        if (!body || !dataEl) return;
        var rows;
        try { rows = JSON.parse(dataEl.textContent || '[]'); } catch (e) { rows = []; }
        var lang = currentLang();
        if (!rows.length) {
            body.innerHTML = '<tr><td colspan="4" style="text-align:center;padding:24px;color:var(--text-secondary);">' +
                (lang === 'id' ? 'Tidak ada interpretasi.' : 'No interpretation available.') + '</td></tr>';
            return;
        }
        var html = '';
        for (var i = 0; i < rows.length; i++) {
            var r = rows[i];
            var type = lang === 'id' ? (r.type_id || r.type_en) : (r.type_en || r.type_id);
            var interp = lang === 'id' ? (r.interp_id || r.interp_en) : (r.interp_en || r.interp_id);
            html += '<tr>' +
                '<td><span class="interp-badge">' + esc(type) + '</span></td>' +
                '<td class="interp-var">' + esc(r.variable) + '</td>' +
                '<td class="interp-result">' + esc(r.result) + '</td>' +
                '<td class="interp-interp">' + esc(interp) + '</td>' +
                '</tr>';
        }
        body.innerHTML = html;
    }

    window.renderInterpTable = renderInterpTable;

    // Re-render when the global language changes (wrap setLanguage once available).
    function hookLang() {
        if (window.setLanguage && !window.setLanguage.__interpHooked) {
            var orig = window.setLanguage;
            window.setLanguage = function (l) {
                var res = orig.apply(this, arguments);
                try { renderInterpTable(); } catch (e) {}
                return res;
            };
            window.setLanguage.__interpHooked = true;
        }
    }

    function init() { hookLang(); renderInterpTable(); }
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else { init(); }
})();
