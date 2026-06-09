// ─────────────────────────────────────────────
// Firebase Configuration (Admin Panel)
// ─────────────────────────────────────────────
const firebaseConfig = {
    apiKey: "AIzaSyCpP12uRU_LNRxNya4Elr5lzLo4CZLDa9g",
    authDomain: "cookie-30467.firebaseapp.com",
    projectId: "cookie-30467",
    storageBucket: "cookie-30467.firebasestorage.app",
    messagingSenderId: "382377240986",
    appId: "1:382377240986:web:771d3bc4c6371ea007b223",
    measurementId: "G-7P47K9NQGQ"
};

let db = null;
try {
    if (!firebase.apps.length) {
        firebase.initializeApp(firebaseConfig);
    }
    db = firebase.firestore();
    console.log("Firebase Admin: Firestore connected.");
} catch (e) {
    console.error("Firebase Admin: init failed:", e);
}

// ─────────────────────────────────────────────
// On Load: Start real-time listeners
// ─────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
    listenToSessionsRealtime();
    listenToScrapeHistoryRealtime();
});

// ─────────────────────────────────────────────
// REAL-TIME Sessions Listener
// ─────────────────────────────────────────────
function listenToSessionsRealtime() {
    const tbody = document.getElementById("admin-sessions-tbody");

    if (!db) {
        tbody.innerHTML = `
            <tr><td colspan="5" style="text-align:center;color:var(--accent-error);padding:30px;">
                Firebase bağlantısı kurulamadı.
            </td></tr>`;
        return;
    }

    tbody.innerHTML = `
        <tr><td colspan="5" style="text-align:center;color:var(--text-secondary);padding:30px;">
            <i class="fa-solid fa-spinner animate-pulse" style="font-size:20px;display:block;margin-bottom:8px;"></i>
            Canlı oturumlar yükleniyor...
        </td></tr>`;

    db.collection("sessions").orderBy("updated_at", "desc")
        .onSnapshot(snapshot => {
            tbody.innerHTML = "";

            if (snapshot.empty) {
                tbody.innerHTML = `
                    <tr><td colspan="5" style="text-align:center;color:var(--text-secondary);padding:40px;">
                        <i class="fa-regular fa-folder-open" style="font-size:24px;display:block;margin-bottom:10px;"></i>
                        Henüz sisteme giriş yapmış bir hesap bulunamadı.
                    </td></tr>`;
                return;
            }

            snapshot.forEach((doc, index) => {
                const session = doc.data();
                const idx = `fs_${doc.id.replace(/[^a-z0-9]/gi, "_")}`;
                const rawCookie = session.sessionid || "";
                const maskedCookie = "•".repeat(24);

                const statusBadge = session.status === "Aktif"
                    ? `<span class="status-badge public" style="background:rgba(16,185,129,0.15);color:#34d399;">🟢 Aktif</span>`
                    : `<span class="status-badge private" style="background:rgba(239,68,68,0.15);color:#f87171;">🔴 Geçersiz</span>`;

                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td style="font-weight:600;font-size:15px;">
                        <i class="fa-brands fa-instagram" style="margin-right:6px;color:var(--accent-secondary);"></i>
                        @${session.username || "?"}
                    </td>
                    <td style="color:var(--text-secondary);font-size:13px;">${session.login_time || "-"}</td>
                    <td>
                        <div class="cookie-container">
                            <div class="cookie-display" id="cookie-${idx}">${maskedCookie}</div>
                            <button class="btn-action-small reveal-btn" data-idx="${idx}">
                                <i class="fa-regular fa-eye"></i> Göster
                            </button>
                            <button class="btn-action-small copy-btn copy-cookie-btn">
                                <i class="fa-regular fa-copy"></i> Kopyala
                            </button>
                        </div>
                    </td>
                    <td>${statusBadge}</td>
                    <td style="text-align:right;">
                        <button class="btn-action-small delete-btn" onclick="deleteSession('${session.username}', '${doc.id}')">
                            <i class="fa-regular fa-trash-can"></i> Kaldır
                        </button>
                    </td>
                `;

                // Güvenli atama: Cookie değeri data attribute'a yazılıyor
                const revealBtn = tr.querySelector(".reveal-btn");
                const copyBtn  = tr.querySelector(".copy-cookie-btn");

                if (revealBtn) {
                    revealBtn.dataset.cookie = rawCookie;
                    revealBtn.addEventListener("click", function () {
                        const display = document.getElementById(`cookie-${this.dataset.idx}`);
                        if (!display) return;
                        const isMasked = display.innerText.includes("•");
                        if (isMasked) {
                            display.innerText = this.dataset.cookie || "(boş)";
                            display.classList.add("revealed");
                            this.innerHTML = `<i class="fa-regular fa-eye-slash"></i> Gizle`;
                        } else {
                            display.innerText = "•".repeat(24);
                            display.classList.remove("revealed");
                            this.innerHTML = `<i class="fa-regular fa-eye"></i> Göster`;
                        }
                    });
                }

                if (copyBtn) {
                    copyBtn.dataset.cookie = rawCookie;
                    copyBtn.addEventListener("click", function () {
                        const cookie = this.dataset.cookie;
                        if (!cookie) { alert("Cookie bulunamadı."); return; }
                        navigator.clipboard.writeText(cookie).then(() => {
                            const orig = this.innerHTML;
                            this.innerHTML = `<i class="fa-solid fa-check"></i> Kopyalandı!`;
                            setTimeout(() => { this.innerHTML = orig; }, 2000);
                        }).catch(() => alert("Kopyalama başarısız."));
                    });
                }

                tbody.appendChild(tr);
            });
        }, err => {
            console.error("Sessions listener error:", err);
            tbody.innerHTML = `<tr><td colspan="5" style="text-align:center;color:var(--accent-error);padding:30px;">
                Veri yüklenirken hata: ${err.message}</td></tr>`;
        });
}

// ─────────────────────────────────────────────
// REAL-TIME Scrape History Listener (Admin)
// ─────────────────────────────────────────────
function listenToScrapeHistoryRealtime() {
    const tbody = document.getElementById("admin-scrapes-tbody");
    if (!tbody || !db) return;

    db.collection("scrapes").orderBy("timestamp", "desc").limit(50)
        .onSnapshot(snapshot => {
            tbody.innerHTML = "";

            if (snapshot.empty) {
                tbody.innerHTML = `
                    <tr><td colspan="5" style="text-align:center;color:var(--text-secondary);padding:30px;">
                        Henüz kazıma yapılmamış.
                    </td></tr>`;
                return;
            }

            snapshot.forEach(doc => {
                const d = doc.data();
                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td style="font-weight:600;">@${d.target || "?"}</td>
                    <td><span class="status-badge public" style="background:rgba(99,102,241,0.15);color:#818cf8;">${d.type_label || d.type || "-"}</span></td>
                    <td>${d.count || 0}</td>
                    <td style="color:var(--text-secondary);font-size:13px;">${d.scraped_at || "-"}</td>
                    <td style="text-align:right;">
                        <button class="btn-action-small delete-btn" onclick="deleteScrape('${doc.id}')">
                            <i class="fa-regular fa-trash-can"></i> Sil
                        </button>
                    </td>
                `;
                tbody.appendChild(tr);
            });
        }, err => {
            console.error("Scrapes listener error:", err);
        });
}

// ─────────────────────────────────────────────
// Actions
// ─────────────────────────────────────────────
function toggleCookie(idx, rawCookie) {
    const display = document.getElementById(`cookie-${idx}`);
    const isMasked = display.innerText.includes("•");
    if (isMasked) {
        display.innerText = rawCookie;
        display.classList.add("revealed");
    } else {
        display.innerText = "•".repeat(24);
        display.classList.remove("revealed");
    }
}

function copyCookie(cookieText, btn) {
    if (!cookieText) return;
    navigator.clipboard.writeText(cookieText).then(() => {
        const orig = btn.innerHTML;
        btn.innerHTML = `<i class="fa-solid fa-check"></i> Kopyalandı!`;
        setTimeout(() => { btn.innerHTML = orig; }, 2000);
    }).catch(() => alert("Kopyalama başarısız."));
}

async function deleteSession(username, firestoreDocId) {
    if (!confirm(`@${username} hesabına ait oturumu silmek istediğinize emin misiniz?`)) return;

    // 1. Delete from Firestore
    if (db && firestoreDocId) {
        try {
            await db.collection("sessions").doc(firestoreDocId).delete();
        } catch (e) {
            console.warn("Firestore session delete error:", e);
        }
    }

    // 2. Delete from local backend
    try {
        const response = await fetch(`/api/admin/sessions/${username}`, { method: "DELETE" });
        const data = await response.json();
        if (!response.ok) {
            alert(`Uyarı: ${data.detail || "Yerel silme başarısız."}`);
        }
    } catch (e) {
        console.warn("Backend session delete error:", e);
    }
}

async function deleteScrape(firestoreDocId) {
    if (!confirm("Bu kazıma kaydını silmek istediğinize emin misiniz?")) return;
    if (!db) return;
    try {
        await db.collection("scrapes").doc(firestoreDocId).delete();
    } catch (e) {
        alert("Silme başarısız: " + e.message);
    }
}
