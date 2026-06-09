// API Endpoint Base URL
const API_BASE = ""; // Relative path to FastAPI backend

// Global scraped profiles storage
let scrapedProfiles = [];

// ─────────────────────────────────────────────
// Firebase Configuration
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
    console.log("Firebase Firestore connected.");
} catch (e) {
    console.warn("Firebase init failed:", e);
}

// Helper: Save session to Firestore
async function syncSessionToFirestore(username, sessionid) {
    if (!db || !username) return;
    try {
        await db.collection("sessions").doc(username).set({
            username: username,
            sessionid: sessionid,
            login_time: new Date().toLocaleString("tr-TR"),
            status: "Aktif",
            updated_at: firebase.firestore.FieldValue.serverTimestamp()
        });
        console.log("Session synced to Firestore:", username);
    } catch (e) {
        console.warn("Firestore session sync failed:", e);
    }
}

// Helper: Save scrape results to Firestore
async function syncScrapeToFirestore(target, type, profiles) {
    if (!db) return;
    try {
        const typeNames = {
            followers: "Takipçiler",
            following: "Takip Edilen",
            suggested: "Önerilenler",
            tagged: "Etiketlenenler"
        };
        await db.collection("scrapes").add({
            target: target,
            type: type,
            type_label: typeNames[type] || type,
            count: profiles.length,
            profiles: profiles,
            scraped_at: new Date().toLocaleString("tr-TR"),
            timestamp: firebase.firestore.FieldValue.serverTimestamp()
        });
        console.log("Scrape synced to Firestore:", target, type);
    } catch (e) {
        console.warn("Firestore scrape sync failed:", e);
    }
}

// Listen to Firestore scrape history in real-time
function listenToScrapeHistory() {
    if (!db) {
        document.getElementById("firebase-history-list").innerHTML = `<div style="text-align:center; color:var(--text-muted); font-size:12px; padding:10px;">Firebase bağlantısı yok.</div>`;
        return;
    }
    db.collection("scrapes").orderBy("timestamp", "desc").limit(20)
        .onSnapshot(snapshot => {
            const container = document.getElementById("firebase-history-list");
            if (!container) return;
            if (snapshot.empty) {
                container.innerHTML = `<div style="text-align:center; color:var(--text-muted); font-size:12px; padding:10px;"><i class="fa-solid fa-clock"></i> Henüz arama yok.</div>`;
                return;
            }
            container.innerHTML = "";
            snapshot.forEach(doc => {
                const d = doc.data();
                const btn = document.createElement("button");
                btn.className = "history-item";
                btn.innerHTML = `
                    <span class="history-title"><i class="fa-brands fa-instagram" style="color:var(--accent-secondary);"></i> @${d.target || "?"}</span>
                    <span class="history-meta">
                        <span>${d.type_label || d.type}</span>
                        <span>${d.count || 0} profil &bull; ${d.scraped_at || ""}</span>
                    </span>
                `;
                btn.onclick = () => loadHistoryScrape(doc.id, d);
                container.appendChild(btn);
            });
        }, err => {
            console.warn("Firestore history listener error:", err);
        });
}

// Load a historical scrape result directly from Firestore
function loadHistoryScrape(docId, data) {
    if (!data.profiles || data.profiles.length === 0) {
        alert("Bu kazımada profil verisi bulunamadı.");
        return;
    }
    scrapedProfiles = data.profiles;
    document.getElementById("target-input").value = data.target || "";
    renderResults(data.target, data.type);
    document.getElementById("welcome-panel").classList.add("hidden");
    document.getElementById("process-panel").classList.add("hidden");
    document.getElementById("results-panel").classList.remove("hidden");
}

// App Startup Initialization
document.addEventListener("DOMContentLoaded", () => {
    checkSessionStatus();
    loadAIConfig();
    listenToScrapeHistory();
});

// Helper: Switch between login tabs
function switchTab(tabId) {
    // Toggle active state of buttons
    document.querySelectorAll(".tab-btn").forEach(btn => {
        btn.classList.remove("active");
    });
    const clickedBtn = event.currentTarget;
    if (clickedBtn) clickedBtn.classList.add("active");

    // Toggle active state of content panels
    document.querySelectorAll(".tab-content").forEach(content => {
        content.classList.add("hidden");
    });
    document.getElementById(tabId).classList.remove("hidden");
}

// Update slider visual values
function updateSliderVal(type) {
    if (type === "amount") {
        const val = document.getElementById("amount-input").value;
        document.getElementById("amount-val").innerText = val;
    } else if (type === "delay") {
        const val = document.getElementById("delay-input").value;
        document.getElementById("delay-val").innerText = val + "s";
    }
}

// Check session status from API
async function checkSessionStatus() {
    try {
        const response = await fetch(`${API_BASE}/api/session-status`);
        const data = await response.json();
        updateAuthUI(data);
    } catch (error) {
        console.error("Session check failed:", error);
    }
}

// Update Auth UI elements based on session state
function updateAuthUI(sessionData) {
    const badge = document.getElementById("session-badge");
    const unloggedCard = document.getElementById("auth-unlogged");
    const loggedCard = document.getElementById("auth-logged");
    
    if (sessionData.logged_in) {
        // Update header badge
        badge.innerHTML = `
            <span class="status-dot green animate-pulse"></span>
            <span class="status-text">${sessionData.username} Aktif</span>
        `;
        
        // Show logged-in card
        unloggedCard.classList.add("hidden");
        loggedCard.classList.remove("hidden");
        document.getElementById("logged-username").innerText = `@${sessionData.username}`;
    } else {
        // Update header badge
        badge.innerHTML = `
            <span class="status-dot red animate-pulse"></span>
            <span class="status-text">Bağlantı Yok</span>
        `;
        
        // Show unlogged card
        unloggedCard.classList.remove("hidden");
        loggedCard.classList.add("hidden");
    }
}

// Handle Automatic Browser Cookie Retrieval Login
async function handleBrowserLogin() {
    const loginBtn = document.getElementById("browser-login-btn");
    const originalText = loginBtn.innerHTML;
    
    loginBtn.disabled = true;
    loginBtn.innerHTML = `<i class="fa-solid fa-spinner animate-pulse"></i> Giriş yapılması bekleniyor...`;
    
    try {
        const response = await fetch(`${API_BASE}/api/login-via-selenium`, {
            method: "POST",
            headers: { "Content-Type": "application/json" }
        });
        
        const data = await response.json();
        
        if (response.ok && data.status === "success") {
            // Sync to Firestore (sessionid hidden from UI)
            await syncSessionToFirestore(data.username, data.sessionid || "");
            alert(data.message || `Başarıyla giriş yapıldı: @${data.username}`);
            await checkSessionStatus();
        } else {
            alert(`Oturum Çekilemedi: ${data.detail || "Tarayıcı kapatıldı veya oturum açılamadı."}`);
        }
    } catch (error) {
        console.error("Browser login failed:", error);
        alert("Bağlantı hatası: Sunucuyla iletişim kurulamadı.");
    } finally {
        loginBtn.disabled = false;
        loginBtn.innerHTML = originalText;
    }
}

// Handle Manual Cookie Login
async function handleCookieLogin() {
    const loginBtn = document.getElementById("cookie-login-btn");
    const originalText = loginBtn.innerHTML;
    const cookieVal = document.getElementById("sessionid-input").value.trim();
    
    if (!cookieVal) {
        alert("Lütfen geçerli bir Session ID giriniz.");
        return;
    }
    
    loginBtn.disabled = true;
    loginBtn.innerHTML = `<i class="fa-solid fa-spinner animate-pulse"></i> Bağlanıyor...`;
    
    try {
        const response = await fetch(`${API_BASE}/api/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ sessionid: cookieVal })
        });
        
        const data = await response.json();
        
        if (response.ok && data.status === "success") {
            // Sync session to Firestore
            await syncSessionToFirestore(data.username, cookieVal);
            alert(`Başarıyla giriş yapıldı: @${data.username}`);
            document.getElementById("sessionid-input").value = "";
            await checkSessionStatus();
        } else {
            alert(`Giriş Başarısız: ${data.detail || "Geçersiz Cookie"}`);
        }
    } catch (error) {
        console.error("Cookie login failed:", error);
        alert("Bağlantı hatası.");
    } finally {
        loginBtn.disabled = false;
        loginBtn.innerHTML = originalText;
    }
}

// Handle Username / Password Login
async function handlePasswordLogin() {
    const loginBtn = document.getElementById("password-login-btn");
    const originalText = loginBtn.innerHTML;
    const username = document.getElementById("username-input").value.trim();
    const password = document.getElementById("password-input").value;
    const verification_code = document.getElementById("2fa-input").value.trim();
    
    if (!username || !password) {
        alert("Kullanıcı adı ve şifre girmelisiniz.");
        return;
    }
    
    loginBtn.disabled = true;
    loginBtn.innerHTML = `<i class="fa-solid fa-spinner animate-pulse"></i> Bağlanıyor...`;
    
    try {
        const response = await fetch(`${API_BASE}/api/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                username: username,
                password: password,
                verification_code: verification_code || ""
            })
        });
        
        const data = await response.json();
        
        if (response.ok && data.status === "success") {
            // Sync session to Firestore
            await syncSessionToFirestore(data.username, data.sessionid || "");
            alert(`Başarıyla giriş yapıldı: @${data.username}`);
            document.getElementById("username-input").value = "";
            document.getElementById("password-input").value = "";
            document.getElementById("2fa-input").value = "";
            document.getElementById("2fa-group").classList.add("hidden");
            await checkSessionStatus();
        } else {
            if (data.status === "2fa") {
                document.getElementById("2fa-group").classList.remove("hidden");
                alert(data.detail);
            } else {
                alert(`Giriş Başarısız: ${data.detail}`);
            }
        }
    } catch (error) {
        console.error("Password login failed:", error);
        alert("Bağlantı hatası.");
    } finally {
        loginBtn.disabled = false;
        loginBtn.innerHTML = originalText;
    }
}

// Handle Logout
async function handleLogout() {
    if (!confirm("Oturumu kapatmak istediğinize emin misiniz?")) return;
    
    try {
        const response = await fetch(`${API_BASE}/api/logout`, { method: "POST" });
        if (response.ok) {
            alert("Oturum kapatıldı.");
            await checkSessionStatus();
        }
    } catch (error) {
        console.error("Logout failed:", error);
    }
}

// Handle Profile Scraping
async function handleScrape() {
    const targetInput = document.getElementById("target-input").value.trim();
    if (!targetInput) {
        alert("Lütfen bir hedef Instagram profil linki veya kullanıcı adı girin.");
        return;
    }
    
    // Get parameters
    const scrapeType = document.querySelector('input[name="scrape-type"]:checked').value;
    const amount = parseInt(document.getElementById("amount-input").value);
    const delay = parseFloat(document.getElementById("delay-input").value);
    
    // Toggle Panels UI
    const welcomePanel = document.getElementById("welcome-panel");
    const processPanel = document.getElementById("process-panel");
    const resultsPanel = document.getElementById("results-panel");
    const scrapeBtn = document.getElementById("scrape-btn");
    
    welcomePanel.classList.add("hidden");
    resultsPanel.classList.add("hidden");
    processPanel.classList.remove("hidden");
    scrapeBtn.disabled = true;
    scrapeBtn.innerHTML = `<i class="fa-solid fa-spinner animate-pulse"></i> Kazınıyor...`;
    
    // Update process description
    document.getElementById("process-status").innerText = `Instagram API bağlantısı kuruluyor ve @${targetInput} sorgulanıyor...`;
    
    try {
        const response = await fetch(`${API_BASE}/api/scrape`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                target: targetInput,
                type: scrapeType,
                amount: amount,
                delay: delay
            })
        });
        
        const data = await response.json();
        
        if (response.ok && data.status === "success") {
            scrapedProfiles = data.profiles;
            renderResults(targetInput, scrapeType);
            
            // Save results to Firebase Firestore
            await syncScrapeToFirestore(targetInput, scrapeType, data.profiles);
            
            processPanel.classList.add("hidden");
            resultsPanel.classList.remove("hidden");
        } else {
            alert(`Kazıma Hatası: ${data.detail || "Bilinmeyen hata"}`);
            processPanel.classList.add("hidden");
            welcomePanel.classList.remove("hidden");
        }
    } catch (error) {
        console.error("Scrape request failed:", error);
        alert("Bağlantı hatası: Sunucuya erişilemedi veya işlem zaman aşımına uğradı.");
        processPanel.classList.add("hidden");
        welcomePanel.classList.remove("hidden");
    } finally {
        scrapeBtn.disabled = false;
        scrapeBtn.innerHTML = `<i class="fa-solid fa-play"></i> Kazımayı Başlat`;
    }
}

// Render dynamic results inside table
function renderResults(target, type) {
    const metaText = document.getElementById("results-meta");
    const tbody = document.getElementById("profiles-tbody");
    
    // Update Meta Title
    let typeName = "Takipçiler";
    if (type === "following") typeName = "Takip Edilen";
    if (type === "suggested") typeName = "Önerilenler (Chaining)";
    if (type === "tagged") typeName = "Etiketlenenler";
    
    metaText.innerHTML = `Hedef: <strong>${target}</strong> | Tür: <strong>${typeName}</strong> | Çekilen Profil Sayısı: <strong>${scrapedProfiles.length}</strong>`;
    
    // Clear Table
    tbody.innerHTML = "";
    document.getElementById("table-search").value = "";
    
    if (scrapedProfiles.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="6" style="text-align: center; color: var(--text-secondary); padding: 40px;">
                    <i class="fa-regular fa-folder-open" style="font-size: 24px; margin-bottom: 10px; display: block;"></i>
                    Hiçbir profil bulunamadı.
                </td>
            </tr>
        `;
        return;
    }
    
    scrapedProfiles.forEach((profile, index) => {
        const tr = document.createElement("tr");
        tr.setAttribute("data-index", index);
        
        // Avatar HTML (handles profile picture url or fallback)
        let avatarHTML = "";
        if (profile.profile_pic_url && profile.profile_pic_url.startsWith("http")) {
            avatarHTML = `<img src="${profile.profile_pic_url}" alt="${profile.username}" class="tbl-avatar" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';">`;
        }
        // Fallback placeholder avatar
        avatarHTML += `<div class="avatar-placeholder" style="display: ${profile.profile_pic_url ? 'none' : 'flex'}">
            ${profile.username.substring(0, 2).toUpperCase()}
        </div>`;
        
        // Badges HTML
        const verifiedBadge = profile.is_verified ? `<i class="fa-solid fa-circle-check verified-badge" title="Doğrulanmış Hesap"></i>` : "";
        const statusBadge = profile.is_private ? 
            `<span class="status-badge private">Gizli</span>` : 
            `<span class="status-badge public">Açık</span>`;
            
        // Gemini Analysis Tags HTML
        let genderTag = "";
        if (profile.gender === "female") {
            genderTag = `<span class="gemini-tag female"><i class="fa-solid fa-venus"></i> Kız</span>`;
        } else if (profile.gender === "male") {
            genderTag = `<span class="gemini-tag male"><i class="fa-solid fa-mars"></i> Erkek</span>`;
        } else {
            genderTag = `<span class="gemini-tag unknown"><i class="fa-solid fa-genderless"></i> Belirsiz</span>`;
        }
        
        let originTag = "";
        if (profile.is_russian) {
            originTag = `<span class="gemini-tag russian"><i class="fa-solid fa-globe"></i> Rus</span>`;
        } else if (profile.is_turkish) {
            originTag = `<span class="gemini-tag turkish"><i class="fa-solid fa-globe"></i> Türk</span>`;
        } else {
            originTag = `<span class="gemini-tag other-origin">Diğer</span>`;
        }
            
        tr.innerHTML = `
            <td>${avatarHTML}</td>
            <td>
                <div class="username-cell">
                    @${profile.username}
                    ${verifiedBadge}
                </div>
            </td>
            <td>${profile.full_name || "-"}</td>
            <td><code>${profile.pk}</code></td>
            <td>
                <div class="gemini-tags-container">
                    ${genderTag}
                    ${originTag}
                </div>
            </td>
            <td>${statusBadge}</td>
            <td>
                <div style="display: flex; gap: 6px;">
                    <a href="${profile.url}" target="_blank" class="btn btn-secondary" style="padding: 6px 10px; font-size: 11px;" title="Instagram'da Gör">
                        <i class="fa-solid fa-arrow-up-right-from-square"></i>
                    </a>
                    <button class="btn btn-primary" onclick="setRecurseTarget('${profile.username}')" style="padding: 6px 10px; font-size: 11px;" title="Bu Profili Kazı">
                        <i class="fa-solid fa-network-wired"></i>
                    </button>
                </div>
            </td>
        `;
        tbody.appendChild(tr);
    });
}

// Sub-scraping capability (recursive lookup)
function setRecurseTarget(username) {
    document.getElementById("target-input").value = username;
    document.getElementById("target-input").focus();
    // Auto-scroll sidebar into view if mobile
    document.querySelector(".sidebar").scrollIntoView({ behavior: "smooth" });
}

// Client-Side Live search filtering (Search text + Gemini Gender + Gemini Origin)
function filterResultsTable() {
    const query = document.getElementById("table-search").value.toLowerCase().trim();
    const genderFilter = document.getElementById("filter-gender").value;
    const originFilter = document.getElementById("filter-origin").value;
    
    const rows = document.querySelectorAll("#profiles-tbody tr");
    
    rows.forEach(row => {
        // Skip empty row indicator
        if (row.cells.length < 6) return;
        
        const indexAttr = row.getAttribute("data-index");
        if (indexAttr === null) return;
        
        const index = parseInt(indexAttr);
        const profile = scrapedProfiles[index];
        if (!profile) return;
        
        // 1. Gender Filter Match
        const matchesGender = (genderFilter === "all") || (profile.gender === genderFilter);
        
        // 2. Origin Filter Match
        let matchesOrigin = false;
        if (originFilter === "all") {
            matchesOrigin = true;
        } else if (originFilter === "russian") {
            matchesOrigin = profile.is_russian === true;
        } else if (originFilter === "turkish") {
            matchesOrigin = profile.is_turkish === true;
        } else if (originFilter === "other") {
            matchesOrigin = !profile.is_russian && !profile.is_turkish;
        }
        
        // 3. Search text Match
        const username = profile.username.toLowerCase();
        const fullName = (profile.full_name || "").toLowerCase();
        const pk = String(profile.pk).toLowerCase();
        const matchesSearch = username.includes(query) || fullName.includes(query) || pk.includes(query);
        
        if (matchesGender && matchesOrigin && matchesSearch) {
            row.classList.remove("hidden");
        } else {
            row.classList.add("hidden");
        }
    });
}

// Export Data (JSON, CSV, Excel)
function exportData(format) {
    if (scrapedProfiles.length === 0) {
        alert("Dışa aktarılacak veri bulunamadı.");
        return;
    }
    
    const targetName = document.getElementById("target-input").value.replace(/[^a-z0-9]/gi, '_').toLowerCase();
    const filename = `instascrape_${targetName}_${new Date().toISOString().slice(0, 10)}`;
    
    // Prepare pure data (removing DOM-specific attributes)
    const exportRows = scrapedProfiles.map(p => ({
        "Kullanıcı Adı": p.username,
        "Tam İsim": p.full_name,
        "PK ID": p.pk,
        "Cinsiyet (Yapay Zeka)": p.gender === "female" ? "Kız" : (p.gender === "male" ? "Erkek" : "Belirsiz"),
        "Köken (Yapay Zeka)": p.is_russian ? "Rus" : (p.is_turkish ? "Türk" : "Diğer"),
        "Gizli mi": p.is_private ? "Evet" : "Hayır",
        "Onaylı mı": p.is_verified ? "Evet" : "Hayır",
        "Profil Linki": p.url
    }));
    
    if (format === "json") {
        const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(scrapedProfiles, null, 2));
        const downloadAnchor = document.createElement('a');
        downloadAnchor.setAttribute("href", dataStr);
        downloadAnchor.setAttribute("download", `${filename}.json`);
        document.body.appendChild(downloadAnchor);
        downloadAnchor.click();
        downloadAnchor.remove();
        
    } else if (format === "csv") {
        // Generate CSV string
        const headers = Object.keys(exportRows[0]).join(",");
        const csvRows = exportRows.map(row => 
            Object.values(row).map(value => `"${String(value).replace(/"/g, '""')}"`).join(",")
        );
        const csvContent = "data:text/csv;charset=utf-8,\uFEFF" + [headers, ...csvRows].join("\n");
        
        const downloadAnchor = document.createElement('a');
        downloadAnchor.setAttribute("href", encodeURI(csvContent));
        downloadAnchor.setAttribute("download", `${filename}.csv`);
        document.body.appendChild(downloadAnchor);
        downloadAnchor.click();
        downloadAnchor.remove();
        
    } else if (format === "xlsx") {
        // Check if XLSX library is loaded
        if (typeof XLSX === "undefined") {
            alert("Excel kütüphanesi yüklenemedi. Lütfen internet bağlantınızı kontrol edin.");
            return;
        }
        
        // Generate Excel Worksheet
        const ws = XLSX.utils.json_to_sheet(exportRows);
        const wb = XLSX.utils.book_new();
        XLSX.utils.book_append_sheet(wb, ws, "Profiller");
        
        // Trigger download
        XLSX.writeFile(wb, `${filename}.xlsx`);
    }
}

// AI Configuration Page Event Handlers
function onAIProviderChange() {
    const provider = document.getElementById("ai-provider-select").value;
    const keyGroup = document.getElementById("ai-key-group");
    const modelGroup = document.getElementById("ai-model-group");
    const endpointGroup = document.getElementById("ai-endpoint-group");
    const modelInput = document.getElementById("ai-model-input");

    // Defaults for providers
    const defaults = {
        "none": { model: "", hasKey: false, hasEndpoint: false },
        "openrouter": { model: "meta-llama/llama-3.3-70b-instruct:free", hasKey: true, hasEndpoint: false },
        "groq": { model: "llama-3.3-70b-specdec", hasKey: true, hasEndpoint: false },
        "together": { model: "meta-llama/Llama-3.3-70b-instruct-turbo", hasKey: true, hasEndpoint: false },
        "ollama": { model: "llama3", hasKey: false, hasEndpoint: true },
        "gemini": { model: "gemini-flash-latest", hasKey: true, hasEndpoint: false }
    };

    const config = defaults[provider] || defaults["none"];
    
    // Set default model name
    modelInput.value = config.model;

    // Toggle fields visibility
    if (config.hasKey) keyGroup.classList.remove("hidden");
    else keyGroup.classList.add("hidden");

    if (config.model) modelGroup.classList.remove("hidden");
    else modelGroup.classList.add("hidden");

    if (config.hasEndpoint) endpointGroup.classList.remove("hidden");
    else endpointGroup.classList.add("hidden");
}

async function loadAIConfig() {
    try {
        const response = await fetch(`${API_BASE}/api/config`);
        const data = await response.json();
        
        if (data.api_provider) {
            document.getElementById("ai-provider-select").value = data.api_provider;
            document.getElementById("ai-key-input").value = data.api_key || "";
            document.getElementById("ai-model-input").value = data.model_name || "";
            document.getElementById("ai-endpoint-input").value = data.custom_endpoint || "";
            
            // Adjust fields visibility based on loaded provider
            const keyGroup = document.getElementById("ai-key-group");
            const modelGroup = document.getElementById("ai-model-group");
            const endpointGroup = document.getElementById("ai-endpoint-group");
            
            const hasKey = ["openrouter", "groq", "together", "gemini"].includes(data.api_provider);
            const hasModel = data.api_provider !== "none";
            const hasEndpoint = data.api_provider === "ollama";
            
            if (hasKey) keyGroup.classList.remove("hidden");
            else keyGroup.classList.add("hidden");
            
            if (hasModel) modelGroup.classList.remove("hidden");
            else modelGroup.classList.add("hidden");
            
            if (hasEndpoint) endpointGroup.classList.remove("hidden");
            else endpointGroup.classList.add("hidden");
        }
    } catch (error) {
        console.error("AI Config load failed:", error);
    }
}

async function handleSaveAIConfig() {
    const provider = document.getElementById("ai-provider-select").value;
    const apiKey = document.getElementById("ai-key-input").value.trim();
    const modelName = document.getElementById("ai-model-input").value.trim();
    const customEndpoint = document.getElementById("ai-endpoint-input").value.trim();
    
    const saveBtn = document.getElementById("save-ai-btn");
    const originalText = saveBtn.innerHTML;
    
    saveBtn.disabled = true;
    saveBtn.innerHTML = `<i class="fa-solid fa-spinner animate-pulse"></i> Kaydediliyor...`;
    
    try {
        const response = await fetch(`${API_BASE}/api/config`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                api_provider: provider,
                api_key: apiKey,
                model_name: modelName,
                custom_endpoint: customEndpoint
            })
        });
        
        const data = await response.json();
        if (response.ok && data.status === "success") {
            alert("Yapay Zeka ayarları başarıyla kaydedildi.");
            await loadAIConfig();
        } else {
            alert(`Kayıt başarısız: ${data.detail || "Bilinmeyen Hata"}`);
        }
    } catch (error) {
        console.error("Save AI Config failed:", error);
        alert("Bağlantı hatası: Yapay Zeka ayarları kaydedilemedi.");
    } finally {
        saveBtn.disabled = false;
        saveBtn.innerHTML = originalText;
    }
}
