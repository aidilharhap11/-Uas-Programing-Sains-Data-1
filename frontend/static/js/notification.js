/* ============================================================
   notification.js — REVISI 20
   A real, persistent Notification Center.
   - window.pushNotif(title, message, type) -> add a notification
   - Notification Dropdown / Panel / History (persisted)
   - Timestamps (relative + absolute on hover)
   - Success / Warning / Error / Info styling
   - Clickable items, re-openable panel, unread badge
   Loaded AFTER dashboard.js so it owns the notif rendering and
   overrides the placeholder clearNotifs().
   ============================================================ */
(function () {
    "use strict";

    var STORE_KEY = "aeid_notifs";
    var MAX_ITEMS = 50;

    function $(id) { return document.getElementById(id); }
    function esc(s) {
        return String(s == null ? "" : s).replace(/[&<>"']/g, function (m) {
            return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m];
        });
    }

    /* ---- type -> icon / colour ---- */
    var TYPE_MAP = {
        success: { cls: "green", icon: "fa-circle-check" },
        warning: { cls: "yellow", icon: "fa-triangle-exclamation" },
        error: { cls: "red", icon: "fa-circle-xmark" },
        info: { cls: "blue", icon: "fa-circle-info" },
        upload: { cls: "green", icon: "fa-cloud-arrow-up" },
        report: { cls: "yellow", icon: "fa-file-pdf" },
        export: { cls: "blue", icon: "fa-file-export" },
        viz: { cls: "purple", icon: "fa-chart-column" }
    };
    function typeInfo(t) { return TYPE_MAP[t] || TYPE_MAP.info; }

    /* ---- storage ---- */
    function load() {
        try {
            var raw = localStorage.getItem(STORE_KEY);
            var arr = raw ? JSON.parse(raw) : [];
            return Array.isArray(arr) ? arr : [];
        } catch (e) { return []; }
    }
    function save(arr) {
        try { localStorage.setItem(STORE_KEY, JSON.stringify(arr.slice(0, MAX_ITEMS))); } catch (e) {}
    }

    /* ---- relative time ---- */
    function relTime(ts) {
        var d = (Date.now() - ts) / 1000;
        if (d < 60) return "just now";
        if (d < 3600) return Math.floor(d / 60) + "m ago";
        if (d < 86400) return Math.floor(d / 3600) + "h ago";
        if (d < 604800) return Math.floor(d / 86400) + "d ago";
        try { return new Date(ts).toLocaleDateString(); } catch (e) { return ""; }
    }
    function absTime(ts) {
        try { return new Date(ts).toLocaleString(); } catch (e) { return ""; }
    }

    /* ---- render ---- */
    function render() {
        var list = $("notifList");
        var badge = $("notifBadge");
        if (!list) return;
        var items = load();

        if (!items.length) {
            list.innerHTML = '<div class="notif-empty"><i class="fa-solid fa-check-double" style="font-size:22px;color:var(--primary);display:block;margin-bottom:8px;"></i>You\'re all caught up.</div>';
        } else {
            list.innerHTML = items.map(function (n) {
                var ti = typeInfo(n.type);
                return '<div class="notif-item' + (n.read ? "" : " notif-new") + '" data-id="' + esc(n.id) + '"' +
                    (n.go ? ' data-go="' + esc(n.go) + '"' : "") + '>' +
                    '<div class="notif-ic ' + ti.cls + '"><i class="fa-solid ' + ti.icon + '"></i></div>' +
                    '<div class="notif-body"><h5>' + esc(n.title) + '</h5><p>' + esc(n.message) + '</p>' +
                    '<span class="notif-time" title="' + esc(absTime(n.ts)) + '"><i class="fa-regular fa-clock"></i> ' + esc(relTime(n.ts)) + '</span></div>' +
                    '</div>';
            }).join("");

            list.querySelectorAll(".notif-item").forEach(function (el) {
                el.addEventListener("click", function () {
                    var id = el.getAttribute("data-id");
                    var go = el.getAttribute("data-go");
                    markRead(id);
                    if (go && typeof window.showPage === "function") {
                        window.showPage(go);
                        var dd = $("notifDropdown");
                        if (dd) dd.classList.remove("show");
                    }
                });
            });
        }

        var unread = items.filter(function (n) { return !n.read; }).length;
        if (badge) {
            if (unread > 0) { badge.style.display = ""; badge.textContent = unread > 99 ? "99+" : unread; }
            else { badge.style.display = "none"; }
        }
    }

    function markRead(id) {
        var items = load();
        var hit = false;
        items.forEach(function (n) { if (n.id === id && !n.read) { n.read = true; hit = true; } });
        if (hit) { save(items); render(); }
    }

    /* ---- public API ---- */
    window.pushNotif = function (title, message, type, go) {
        var items = load();
        items.unshift({
            id: "n" + Date.now() + "_" + Math.floor(Math.random() * 1000),
            title: title || "Notification",
            message: message || "",
            type: type || "info",
            go: go || null,
            ts: Date.now(),
            read: false
        });
        save(items);
        render();
        var btn = $("notifBtn");
        if (btn) { btn.classList.remove("notif-ping"); void btn.offsetWidth; btn.classList.add("notif-ping"); }
    };

    window.clearNotifs = function (e) {
        if (e) e.stopPropagation();
        var items = load();
        items.forEach(function (n) { n.read = true; });
        save(items);
        render();
    };

    window.clearAllNotifs = function (e) {
        if (e) e.stopPropagation();
        save([]);
        render();
    };

    document.addEventListener("DOMContentLoaded", function () {
        render();
        setInterval(render, 60000);
    });
})();
