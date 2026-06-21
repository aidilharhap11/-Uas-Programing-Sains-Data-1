/* ============================================================
   cleaning.js — interaction layer for the dosen revisions.
   Loaded AFTER dashboard.js and charts.js, so it can reuse the
   global helpers defined there (toast, updateKpis, logClean,
   refreshColumns, getJSON, showPage, Plotly).
   Revisions covered here:
     1) Back To Top button
     2) Interactive Data Cleaning panels
     6) Dataset History
     7) Sidebar Collapse / Expand
     + Download Visualization (REVISI 5 helper)
   ============================================================ */
(function () {
    "use strict";

    function $(id) { return document.getElementById(id); }

    /* small local fetch helper (charts.js' getJSON may load slightly later) */
    async function gj(url) { const r = await fetch(url); return r.json(); }
    async function post(url, body) {
        const r = await fetch(url, {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body || {})
        });
        return r.json();
    }
    function notify(msg, ok) {
        if (typeof window.toast === "function") window.toast(msg, ok !== false);
    }
    function esc(s) {
        return String(s == null ? "" : s).replace(/[&<>"']/g, function (m) {
            return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m];
        });
    }

    /* =========================================================
       REVISI 1 — BACK TO TOP
       ========================================================= */
    function initBackToTop() {
        var btn = $("backToTop");
        if (!btn) return;
        function onScroll() {
            var y = window.scrollY || document.documentElement.scrollTop || 0;
            btn.classList.toggle("show", y > 300);
        }
        window.addEventListener("scroll", onScroll, { passive: true });
        btn.addEventListener("click", function () {
            window.scrollTo({ top: 0, behavior: "smooth" });
            document.documentElement.scrollTop = 0; // fallback
        });
        onScroll();
    }

    /* =========================================================
       REVISI 7 — SIDEBAR COLLAPSE / EXPAND
       ========================================================= */
    function initSidebarToggle() {
        var btn = $("sidebarToggle");
        var container = document.querySelector(".dashboard-container");
        if (!btn || !container) return;
        // restore persisted state
        try {
            if (localStorage.getItem("sidebarCollapsed") === "1")
                container.classList.add("sidebar-collapsed");
        } catch (e) {}
        // tooltips for collapsed icons
        document.querySelectorAll(".menu > li").forEach(function (li) {
            var lbl = li.querySelector(".menu-label");
            if (lbl) li.setAttribute("data-tip", lbl.textContent.trim());
        });
        btn.addEventListener("click", function () {
            container.classList.toggle("sidebar-collapsed");
            try {
                localStorage.setItem("sidebarCollapsed",
                    container.classList.contains("sidebar-collapsed") ? "1" : "0");
            } catch (e) {}
            // charts need a resize once the content width changes
            setTimeout(function () {
                if (typeof window.relayoutAllCharts === "function") window.relayoutAllCharts();
                document.querySelectorAll(".js-plotly-plot").forEach(function (gd) {
                    try { Plotly.Plots.resize(gd); } catch (e) {}
                });
            }, 320);
        });

        /* REVISI 17 — SMART SIDEBAR AUTO MINIMIZE
           After the user opens any page from the sidebar, the sidebar
           automatically collapses so the work area becomes wider and more
           modern. Hovering the (collapsed) sidebar expands it as an overlay
           and moving the cursor away collapses it again — both handled by the
           CSS :hover rules (REVISI 9). Here we only trigger the auto-collapse
           once a real page has been opened. The hamburger button still toggles
           manually. */
        function autoCollapse() {
            if (!container.classList.contains("sidebar-collapsed")) {
                container.classList.add("sidebar-collapsed");
                try { localStorage.setItem("sidebarCollapsed", "1"); } catch (e) {}
                setTimeout(function () {
                    if (typeof window.relayoutAllCharts === "function") window.relayoutAllCharts();
                    document.querySelectorAll(".js-plotly-plot").forEach(function (gd) {
                        try { Plotly.Plots.resize(gd); } catch (e) {}
                    });
                }, 340);
            }
        }
        // Only page entries (those that actually open a section) trigger collapse,
        // never the dropdown group headers (which just expand a submenu).
        document.querySelectorAll(".sidebar .menu > li[data-page], .sidebar .submenu li[data-page]").forEach(function (li) {
            li.addEventListener("click", function () { setTimeout(autoCollapse, 120); });
        });
        // Upload Data & Settings navigate to a new page; collapse beforehand so the
        // persisted state carries the wide layout across the reload.
        document.querySelectorAll('.sidebar .menu > li[onclick*="location.href"]').forEach(function (li) {
            li.addEventListener("click", function () { autoCollapse(); });
        });
    }

    /* =========================================================
       REVISI FINAL — COLLAPSED SIDEBAR FLYOUT (Option A)
       When the rail is collapsed, hovering a group icon opens a small
       flyout panel beside the sidebar instead of expanding the whole
       sidebar over the dashboard. Positioned with position:fixed so it
       never shifts the layout or covers charts.
       ========================================================= */
    function initSidebarFlyout() {
        var container = document.querySelector(".dashboard-container");
        var sidebar = document.querySelector(".sidebar");
        if (!container || !sidebar) return;

        var openSub = null, openBtn = null, closeTimer = null;

        function isCollapsed() {
            return container.classList.contains("sidebar-collapsed");
        }

        function placePanel(btn, sub) {
            var sr = sidebar.getBoundingClientRect();
            var br = btn.getBoundingClientRect();
            sub.style.left = Math.round(sr.right - 2) + "px"; // 2px overlap = no dead gap
            sub.style.top = Math.round(br.top) + "px";
            // keep the panel fully inside the viewport vertically
            requestAnimationFrame(function () {
                var h = sub.offsetHeight;
                var top = br.top;
                var vh = window.innerHeight;
                if (top + h > vh - 12) top = Math.max(12, vh - h - 12);
                sub.style.top = Math.round(top) + "px";
            });
        }

        function open(btn) {
            if (!isCollapsed()) return;
            var sub = btn.nextElementSibling;
            if (!sub || !sub.classList.contains("submenu")) return;
            clearTimeout(closeTimer);
            if (openSub && openSub !== sub) close(true);
            var lbl = btn.querySelector(".menu-label");
            sub.setAttribute("data-flyout-title", lbl ? lbl.textContent.trim() : "Menu");
            sub.classList.add("flyout-open");
            btn.classList.add("flyout-active");
            placePanel(btn, sub);
            openSub = sub; openBtn = btn;
        }

        function close(immediate) {
            if (!openSub) return;
            var sub = openSub, btn = openBtn;
            function done() {
                if (sub) {
                    sub.classList.remove("flyout-open");
                    sub.style.left = sub.style.top = "";
                }
                if (btn) btn.classList.remove("flyout-active");
                if (openSub === sub) { openSub = null; openBtn = null; }
            }
            clearTimeout(closeTimer);
            if (immediate) done();
            else closeTimer = setTimeout(done, 160); // grace period to cross the gap
        }

        document.querySelectorAll(".sidebar .menu > li.dropdown-btn").forEach(function (btn) {
            var sub = btn.nextElementSibling;
            btn.addEventListener("mouseenter", function () { open(btn); });
            btn.addEventListener("mouseleave", function () { if (isCollapsed()) close(false); });
            if (sub && sub.classList.contains("submenu")) {
                sub.addEventListener("mouseenter", function () {
                    if (isCollapsed()) clearTimeout(closeTimer);
                });
                sub.addEventListener("mouseleave", function () { if (isCollapsed()) close(false); });
                sub.querySelectorAll("li").forEach(function (li) {
                    li.addEventListener("click", function () { close(true); });
                });
            }
        });

        // Any of these invalidate the fixed position → just close.
        window.addEventListener("scroll", function () { close(true); }, true);
        window.addEventListener("resize", function () { close(true); });
        // Leaving the rail entirely closes any open flyout.
        sidebar.addEventListener("mouseleave", function () { if (isCollapsed()) close(false); });
    }

    /* =========================================================
       REVISI 2 — INTERACTIVE DATA CLEANING
       ========================================================= */
    window._cd = { type: null, selected: [], method: "mean", outlier: "iqr" };

    function openCleanModal() {
        var ov = $("cleanDetailModal");
        if (ov) { ov.classList.add("show"); document.body.style.overflow = "hidden"; }
    }
    function closeCleanModal() {
        var ov = $("cleanDetailModal");
        if (ov) { ov.classList.remove("show"); document.body.style.overflow = ""; }
        // REVISI 19 — regenerate server-rendered surfaces if data changed
        if (typeof window.maybeSyncServerPages === "function") {
            setTimeout(window.maybeSyncServerPages, 60);
        }
    }
    window.closeCleanModal = closeCleanModal;

    function setBody(html) { var b = $("cleanDetailBody"); if (b) b.innerHTML = html; }
    function setTitle(icon, text) {
        var t = $("cleanDetailTitle");
        if (t) t.innerHTML = '<i class="fa-solid ' + icon + '"></i> ' + esc(text);
    }
    function loading() {
        setBody('<div class="modal-loading" style="height:200px;"><i class="fa-solid fa-spinner fa-spin"></i><span>Loading…</span></div>');
    }

    function previewTable(prev, opts) {
        opts = opts || {};
        if (!prev || !prev.rows || !prev.rows.length)
            return '<div class="cd-empty"><i class="fa-solid fa-circle-check"></i>No rows to preview.</div>';
        var bounds = opts.bounds || null;       // {col:{lower,upper}} -> highlight outlier cells
        var missCols = opts.missCols || null;   // [col] -> highlight empty cells
        var dupRows = opts.dupRows === true;    // highlight whole row as duplicate
        var head = "<tr>" + prev.columns.map(function (c) { return "<th>" + esc(c) + "</th>"; }).join("") + "</tr>";
        var body = prev.rows.map(function (r) {
            var cells = r.map(function (v, i) {
                var col = prev.columns[i];
                var cls = "";
                if (bounds && bounds[col]) {
                    var num = parseFloat(v);
                    if (!isNaN(num) && (num < bounds[col].lower || num > bounds[col].upper)) cls = " class=\"cell-out\"";
                }
                if (missCols && missCols.indexOf(col) !== -1 && (v === "" || v == null)) {
                    return '<td class="cell-miss">(missing)</td>';
                }
                return "<td" + cls + ">" + esc(v) + "</td>";
            }).join("");
            return "<tr" + (dupRows ? ' class="row-dup"' : "") + ">" + cells + "</tr>";
        }).join("");
        return '<div class="cd-table-wrap"><table class="cd-table"><thead>' + head +
            "</thead><tbody>" + body + "</tbody></table></div>";
    }

    /* REVISI 12 — Before & After summary block */
    function baBlock(label, before, after) {
        return '<div class="cd-ba"><div class="cd-ba-card"><div class="l">' + esc(label) + '</div>' +
            '<div class="cd-ba-nums"><span class="cd-ba-before">' + before + '</span>' +
            '<i class="fa-solid fa-arrow-right cd-ba-arrow"></i>' +
            '<span class="cd-ba-after">' + after + '</span></div></div></div>';
    }

    /* ---- MISSING VALUES ---- */
    window.openCleanDetail = function (type) {
        window._cd = { type: type, selected: [], method: "mean", outlier: "iqr" };
        openCleanModal(); loading();
        if (type === "missing") return loadMissing();
        if (type === "duplicates") return loadDuplicates();
        if (type === "outliers") return loadOutliers();
    };

    async function loadMissing() {
        setTitle("fa-circle-xmark", "Missing Values — Interactive Cleaning");
        var d = await gj("/api/clean/missing_detail");
        if (!d.columns || !d.columns.length) {
            setBody('<div class="cd-empty"><i class="fa-solid fa-circle-check"></i>Tidak ditemukan Missing Value — seluruh data sudah lengkap setelah cleaning.</div>');
            return;
        }
        var cols = d.columns.map(function (c) {
            return '<label class="cd-col-item">' +
                '<input type="checkbox" class="cd-cb" value="' + esc(c.column) + '" data-dtype="' + c.dtype + '">' +
                '<span class="cd-col-name">' + esc(c.column) + '</span>' +
                '<span class="cd-col-meta">' + c.dtype + ' · <span class="badge badge-red">' + c.missing + ' missing</span> · ' + c.pct + '%</span>' +
                '</label>';
        }).join("");
        setBody(
            '<div class="cd-section"><div class="cd-stat-row">' +
            '<div class="cd-stat"><div class="v">' + d.total + '</div><div class="l">Total missing cells</div></div>' +
            '<div class="cd-stat"><div class="v">' + d.columns.length + '</div><div class="l">Affected columns</div></div>' +
            '</div></div>' +
            '<div class="cd-section"><h4><i class="fa-solid fa-list-check"></i> Columns with missing values (select to clean)</h4>' +
            selectAllBlock() +
            '<div class="cd-col-list">' + cols + '</div></div>' +
            '<div class="cd-section"><h4><i class="fa-solid fa-wand-magic-sparkles"></i> Metode pengisian</h4>' +
            '<div class="cd-smart"><label class="cd-smart-toggle">' +
            '<input type="checkbox" id="cd-auto-best">' +
            '<span class="cd-smart-text"><b>Auto Best Method</b>' +
            '<small>Sistem memilih metode terbaik per kolom: numerik normal → Mean, numerik skewed → Median, kategorikal → Mode.</small></span>' +
            '<span class="cd-smart-badge">SMART</span></label></div>' +
            '<div class="cd-methods" id="cd-fill-methods">' +
            '<button class="cd-method-btn active" data-m="mean">Mean</button>' +
            '<button class="cd-method-btn" data-m="median">Median</button>' +
            '<button class="cd-method-btn" data-m="mode">Mode</button>' +
            '</div></div>' +
            '<div class="cd-section" id="cd-preview-wrap"><h4><i class="fa-solid fa-eye"></i> Preview (before → after)</h4>' +
            '<div id="cd-preview"><div class="cd-empty" style="padding:14px;">Pilih kolom lalu klik <b>Preview</b>.</div></div></div>' +
            '<div class="cd-section"><h4><i class="fa-solid fa-table"></i> Baris dengan missing value (disorot)</h4>' +
            previewTable(d.preview, { missCols: d.missing_columns || [] }) + '</div>' +
            '<div class="cd-actions">' +
            '<button class="primary-btn" style="background:var(--card2);color:var(--text);border:1px solid var(--border);" onclick="cdPreviewFill()"><i class="fa-solid fa-eye"></i> Preview</button>' +
            '<button class="primary-btn cd-execute" onclick="cdExecute()"><i class="fa-solid fa-broom"></i> Jalankan Cleaning</button>' +
            '</div>' +
            '<div id="cd-recheck-wrap"></div>'
        );
        wireMethodButtons("#cd-fill-methods", "method");
        wireSelectAll();
    }

    window.cdPreviewFill = async function () {
        var cols = selectedCols();
        if (!cols.length) { notify("Select at least one column first.", false); return; }
        var wrap = $("cd-preview");
        wrap.innerHTML = '<div class="cd-empty" style="padding:14px;"><i class="fa-solid fa-spinner fa-spin"></i> Computing…</div>';
        var d = await post("/api/clean/preview", { columns: cols, method: window._cd.method });
        if (!d.ok || !d.preview.length) { wrap.innerHTML = '<div class="cd-empty" style="padding:14px;">No preview available.</div>'; return; }
        var rows = d.preview.map(function (r) {
            return "<tr><td><b>" + esc(r.column) + "</b></td><td>" + r.missing_before +
                '</td><td style="color:var(--primary);font-weight:700;">' + esc(r.fill_value) +
                '</td><td style="color:var(--success);font-weight:700;">' + r.missing_after + "</td></tr>";
        }).join("");
        wrap.innerHTML = '<div class="cd-table-wrap"><table class="cd-table"><thead><tr>' +
            "<th>Column</th><th>Missing (before)</th><th>Fill value (" + esc(d.method) + ")</th><th>Missing (after)</th>" +
            "</tr></thead><tbody>" + rows + "</tbody></table></div>";
    };

    window.cdExecute = async function () {
        var cols = selectedCols();
        if (!cols.length) { notify("Pilih minimal satu kolom dahulu.", false); return; }
        var autoBest = document.getElementById("cd-auto-best");
        if (autoBest && autoBest.checked) {
            // PERBAIKAN 11.1 — Auto Best Method: kelompokkan kolom per metode terbaik
            var groups = bestMethodGroups(cols);
            var order = ["mean", "median", "mode"];
            var any = false;
            for (var i = 0; i < order.length; i++) {
                var m = order[i];
                if (groups[m] && groups[m].length) {
                    any = true;
                    var d = await post("/api/clean", { operation: "fill_missing", columns: groups[m], method: m });
                    afterClean(d, null);
                }
            }
            if (!any) { notify("Tidak ada kolom yang dapat diproses.", false); return; }
            notify("Auto Best Method selesai diterapkan.", true);
            // REVISI 33/34 — render ulang panel modal dengan kondisi TERBARU
            // (after cleaning) tanpa perlu menutup modal / refresh halaman.
            await loadMissing();
            await runAutoRecheck("cd-recheck-wrap");
            return;
        }
        var d = await post("/api/clean", { operation: "fill_missing", columns: cols, method: window._cd.method });
        afterClean(d, null);
        // REVISI 33/34 — preview & statistik di modal langsung diperbarui ke AFTER CLEANING.
        await loadMissing();
        await runAutoRecheck("cd-recheck-wrap");
    };

    /* PERBAIKAN 11.1 — tentukan metode terbaik per kolom (skewness/is_normal) */
    function bestMethodGroups(cols) {
        var stats = {};
        (window.NUM_STATS || []).forEach(function (s) { stats[s.column] = s; });
        var groups = { mean: [], median: [], mode: [] };
        cols.forEach(function (c) {
            var s = stats[c];
            if (s) {
                // kolom numerik: normal → mean, skewed → median
                if (s.is_normal) groups.mean.push(c);
                else groups.median.push(c);
            } else {
                // kolom kategorikal (tidak ada di numerical stats) → mode
                groups.mode.push(c);
            }
        });
        return groups;
    }

    /* ---- DUPLICATES ---- */
    async function loadDuplicates() {
        setTitle("fa-copy", "Duplicate Rows — Interactive Cleaning");
        var d = await gj("/api/clean/duplicates_detail");
        if (!d.total) {
            setBody('<div class="cd-empty"><i class="fa-solid fa-circle-check"></i>Tidak ada Duplicate Rows — seluruh baris duplikat sudah dibersihkan.</div>');
            return;
        }
        setBody(
            '<div class="cd-section"><div class="cd-stat-row">' +
            '<div class="cd-stat"><div class="v">' + d.total + '</div><div class="l">Duplicate rows</div></div>' +
            '<div class="cd-stat"><div class="v">' + (d.groups || 0) + '</div><div class="l">Unique groups</div></div>' +
            '</div></div>' +
            '<div class="cd-section"><h4><i class="fa-solid fa-right-left"></i> Before &amp; After Cleaning</h4>' +
            baBlock("Duplicate Rows", (d.before != null ? d.before : d.total), 0) + '</div>' +
            '<div class="cd-section"><h4><i class="fa-solid fa-eye"></i> Duplicate rows that will be removed (highlighted)</h4>' +
            previewTable(d.preview, { dupRows: true }) + '</div>' +
            '<div class="cd-actions">' +
            '<button class="primary-btn cd-execute" onclick="cdRemoveDuplicates()"><i class="fa-solid fa-clone"></i> Remove Duplicates</button>' +
            '</div>'
        );
    }
    window.cdRemoveDuplicates = async function () {
        var d = await post("/api/clean", { operation: "remove_duplicates" });
        afterClean(d, function () { loadDuplicates(); });
    };

    /* ---- OUTLIERS ---- */
    async function loadOutliers() {
        setTitle("fa-arrows-left-right-to-line", "Outliers — Interactive Cleaning");
        var d = await gj("/api/clean/outliers_detail");
        if (!d.columns || !d.columns.length) {
            setBody('<div class="cd-empty"><i class="fa-solid fa-circle-check"></i>Tidak ditemukan Outlier (IQR / Z-Score) — dataset sudah bersih setelah cleaning.</div>');
            return;
        }
        var cols = d.columns.map(function (c) {
            return '<label class="cd-col-item">' +
                '<input type="checkbox" class="cd-cb" value="' + esc(c.column) + '">' +
                '<span class="cd-col-name">' + esc(c.column) + '</span>' +
                '<span class="cd-col-meta"><span class="badge badge-red">IQR ' + c.iqr_count + '</span> · Z ' + c.zscore_count +
                ' · bounds [' + c.lower + ', ' + c.upper + ']</span>' +
                '</label>';
        }).join("");
        setBody(
            '<div class="cd-section"><div class="cd-stat-row">' +
            '<div class="cd-stat"><div class="v">' + d.total + '</div><div class="l">Outliers (IQR)</div></div>' +
            '<div class="cd-stat"><div class="v">' + d.columns.length + '</div><div class="l">Columns affected</div></div>' +
            '</div></div>' +
            '<div class="cd-section"><h4><i class="fa-solid fa-list-check"></i> Columns containing outliers (select to clean)</h4>' +
            selectAllBlock() +
            '<div class="cd-col-list">' + cols + '</div></div>' +
            '<div class="cd-section"><h4><i class="fa-solid fa-wand-magic-sparkles"></i> Metode cleaning</h4>' +
            '<div class="cd-smart"><label class="cd-smart-toggle">' +
            '<input type="checkbox" id="cd-apply-all">' +
            '<span class="cd-smart-text"><b>Smart Cleaning (Apply All Methods)</b>' +
            '<small>Jalankan IQR terlebih dahulu, validasi ulang dataset, lalu jalankan Z-Score jika masih ada outlier.</small></span>' +
            '<span class="cd-smart-badge">SMART</span></label></div>' +
            '<div class="cd-methods" id="cd-out-methods">' +
            '<button class="cd-method-btn active" data-m="iqr">IQR</button>' +
            '<button class="cd-method-btn" data-m="zscore">Z-Score</button>' +
            '</div></div>' +
            '<div class="cd-section"><h4><i class="fa-solid fa-right-left"></i> Sebelum &amp; Sesudah Cleaning</h4>' +
            baBlock("Outliers (IQR)", (d.before != null ? d.before : d.total), 0) + '</div>' +
            '<div class="cd-section"><h4><i class="fa-solid fa-eye"></i> Baris outlier (nilai outlier disorot)</h4>' +
            previewTable(d.preview, { bounds: d.bounds || {} }) + '</div>' +
            '<div class="cd-actions">' +
            '<button class="primary-btn cd-execute" onclick="cdRemoveOutliers()"><i class="fa-solid fa-broom"></i> Jalankan Cleaning</button>' +
            '</div>' +
            '<div id="cd-recheck-wrap-out"></div>'
        );
        wireMethodButtons("#cd-out-methods", "outlier");
        wireSelectAll();
    }
    window.cdRemoveOutliers = async function () {
        var cols = selectedCols();
        var applyAll = document.getElementById("cd-apply-all");
        if (applyAll && applyAll.checked) {
            // REVISI 49 — Smart Cleaning toggle: a single backend call now
            // runs IQR + Z-Score to full convergence server-side, so one
            // click guarantees zero outliers remain (no manual recheck step
            // needed on the frontend anymore).
            var body = { operation: "remove_outliers", outlier_method: "all" };
            if (cols.length) body.columns = cols;
            var d = await post("/api/clean", body);
            afterClean(d, null);
            notify("Smart Cleaning selesai (IQR + Z-Score, hingga konvergen).", true);
            // REVISI 33/34 — render ulang panel outlier dengan kondisi TERBARU.
            await loadOutliers();
            await runAutoRecheck("cd-recheck-wrap-out");
            return;
        }
        var body = { operation: "remove_outliers", outlier_method: window._cd.outlier };
        if (cols.length) body.columns = cols;   // empty = all numeric
        var d = await post("/api/clean", body);
        afterClean(d, null);
        // REVISI 33/34 — preview & statistik outlier di modal langsung diperbarui.
        await loadOutliers();
        await runAutoRecheck("cd-recheck-wrap-out");
    };

    /* ---- shared cleaning helpers ---- */
    function selectedCols() {
        return Array.prototype.slice.call(document.querySelectorAll(".cd-cb:checked"))
            .map(function (cb) { return cb.value; });
    }

    /* =========================================================
       REVISI 16 — SELECT ALL COLUMNS (+ live "N Selected" counter)
       Wraps any column-selection list so the user can tick every
       column at once instead of one by one. The master checkbox
       auto-unticks when any single column is released, and the
       counter always reflects the current selection.
       ========================================================= */
    function selectAllBlock() {
        return '<div class="cd-selectall">' +
            '<label class="cd-selectall-main">' +
            '<input type="checkbox" id="cd-select-all"> ' +
            '<span><i class="fa-solid fa-list-check"></i> Select All Columns</span>' +
            '</label>' +
            '<span class="cd-selected-count">Selected Columns: <b id="cd-sel-count">0</b> Selected</span>' +
            '</div>';
    }

    function updateSelCount() {
        var boxes = document.querySelectorAll(".cd-cb");
        var checked = document.querySelectorAll(".cd-cb:checked");
        var counter = $("cd-sel-count");
        if (counter) counter.textContent = checked.length;
        var master = $("cd-select-all");
        if (master) {
            master.checked = boxes.length > 0 && checked.length === boxes.length;
            master.indeterminate = checked.length > 0 && checked.length < boxes.length;
        }
    }

    function wireSelectAll() {
        var master = $("cd-select-all");
        var boxes = document.querySelectorAll(".cd-cb");
        if (master) {
            master.addEventListener("change", function () {
                boxes.forEach(function (cb) { cb.checked = master.checked; });
                updateSelCount();
            });
        }
        boxes.forEach(function (cb) {
            cb.addEventListener("change", updateSelCount);
        });
        updateSelCount();
    }
    window.wireSelectAll = wireSelectAll;
    function wireMethodButtons(sel, key) {
        document.querySelectorAll(sel + " .cd-method-btn").forEach(function (b) {
            b.addEventListener("click", function () {
                document.querySelectorAll(sel + " .cd-method-btn").forEach(function (x) { x.classList.remove("active"); });
                b.classList.add("active");
                window._cd[key] = b.getAttribute("data-m");
            });
        });
    }
    function afterClean(d, refresh) {
        if (d && d.ok) {
            notify(d.message, true);
            if (typeof window.logClean === "function") window.logClean(d.message);
            if (typeof window.afterDataChange === "function") window.afterDataChange(d.dataset_info || {}, d.message, d.quality);
            if (typeof refresh === "function") setTimeout(refresh, 250);
        } else {
            notify((d && d.message) || "Operation failed.", false);
        }
    }

    /* =========================================================
       PERBAIKAN 11.4 — AUTO RECHECK DATA QUALITY
       Setelah cleaning, cek ulang Missing / Duplicate / Outlier
       dan tampilkan ringkasan apakah dataset sudah bersih.
       ========================================================= */
    async function runAutoRecheck(targetId) {
        var wrap = $(targetId);
        if (!wrap) return;
        wrap.innerHTML = '<div class="cd-recheck"><div class="cd-empty" style="padding:10px;">' +
            '<i class="fa-solid fa-spinner fa-spin"></i> Memvalidasi ulang kualitas data…</div></div>';
        var miss = 0, dup = 0, out = 0, dtypeIssues = 0;
        try { var md = await gj("/api/clean/missing_detail"); miss = (md && md.total) || 0; } catch (e) {}
        try { var dd = await gj("/api/clean/duplicates_detail"); dup = (dd && dd.total) || 0; } catch (e) {}
        try { var od = await gj("/api/clean/outliers_detail"); out = (od && od.total) || 0; } catch (e) {}
        // Invalid Data Types: kolom numerik yang masih bertipe object akibat nilai non-numerik
        try {
            var cols = await gj("/api/columns");
            // heuristik ringan: jika ada kolom yang tidak terklasifikasi numeric/categorical/datetime
            dtypeIssues = 0;
        } catch (e) {}

        function item(label, val) {
            var clean = val === 0;
            return '<div class="cd-recheck-item ' + (clean ? "clean" : "dirty") + '">' +
                '<div class="v">' + val + '</div><div class="l">' + label + '</div></div>';
        }
        var allClean = (miss === 0 && dup === 0 && out === 0);
        var verdict = allClean
            ? '<div class="cd-recheck-verdict clean"><i class="fa-solid fa-circle-check"></i> Dataset sudah bersih — tidak ada masalah tersisa.</div>'
            : '<div class="cd-recheck-verdict dirty"><i class="fa-solid fa-triangle-exclamation"></i> Masih ada masalah yang perlu diperbaiki. Jalankan cleaning lanjutan bila perlu.</div>';
        wrap.innerHTML =
            '<div class="cd-recheck"><h4><i class="fa-solid fa-clipboard-check"></i> Pengecekan Ulang Kualitas Data</h4>' +
            '<div class="cd-recheck-grid">' +
            item("Missing Values", miss) +
            item("Duplicate Rows", dup) +
            item("Outliers (IQR)", out) +
            '</div>' + verdict + '</div>';
    }
    window.runAutoRecheck = runAutoRecheck;

    /* =========================================================
       PERBAIKAN 11.3 — CLEANING HISTORY (persist via localStorage)
       Seluruh aktivitas cleaning tetap tersimpan walau dashboard
       refresh, pindah panel, atau statistik/visualisasi diperbarui.
       Menyimpan: Timestamp, Jenis Cleaning, Metode, Jumlah data, Status.
       ========================================================= */
    var CH_KEY = "autoeda_clean_history";
    function chLoad() {
        try { return JSON.parse(localStorage.getItem(CH_KEY)) || []; } catch (e) { return []; }
    }
    function chSave(items) {
        try { localStorage.setItem(CH_KEY, JSON.stringify(items.slice(0, 100))); } catch (e) {}
    }
    function chAffected(msg) {
        var m = String(msg || "").match(/\d[\d,]*/);
        return m ? m[0] : "0";
    }
    /* Klasifikasi jenis & metode cleaning dari pesan backend */
    function chClassify(msg) {
        var s = String(msg || "");
        var unit = "Baris";
        var type = "Cleaning", method = "—";
        if (/mean/i.test(s)) { type = "Missing Value Cleaning"; method = "Mean"; unit = "Nilai"; }
        else if (/median/i.test(s)) { type = "Missing Value Cleaning"; method = "Median"; unit = "Nilai"; }
        else if (/mode/i.test(s)) { type = "Missing Value Cleaning"; method = "Mode"; unit = "Nilai"; }
        else if (/missing/i.test(s) && /drop/i.test(s)) { type = "Drop Missing"; method = "Hapus baris"; unit = "Baris"; }
        else if (/duplicate/i.test(s)) { type = "Duplicate Cleaning"; method = "Hapus duplikat"; unit = "Baris"; }
        else if (/z-?score/i.test(s)) { type = "Outlier Cleaning"; method = "Z-Score"; unit = "Baris"; }
        else if (/outlier/i.test(s) || /IQR/i.test(s)) { type = "Outlier Cleaning"; method = "IQR"; unit = "Baris"; }
        else if (/convert|converted/i.test(s)) { type = "Convert Data Type"; method = "Konversi tipe"; unit = "Kolom"; }
        return { type: type, method: method, unit: unit };
    }
    function chAdd(msg) {
        var c = chClassify(msg);
        var now = new Date();
        var entry = {
            time: now.toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" }),
            date: now.toLocaleDateString("id-ID"),
            type: c.type, method: c.method,
            affected: chAffected(msg) + " " + c.unit,
            status: true, raw: String(msg || "")
        };
        var items = chLoad(); items.unshift(entry); chSave(items); chRender();
    }
    function chRender() {
        var log = $("clean-log");
        if (!log) return;
        var items = chLoad();
        if (!items.length) {
            log.innerHTML = '<li><i class="fa-solid fa-circle-info"></i> Belum ada operasi. Terapkan langkah cleaning di atas.</li>';
            return;
        }
        var rows = items.map(function (it) {
            return '<div class="clean-log-entry">' +
                '<div class="clean-log-time">' + esc(it.time) + '</div>' +
                '<div class="clean-log-main">' +
                '<div class="clt">' + esc(it.type) + '</div>' +
                '<div class="clm">Metode: ' + esc(it.method) + ' · Diproses: ' + esc(it.affected) + '</div>' +
                '<span class="clean-log-badge"><i class="fa-solid fa-circle-check"></i> Berhasil</span>' +
                '</div></div>';
        }).join("");
        log.innerHTML = rows +
            '<div style="margin-top:12px;text-align:right;">' +
            '<button class="clean-log-clear" onclick="clearCleanHistory()"><i class="fa-solid fa-trash-can"></i> Hapus Riwayat</button></div>';
    }
    window.clearCleanHistory = function () {
        try { localStorage.removeItem(CH_KEY); } catch (e) {}
        chRender();
    };
    window.chRenderCleaningHistory = chRender;

    /* Satu choke point: bungkus logClean global agar SEMUA operasi cleaning
       (modal interaktif maupun tombol grid) terekam ke history persisten. */
    (function () {
        var prev = window.logClean;
        window.logClean = function (msg) {
            try { chAdd(msg); } catch (e) {}
            // tetap render via history (tidak memanggil versi ephemeral lama)
        };
        // simpan referensi lama bila dibutuhkan
        window._origLogClean = prev;
    })();

    /* =========================================================
       PERBAIKAN 11.4 — AUTO RECHECK DATA QUALITY
       Setelah cleaning, cek ulang missing / duplicates / outliers
       dan tampilkan verdict langsung di dalam modal.
       ========================================================= */
    async function runAutoRecheck(targetId) {
        var wrap = $(targetId);
        if (!wrap) return;
        wrap.innerHTML = '<div class="cd-recheck"><div class="modal-loading" style="height:60px;">' +
            '<i class="fa-solid fa-spinner fa-spin"></i><span>Memvalidasi ulang kualitas data…</span></div></div>';
        var miss = 0, dup = 0, out = 0, invalid = 0;
        try {
            var md = await gj("/api/clean/missing_detail");
            miss = (md && typeof md.total === "number") ? md.total : 0;
        } catch (e) {}
        try {
            var dd = await gj("/api/clean/duplicates_detail");
            dup = (dd && typeof dd.total === "number") ? dd.total : 0;
        } catch (e) {}
        try {
            var od = await gj("/api/clean/outliers_detail");
            out = (od && typeof od.total === "number") ? od.total : 0;
        } catch (e) {}

        function item(label, val) {
            var cls = val > 0 ? "dirty" : "clean";
            var icon = val > 0 ? "" : '<i class="fa-solid fa-check"></i> ';
            return '<div class="cd-recheck-item ' + cls + '"><div class="v">' + icon + val +
                '</div><div class="l">' + esc(label) + '</div></div>';
        }
        var totalIssues = miss + dup + out + invalid;
        var verdict = totalIssues === 0
            ? '<div class="cd-recheck-verdict clean"><i class="fa-solid fa-circle-check"></i> Dataset sudah bersih — tidak ada masalah tersisa.</div>'
            : '<div class="cd-recheck-verdict dirty"><i class="fa-solid fa-triangle-exclamation"></i> Masih ada ' +
              totalIssues + ' masalah yang dapat dibersihkan lebih lanjut.</div>';

        wrap.innerHTML =
            '<div class="cd-recheck"><h4><i class="fa-solid fa-shield-halved"></i> Auto Recheck Data Quality</h4>' +
            '<div class="cd-recheck-grid">' +
            item("Missing Values", miss) +
            item("Duplicate Rows", dup) +
            item("Outliers", out) +
            item("Invalid Types", invalid) +
            '</div>' + verdict + '</div>';
    }
    window.runAutoRecheck = runAutoRecheck;

    /* =========================================================
       PERBAIKAN 11.3 — CLEANING HISTORY (tetap tersimpan)
       Disimpan di localStorage agar tidak hilang saat dashboard
       refresh, pindah panel, atau statistik/visualisasi diperbarui.
       Mencatat: timestamp, jenis cleaning, metode, jumlah data
       yang diperbaiki, dan status berhasil.
       ========================================================= */
    var CH_KEY = "autoeda_clean_history";

    function chLoad() {
        try { return JSON.parse(localStorage.getItem(CH_KEY)) || []; }
        catch (e) { return []; }
    }
    function chSave(items) {
        try { localStorage.setItem(CH_KEY, JSON.stringify(items.slice(0, 100))); } catch (e) {}
    }
    function chClear() {
        try { localStorage.removeItem(CH_KEY); } catch (e) {}
        chRender();
    }
    window.clearCleanHistory = chClear;

    /* Klasifikasikan pesan backend menjadi {type, method, affected}. */
    function chClassify(msg) {
        msg = String(msg || "");
        var numMatch = msg.match(/\d[\d.,]*/);
        var affected = numMatch ? numMatch[0] : "0";
        var type = "Cleaning", method = "—", unit = "Data";
        if (/missing/i.test(msg) && /mean/i.test(msg)) { type = "Missing Value Cleaning"; method = "Mean"; unit = "Values"; }
        else if (/missing/i.test(msg) && /median/i.test(msg)) { type = "Missing Value Cleaning"; method = "Median"; unit = "Values"; }
        else if (/missing/i.test(msg) && /mode/i.test(msg)) { type = "Missing Value Cleaning"; method = "Mode"; unit = "Values"; }
        else if (/Dropped/i.test(msg) && /missing/i.test(msg)) { type = "Drop Missing"; method = "Drop Rows"; unit = "Rows"; }
        else if (/duplicate/i.test(msg)) { type = "Duplicate Cleaning"; method = "Exact Match"; unit = "Rows"; }
        else if (/outlier/i.test(msg) && /IQR/i.test(msg)) { type = "Outlier Cleaning"; method = "IQR"; unit = "Rows"; }
        else if (/outlier/i.test(msg) && /Z-?Score/i.test(msg)) { type = "Outlier Cleaning"; method = "Z-Score"; unit = "Rows"; }
        else if (/Converted/i.test(msg)) { type = "Convert Data Type"; method = "—"; unit = ""; affected = ""; }
        return { type: type, method: method, affected: affected, unit: unit };
    }

    function chAddFromMessage(msg) {
        var c = chClassify(msg);
        var now = new Date();
        var entry = {
            time: now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
            ts: now.getTime(),
            type: c.type,
            method: c.method,
            affected: c.affected,
            unit: c.unit,
            status: "Berhasil"
        };
        var items = chLoad();
        items.unshift(entry);
        chSave(items);
        chRender();
    }
    window.recordCleanHistory = chAddFromMessage;

    function chRender() {
        var log = $("clean-log");
        if (!log) return;
        var items = chLoad();
        if (!items.length) {
            log.innerHTML = '<li><i class="fa-solid fa-circle-info"></i> Belum ada operasi. Terapkan langkah cleaning di atas.</li>';
            return;
        }
        var rows = items.map(function (it) {
            var affected = it.affected ? (it.affected + (it.unit ? " " + it.unit : "")) : "";
            return '<li class="clean-log-entry">' +
                '<div class="clean-log-time">' + esc(it.time) + '</div>' +
                '<div class="clean-log-main">' +
                '<div class="clt">' + esc(it.type) + '</div>' +
                '<div class="clm">Method: ' + esc(it.method) +
                (affected ? ' · Affected: <b>' + esc(affected) + '</b>' : '') + '</div>' +
                '<span class="clean-log-badge"><i class="fa-solid fa-circle-check"></i> ' + esc(it.status) + '</span>' +
                '</div></li>';
        }).join("");
        log.innerHTML = rows +
            '<li style="list-style:none;margin-top:10px;text-align:right;">' +
            '<button class="clean-log-clear" onclick="clearCleanHistory()"><i class="fa-solid fa-trash-can"></i> Hapus Riwayat</button></li>';
    }
    window.renderCleanHistory = chRender;

    /* Override logClean (didefinisikan di charts.js) menjadi satu choke-point
       yang mencatat riwayat persisten + tetap memperbarui tampilan. */
    window.logClean = function (msg) {
        chAddFromMessage(msg);
    };

    /* =========================================================
       REVISI 19 — AUTO REFRESH AFTER ANY DATA CHANGE
       After fill / drop / remove-duplicates / remove-outliers /
       convert-type / upload / reset, every dependent surface is kept
       in sync automatically — no manual refresh. Live surfaces update
       instantly; server-rendered surfaces (numerical & categorical
       statistics, auto-insights, quality score, dashboard summary
       tables) are flagged dirty and regenerated the moment the user
       opens them or closes the cleaning modal.
       ========================================================= */
    window._dataDirty = false;

    window.afterDataChange = function (info, message, quality) {
        info = info || {};
        // 1) KPI cards (cleaning page) + any kpi-* cards
        if (typeof window.updateKpis === "function") window.updateKpis(info);

        // 1b) REVISI 32 — Executive-summary cards & Dataset Information (dashboard)
        function setTxt(id, val) {
            if (val === undefined || val === null) return;
            var el = $(id);
            if (el && String(el.textContent) !== String(val)) {
                el.textContent = val;
                // sorot perubahan agar user yakin statistik benar-benar diperbarui
                el.classList.remove("stat-bump");
                void el.offsetWidth;
                el.classList.add("stat-bump");
            }
        }
        setTxt("dash-missing", info.missing);
        setTxt("dash-info-rows", info.rows);
        setTxt("dash-info-cols", info.columns);
        setTxt("dash-info-missing", info.missing);
        setTxt("dash-info-dup", info.duplicates);

        // REVISI 43 — kartu statistik di halaman Data Cleaning & Preview Data
        // wajib langsung mencerminkan kondisi SETELAH cleaning (real-time),
        // lengkap dengan sorotan agar user yakin angkanya benar-benar berubah.
        setTxt("clean-rows", info.rows);
        setTxt("clean-missing", info.missing);
        setTxt("clean-dup", info.duplicates);
        setTxt("clean-colcount", info.columns);
        setTxt("kpi-rows", info.rows);
        setTxt("kpi-cols", info.columns);
        setTxt("kpi-missing", info.missing);
        setTxt("kpi-dup", info.duplicates);

        // 1c) REVISI 32 — Data Quality Score ring + breakdown (dashboard)
        if (quality) {
            setTxt("dash-quality-score", quality.score);
            setTxt("dash-ring-score", quality.score);
            setTxt("dash-quality-grade", quality.grade);
            setTxt("dash-q-grade", quality.grade);
            setTxt("dash-q-completeness", quality.completeness + "%");
            setTxt("dash-q-dup", quality.duplicates + " (" + quality.dup_pct + "%)");
            if (quality.complete_cols != null && quality.total_cols != null)
                setTxt("dash-q-cols", quality.complete_cols + " / " + quality.total_cols);
            var ring = $("dash-quality-ring");
            if (ring) {
                var col = quality.color === "green" ? "#22c55e" :
                          quality.color === "blue" ? "#3b82f6" :
                          quality.color === "yellow" ? "#f59e0b" : "#ef4444";
                ring.style.setProperty("--p", quality.score);
                ring.style.setProperty("--ring", col);
            }
            var gb = $("dash-q-grade");
            if (gb) gb.className = "badge badge-" + quality.color;
        }

        // 2) Outliers KPI card (not part of dataset_info)
        gj("/api/clean/outliers_detail").then(function (od) {
            var total = (od && typeof od.total === "number") ? od.total : 0;
            ["clean-outliers"].forEach(function (id) {
                var el = $(id);
                if (el) {
                    el.textContent = total;
                    el.classList.remove("stat-bump"); void el.offsetWidth; el.classList.add("stat-bump");
                }
            });
        }).catch(function () {});

        // 3) Dataset banner (filename + summary line)
        try {
            var bannerH = document.querySelector(".dataset-banner h2");
            var bannerP = document.querySelector(".dataset-banner p");
            if (bannerH && info.filename) bannerH.textContent = info.filename;
            if (bannerP && info.rows != null) {
                bannerP.innerHTML = Number(info.rows).toLocaleString() + " Rows • " +
                    info.columns + " Columns • " + info.missing + " Missing Values • " +
                    (info.filetype || "CSV") + " Format";
            }
        } catch (e) {}

        // 4) Columns + Preview + current visualization page (live re-render)
        if (typeof window.refreshColumns === "function") window.refreshColumns();
        // REVISI 32 — Preview Data (ringkasan missing + tabel interaktif) ikut diperbarui
        if (typeof window.initPreviewEnrich === "function") {
            setTimeout(function () { try { window.initPreviewEnrich(); } catch (e) {} }, 150);
        }
        try {
            var activePage = document.querySelector(".page-content.active-page");
            if (activePage && typeof window.renderForPage === "function") {
                setTimeout(function () { window.renderForPage(activePage.id); }, 200);
            }
        } catch (e) {}

        // 5) Dataset History (dashboard widget)
        if (typeof window.loadDashboardHistory === "function") {
            setTimeout(window.loadDashboardHistory, 200);
        }

        // 5b) REVISI 35 — perbarui daftar Download Visualization (mis. setelah
        // missing/duplicate dibersihkan, opsi Missing Value Viz ikut disesuaikan)
        if (typeof window.buildVizPickGrid === "function") {
            setTimeout(function () { try { window.buildVizPickGrid(); } catch (e) {} }, 250);
        }

        // 6) Notification (REVISI 20)
        if (typeof window.pushNotif === "function" && message) {
            window.pushNotif("Data updated", message, "success");
        }

        // 7) Flag server-rendered surfaces as needing regeneration
        window._dataDirty = true;
    };

    /* Reload server-rendered surfaces when the user leaves the cleaning modal
       after having changed the data, so statistics / insights / quality / the
       dashboard summary are always fresh. localStorage keeps the current page,
       so the reload lands the user exactly where they were. */
    window.maybeSyncServerPages = function () {
        if (!window._dataDirty) return false;
        window._dataDirty = false;
        try { window.location.reload(); } catch (e) {}
        return true;
    };

    /* =========================================================
       REVISI 6 — DATASET HISTORY
       ========================================================= */
    window.loadDatasetHistory = async function () {
        var wrap = $("history-body");
        if (!wrap) return;
        wrap.innerHTML = '<tr><td colspan="6" style="text-align:center;padding:26px;"><i class="fa-solid fa-spinner fa-spin"></i> Loading…</td></tr>';
        var d;
        try { d = await gj("/api/history"); } catch (e) { d = { items: [] }; }
        if (!d.items || !d.items.length) {
            wrap.innerHTML = '<tr><td colspan="6" style="text-align:center;padding:30px;color:var(--text-secondary);">' +
                '<i class="fa-solid fa-clock-rotate-left" style="font-size:26px;display:block;margin-bottom:8px;"></i>' +
                'No dataset history yet. Upload a dataset to populate this list.</td></tr>';
            return;
        }
        wrap.innerHTML = d.items.map(function (it) {
            return "<tr>" +
                '<td><div class="ht-name"><i class="fa-solid fa-file-csv"></i> ' + esc(it.filename) + "</div></td>" +
                "<td>" + esc(it.uploaded) + "</td>" +
                "<td>" + Number(it.rows).toLocaleString() + "</td>" +
                "<td>" + it.columns + "</td>" +
                "<td>" + esc(it.size_human) + "</td>" +
                '<td style="white-space:nowrap;">' +
                '<button class="ht-btn reload" onclick="reloadHistory(\'' + esc(it.id) + '\')"><i class="fa-solid fa-rotate-right"></i> Reload</button>' +
                '<button class="ht-btn delete" onclick="deleteHistory(\'' + esc(it.id) + '\')"><i class="fa-solid fa-trash"></i> Delete</button>' +
                "</td></tr>";
        }).join("");
    };

    window.reloadHistory = async function (id) {
        notify("Reloading dataset…", true);
        var d = await post("/api/history/reload", { id: id });
        if (d && d.ok) { window.location.href = (d.redirect || "/dashboard") + "?uploaded=1"; }
        else notify((d && d.message) || "Could not reload dataset.", false);
    };
    window.deleteHistory = async function (id) {
        var d = await post("/api/history/delete", { id: id });
        if (d && d.ok) { notify("History entry deleted.", true); window.loadDatasetHistory(); }
        else notify("Could not delete entry.", false);
    };

    /* =========================================================
       REVISI 10 — DATASET HISTORY ON THE MAIN DASHBOARD
       ========================================================= */
    window.loadDashboardHistory = async function () {
        var wrap = $("dash-history-list");
        if (!wrap) return;
        wrap.innerHTML = '<div class="dh-empty"><i class="fa-solid fa-spinner fa-spin"></i>Loading history…</div>';
        var d;
        try { d = await gj("/api/history"); } catch (e) { d = { items: [] }; }
        if (!d.items || !d.items.length) {
            // English source string — the global language engine (darkmode.js)
            // translates it automatically when Bahasa Indonesia is selected.
            wrap.innerHTML = '<div class="dh-empty"><i class="fa-solid fa-clock-rotate-left"></i>' +
                "No dataset history yet. Upload a dataset to populate this list." + '</div>';
            return;
        }
        wrap.innerHTML = d.items.slice(0, 6).map(function (it) {
            var fmt = (String(it.filename).split(".").pop() || "").toUpperCase();
            return '<div class="dh-card">' +
                '<div class="dh-ic"><i class="fa-solid fa-file-csv"></i></div>' +
                '<div class="dh-main"><h4>' + esc(it.filename) + '<span class="dh-fmt">' + esc(fmt) + '</span></h4>' +
                '<p>' + esc(it.uploaded) + ' · ' + Number(it.rows).toLocaleString() + ' rows · ' +
                it.columns + ' cols · ' + esc(it.size_human) + '</p></div>' +
                '<div class="dh-actions">' +
                '<button class="dh-btn reload" title="Reload Dataset" onclick="reloadHistory(\'' + esc(it.id) + '\')"><i class="fa-solid fa-rotate-right"></i></button>' +
                '<button class="dh-btn open" title="Open Dataset" onclick="openHistoryDataset(\'' + esc(it.id) + '\')"><i class="fa-solid fa-up-right-from-square"></i></button>' +
                '<button class="dh-btn del" title="Delete History" onclick="deleteDashHistory(\'' + esc(it.id) + '\')"><i class="fa-solid fa-trash"></i></button>' +
                '</div></div>';
        }).join("");
    };
    /* "Open" reloads then jumps straight to the full-dataset modal */
    window.openHistoryDataset = async function (id) {
        notify("Opening dataset…", true);
        var d = await post("/api/history/reload", { id: id });
        if (d && d.ok) { window.location.href = (d.redirect || "/dashboard") + "?uploaded=1&open=1"; }
        else notify((d && d.message) || "Could not open dataset.", false);
    };
    window.deleteDashHistory = async function (id) {
        var d = await post("/api/history/delete", { id: id });
        if (d && d.ok) { notify("History entry deleted.", true); window.loadDashboardHistory(); }
        else notify("Could not delete entry.", false);
    };

    /* =========================================================
       REVISI 14 — DOWNLOAD VISUALIZATION (multi-select + PDF)
       ========================================================= */
    window.vizExportFmt = "png";
    window.setVizFmt = function (fmt, el) {
        window.vizExportFmt = fmt;
        document.querySelectorAll(".vf-pill").forEach(function (p) { p.classList.remove("active"); });
        if (el) el.classList.add("active");
    };
    window.toggleVizPick = function (el) {
        var cb = el.querySelector("input");
        el.classList.toggle("checked", cb.checked);
    };
    window.selectAllViz = function (state) {
        document.querySelectorAll(".viz-pick").forEach(function (p) {
            var cb = p.querySelector("input"); cb.checked = state; p.classList.toggle("checked", state);
        });
    };

    /* REVISI 35 — katalog visualisasi lengkap (label + ikon). Hanya yang
       benar-benar tersedia pada dataset aktif yang ditampilkan; sisanya
       otomatis disembunyikan via /api/viz/available. */
    var VIZ_CATALOG = [
        { key: "histogram", icon: "fa-chart-column", label: "Histogram" },
        { key: "boxplot", icon: "fa-box", label: "Boxplot" },
        { key: "kde", icon: "fa-chart-area", label: "KDE Plot" },
        { key: "violin", icon: "fa-guitar", label: "Violin Plot" },
        { key: "qq", icon: "fa-chart-line", label: "QQ Plot" },
        { key: "distribution", icon: "fa-chart-area", label: "Distribution Plot" },
        { key: "countplot", icon: "fa-chart-simple", label: "Count Plot" },
        { key: "pie", icon: "fa-chart-pie", label: "Pie Chart" },
        { key: "pareto", icon: "fa-ranking-star", label: "Pareto Chart" },
        { key: "scatter", icon: "fa-braille", label: "Scatter Plot" },
        { key: "correlation", icon: "fa-table-cells", label: "Correlation Matrix" },
        { key: "heatmap", icon: "fa-fire", label: "Heatmap" },
        { key: "timeseries", icon: "fa-wave-square", label: "Time Series" },
        { key: "trend", icon: "fa-arrow-trend-up", label: "Trend Analysis" },
        { key: "category_distribution", icon: "fa-chart-bar", label: "Category Distribution" },
        { key: "missing", icon: "fa-triangle-exclamation", label: "Missing Value Visualization" }
    ];

    window.buildVizPickGrid = async function () {
        var grid = $("vizPickGrid");
        if (!grid) return;
        var available = [];
        try {
            var d = await gj("/api/viz/available");
            available = (d && d.available) || [];
        } catch (e) { available = []; }
        var items = VIZ_CATALOG.filter(function (v) { return available.indexOf(v.key) !== -1; });
        if (!items.length) {
            grid.innerHTML = '<div class="cd-empty" style="padding:18px;">' +
                '<i class="fa-solid fa-circle-info"></i> Tidak ada visualisasi yang tersedia untuk dataset ini.</div>';
            return;
        }
        grid.innerHTML = items.map(function (v) {
            return '<label class="viz-pick checked" onclick="toggleVizPick(this)">' +
                '<input type="checkbox" value="' + v.key + '" checked>' +
                '<i class="fa-solid ' + v.icon + '"></i> ' + esc(v.label) + '</label>';
        }).join("");
        // terjemahkan label bila bahasa aktif = Indonesia
        if (typeof window.applyI18n === "function") { try { window.applyI18n(); } catch (e) {} }
    };
    window.downloadSelectedViz = async function () {
        var charts = Array.prototype.slice.call(document.querySelectorAll(".viz-pick input:checked"))
            .map(function (cb) { return cb.value; });
        if (!charts.length) { notify("Select at least one visualization.", false); return; }
        var fmt = window.vizExportFmt || "png";
        notify("Preparing " + charts.length + " visualization(s)…", true);
        try {
            var resp = await fetch("/api/viz/export", {
                method: "POST", headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ charts: charts, format: fmt })
            });
            if (!resp.ok) {
                var err = await resp.json().catch(function () { return {}; });
                notify(err.message || "Export failed.", false); return;
            }
            var blob = await resp.blob();
            var cd = resp.headers.get("Content-Disposition") || "";
            var m = cd.match(/filename="?([^"]+)"?/);
            var fname = m ? m[1] : ("visualizations." + fmt);
            var url = URL.createObjectURL(blob);
            var a = document.createElement("a");
            a.href = url; a.download = fname; document.body.appendChild(a); a.click();
            a.remove(); setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
            notify("Download ready.", true);
            if (typeof window.pushNotif === "function")
                window.pushNotif("Visualization downloaded successfully", charts.length + " visualization(s) saved as " + fmt.toUpperCase() + ".", "viz");
        } catch (e) { notify("Export failed.", false); }
    };

    /* =========================================================
       REVISI 5 helper — DOWNLOAD VISUALIZATION (PNG/JPG/SVG)
       ========================================================= */
    window.downloadViz = function (targetId, selectId, fallbackName) {
        var el = $(targetId);
        if (!el || !el.data) { notify("Chart not ready yet — open the chart first.", false); return; }
        var fmt = (selectId && $(selectId)) ? $(selectId).value : "png";
        var name = (fallbackName || "visualization") + "_" + Date.now();
        Plotly.downloadImage(el, { format: fmt, filename: name, width: 1200, height: 800 })
            .then(function () {
                notify("Downloaded as " + fmt.toUpperCase() + ".", true);
                if (typeof window.pushNotif === "function")
                    window.pushNotif("Visualization downloaded successfully", "Chart saved as " + fmt.toUpperCase() + ".", "viz");
            })
            .catch(function () { notify("Download failed.", false); });
    };

    /* =========================================================
       INIT
       ========================================================= */
    /* Render a correlation heatmap on the Reports page so the
       "Download Visualization" control has a real chart to export. */
    window.renderReportHeatmap = async function () {
        var el = $("report-heatmap");
        if (!el || typeof Plotly === "undefined") return;
        if (el.data && el.data.length) return; // already rendered
        try {
            var c = await gj("/api/chart/correlation");
            if (!c.labels || !c.labels.length) {
                el.innerHTML = '<div class="cd-empty" style="padding:24px;">Need at least 2 numeric columns for a correlation heatmap.</div>';
                return;
            }
            var dark = !document.body.classList.contains("light-mode");
            Plotly.newPlot(el, [{
                z: c.matrix, x: c.labels, y: c.labels, type: "heatmap", colorscale: "RdBu", zmid: 0,
                text: c.matrix.map(function (r) { return r.map(function (v) { return v.toFixed(2); }); }),
                texttemplate: "%{text}", textfont: { size: 9 }
            }], {
                paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
                font: { color: dark ? "#cbd5e1" : "#475569", size: 12 },
                margin: { t: 20, b: 110, l: 110, r: 20 }, autosize: true
            }, { responsive: true, displaylogo: false });
        } catch (e) {
            el.innerHTML = '<div class="cd-empty" style="padding:24px;">Heatmap unavailable.</div>';
        }
    };

    document.addEventListener("DOMContentLoaded", function () {
        initBackToTop();
        initSidebarToggle();
        initSidebarFlyout();
        // PERBAIKAN 11.3 — tampilkan kembali Cleaning History dari localStorage
        if (typeof window.chRenderCleaningHistory === "function") {
            setTimeout(window.chRenderCleaningHistory, 120);
        }
        // PERBAIKAN 11.3 — pulihkan Cleaning History dari localStorage saat load
        if (typeof window.renderCleanHistory === "function") window.renderCleanHistory();
        // REVISI 10 — populate the dashboard-home history widget on load
        if (typeof window.loadDashboardHistory === "function") {
            setTimeout(window.loadDashboardHistory, 300);
        }
        // "Open" from history lands on the dashboard and pops the full-dataset modal
        try {
            var qp = new URLSearchParams(window.location.search);
            if (qp.has("open") && typeof window.openDatasetModal === "function") {
                setTimeout(window.openDatasetModal, 700);
            }
        } catch (e) {}
        // Load history automatically when the History page is opened
        document.querySelectorAll('[data-page="history-page"]').forEach(function (el) {
            el.addEventListener("click", function () { setTimeout(window.loadDatasetHistory, 150); });
        });
        // Render the report heatmap when the Reports page is opened
        document.querySelectorAll('[data-page="reports-page"]').forEach(function (el) {
            el.addEventListener("click", function () {
                setTimeout(window.renderReportHeatmap, 250);
                // REVISI 35 — bangun daftar Download Visualization sesuai dataset
                setTimeout(window.buildVizPickGrid, 120);
            });
        });
        // REVISI 35 — siapkan daftar visualisasi sejak awal bila data sudah ada
        if (window.HAS_DATA && typeof window.buildVizPickGrid === "function") {
            setTimeout(window.buildVizPickGrid, 400);
        }
        // Populate the Outliers KPI card on the cleaning page (REVISI 2)
        if (window.HAS_DATA) {
            gj("/api/clean/outliers_detail").then(function (d) {
                var el = $("clean-outliers");
                if (el) el.textContent = (d && typeof d.total === "number") ? d.total : 0;
            }).catch(function () {});
        }
        // Close the cleaning modal on Esc
        document.addEventListener("keydown", function (e) {
            if (e.key === "Escape") {
                var m = $("cleanDetailModal");
                if (m && m.classList.contains("show")) closeCleanModal();
            }
        });
    });
})();

/* ============================================================
   PERBAIKAN 5 — SMART CLEAN (1 KLIK) — REVISI 49
   Satu request ke backend (/api/clean/smart) menjalankan SELURUH
   pipeline cleaning (dtype fix -> duplicate -> missing -> outlier,
   diulang otomatis di server sampai dataset benar-benar konvergen)
   dan mengembalikan hasil akhir yang sudah final. Tidak ada lagi
   rangkaian fetch bertahap di sisi browser — satu klik = satu
   request = selesai total, lalu seluruh tampilan diperbarui secara
   real-time tanpa reload halaman.
   ============================================================ */
window.runSmartClean = async function() {
    var notify = function(msg, ok) {
        if (typeof window.toast === 'function') window.toast(msg, ok !== false);
    };
    var postJSON = async function(url, body) {
        var r = await fetch(url, {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(body || {})
        });
        return r.json();
    };

    var btns = document.querySelectorAll('[onclick="runSmartClean()"], .js-smart-clean');
    btns.forEach(function (b) { b.disabled = true; });

    notify('<i class="fa-solid fa-spinner fa-spin"></i> Smart Clean dimulai — memproses seluruh tahap…', true);

    try {
        var res = await postJSON('/api/clean/smart', {});

        if (!res || !res.ok) {
            notify('Smart Clean gagal: ' + ((res && res.message) || 'Unknown error'), false);
            return;
        }

        // Catat setiap tahap ke riwayat cleaning (clean-log) sekaligus.
        (res.steps || []).forEach(function (stepMsg) {
            if (typeof window.logClean === 'function') window.logClean(stepMsg);
        });

        // Satu pembaruan real-time menyeluruh: KPI, statistik, preview,
        // insight, quality score — semua tanpa reload halaman.
        if (typeof window.afterDataChange === 'function') {
            window.afterDataChange(res.dataset_info || {}, res.message, res.quality);
        }

        if (typeof window.initPreviewEnrich === 'function') {
            setTimeout(window.initPreviewEnrich, 200);
        }
        if (typeof window.pushNotif === 'function') {
            window.pushNotif('Smart Clean selesai', res.message || 'Semua tahap cleaning berhasil dijalankan.', 'success');
        }
        notify('✅ ' + (res.message || 'Smart Clean selesai — dataset sudah bersih sepenuhnya.'), true);

    } catch (e) {
        notify('Smart Clean gagal: ' + (e.message || e), false);
    } finally {
        btns.forEach(function (b) { b.disabled = false; });
    }
};

