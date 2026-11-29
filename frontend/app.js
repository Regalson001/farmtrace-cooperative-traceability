
"use strict";

/* ==========================================
   FARMTRACE APPLICATION
========================================== */

const API = "/api";

const state = {
    farmers: [],
    weighIns: [],
    lots: [],
    syncing: false
};

const $ = (id) => document.getElementById(id);


/* ==========================================
   INDEXEDDB OFFLINE STORAGE
========================================== */

const DB_NAME = "farmtrace-offline";
const STORE_NAME = "pending-weigh-ins";

function openDatabase() {
    return new Promise((resolve, reject) => {
        const request = indexedDB.open(DB_NAME, 1);

        request.onupgradeneeded = () => {
            const db = request.result;

            if (!db.objectStoreNames.contains(STORE_NAME)) {
                db.createObjectStore(STORE_NAME, {
                    keyPath: "client_id"
                });
            }
        };

        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
    });
}

async function saveOffline(record) {
    const db = await openDatabase();

    return new Promise((resolve, reject) => {
        const transaction = db.transaction(
            STORE_NAME,
            "readwrite"
        );

        transaction.objectStore(STORE_NAME).put(record);

        transaction.oncomplete = resolve;
        transaction.onerror = () => reject(transaction.error);
    });
}

async function getOfflineRecords() {
    const db = await openDatabase();

    return new Promise((resolve, reject) => {
        const transaction = db.transaction(
            STORE_NAME,
            "readonly"
        );

        const request = transaction
            .objectStore(STORE_NAME)
            .getAll();

        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
    });
}

async function deleteOfflineRecord(clientId) {
    const db = await openDatabase();

    return new Promise((resolve, reject) => {
        const transaction = db.transaction(
            STORE_NAME,
            "readwrite"
        );

        transaction.objectStore(STORE_NAME).delete(clientId);

        transaction.oncomplete = resolve;
        transaction.onerror = () => reject(transaction.error);
    });
}


/* ==========================================
   API CLIENT
========================================== */

async function apiRequest(endpoint, options = {}) {

    const response = await fetch(`${API}${endpoint}`, {
        ...options,

        headers: {
            "Content-Type": "application/json",
            ...options.headers
        }
    });

    if (!response.ok) {
        const error = await response.json().catch(() => ({}));

        throw new Error(
            error.detail || `Request failed: ${response.status}`
        );
    }

    return response.json();
}

function createId() {
    return crypto.randomUUID
        ? crypto.randomUUID()
        : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[char]);
}


/* ==========================================
   NOTIFICATIONS
========================================== */

function notify(message, isError = false) {

    const element = $("form-message");

    if (!element) {
        alert(message);
        return;
    }

    element.textContent = message;

    element.style.color = isError
        ? "#b34c3d"
        : "#245d43";
}


/* ==========================================
   NAVIGATION
========================================== */

function navigate(page) {

    document.querySelectorAll(".page").forEach(section => {
        section.classList.remove("active");
    });

    document.querySelectorAll(".nav-item").forEach(button => {
        button.classList.remove("active");
    });

    const target = $(page);

    if (!target) return;

    target.classList.add("active");

    const button = document.querySelector(
        `.nav-item[data-page="${page}"]`
    );

    if (button) button.classList.add("active");

    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });
}

window.navigate = navigate;

document.querySelectorAll(".nav-item").forEach(button => {

    button.addEventListener("click", () => {
        navigate(button.dataset.page);
    });

});


/* ==========================================
   NETWORK STATUS
========================================== */

function updateNetworkStatus() {

    const badge = $("network-status");

    if (!badge) return;

    if (navigator.onLine) {
        badge.textContent = "● ONLINE";
        badge.style.color = "#c5ed79";
    } else {
        badge.textContent = "● OFFLINE";
        badge.style.color = "#ffb6a5";
    }
}

async function updateQueueCount() {

    const records = await getOfflineRecords();

    $("queue-count").textContent =
        `${records.length} pending`;
}

window.addEventListener("online", async () => {

    updateNetworkStatus();

    await syncOfflineRecords();

    await loadDashboard();

});

window.addEventListener("offline", updateNetworkStatus);


/* ==========================================
   DASHBOARD DATA
========================================== */

async function loadDashboard() {

    if (navigator.onLine) {

        try {

            const [farmers, weighIns, lots] = await Promise.all([
                apiRequest("/farmers"),
                apiRequest("/weigh-ins"),
                apiRequest("/lots")
            ]);

            state.farmers = farmers;
            state.weighIns = weighIns;
            state.lots = lots;

        } catch (error) {

            console.error("Dashboard refresh:", error);

        }
    }

    renderDashboard();
    renderFarmers();
    renderLots();
    renderFarmerOptions();

    await updateQueueCount();
    updateNetworkStatus();
}


/* ==========================================
   DASHBOARD RENDERING
========================================== */

function renderDashboard() {

    $("stat-farmers").textContent = state.farmers.length;

    $("stat-weighins").textContent =
        state.weighIns.length;

    const totalWeight = state.weighIns.reduce(
        (total, slip) => total + Number(slip.net_kg),
        0
    );

    $("stat-weight").textContent =
        `${totalWeight.toLocaleString("en-KE", {
            maximumFractionDigits: 2
        })} kg`;

    $("stat-lots").textContent = state.lots.length;

    $("overview-slips").innerHTML =
        state.weighIns.slice(0, 7).map(slip => {

            const farmer = state.farmers.find(
                item => item.id === slip.farmer_id
            );

            return `
                <tr>
                    <td>#${slip.id}</td>
                    <td>${escapeHTML(
                        farmer?.full_name || `Farmer ${slip.farmer_id}`
                    )}</td>
                    <td>${escapeHTML(slip.crop)}</td>
                    <td><strong>${Number(slip.net_kg).toFixed(2)}</strong></td>
                    <td>${escapeHTML(slip.grade)}</td>
                </tr>
            `;

        }).join("") || `
            <tr>
                <td colspan="5">No records available.</td>
            </tr>
        `;

    $("overview-lots").innerHTML =
        state.lots.slice(0, 5).map(lot => {

            const assigned = state.weighIns.filter(
                slip => slip.lot_id === lot.id
            );

            const weight = assigned.reduce(
                (sum, slip) => sum + slip.net_kg,
                0
            );

            return `
                <div class="data-row">
                    <div>
                        <strong>${escapeHTML(lot.lot_code)}</strong>
                        <small>
                            ${escapeHTML(lot.crop)}
                            · ${assigned.length} weigh-ins
                        </small>
                    </div>

                    <strong>${weight.toFixed(2)} kg</strong>
                </div>
            `;

        }).join("") || `
            <p class="muted">No export lots available.</p>
        `;
}


/* ==========================================
   FARMER MANAGEMENT
========================================== */

function renderFarmers() {

    $("farmer-total").textContent =
        `${state.farmers.length} FARMERS`;

    $("farmers-list").innerHTML =
        state.farmers.map(farmer => `

            <div class="data-row">

                <div>
                    <strong>${escapeHTML(farmer.full_name)}</strong>

                    <small>
                        ${escapeHTML(farmer.farmer_code)}
                        · ${escapeHTML(farmer.cooperative || "No cooperative")}
                    </small>

                    <small>
                        ${escapeHTML(farmer.farm_name || "No farm name")}
                        · ${escapeHTML(farmer.phone || "No phone")}
                    </small>
                </div>

                <span class="live-label">ACTIVE</span>

            </div>

        `).join("") || `
            <p class="muted">No registered farmers yet.</p>
        `;
}

function renderFarmerOptions() {

    const select = $("farmer_id");

    const selected = select.value;

    select.innerHTML = `
        <option value="">Select farmer</option>

        ${state.farmers.map(farmer => `
            <option value="${farmer.id}">
                ${escapeHTML(farmer.farmer_code)}
                — ${escapeHTML(farmer.full_name)}
            </option>
        `).join("")}
    `;

    select.value = selected;
}

$("farmer-form").addEventListener("submit", async event => {

    event.preventDefault();

    const payload = {

        farmer_code: $("farmer_code").value.trim(),

        full_name: $("full_name").value.trim(),

        phone: $("phone").value.trim(),

        cooperative: $("cooperative").value.trim(),

        farm_name: $("farm_name").value.trim(),

        latitude: $("farm_latitude").value === ""
            ? null
            : Number($("farm_latitude").value),

        longitude: $("farm_longitude").value === ""
            ? null
            : Number($("farm_longitude").value)
    };

    try {

        await apiRequest("/farmers", {
            method: "POST",
            body: JSON.stringify(payload)
        });

        event.target.reset();

        await loadDashboard();

        alert("Farmer registered successfully.");

    } catch (error) {

        alert(error.message);

    }

});


/* ==========================================
   WEIGH-IN CALCULATIONS
========================================== */

function calculateNetWeight() {

    const gross = Number($("gross_kg").value) || 0;

    const tare = Number($("tare_kg").value) || 0;

    const net = gross - tare;

    $("net-preview").textContent =
        `${Math.max(0, net).toFixed(3)} KG`;
}

$("gross_kg").addEventListener(
    "input",
    calculateNetWeight
);

$("tare_kg").addEventListener(
    "input",
    calculateNetWeight
);


/* ==========================================
   GPS LOCATION
========================================== */

$("gps-btn").addEventListener("click", () => {

    if (!navigator.geolocation) {

        notify("GPS is not supported by this browser.", true);

        return;
    }

    notify("Requesting farm location...");

    navigator.geolocation.getCurrentPosition(

        position => {

            $("latitude").value =
                position.coords.latitude.toFixed(7);

            $("longitude").value =
                position.coords.longitude.toFixed(7);

            notify("Farm coordinates captured successfully.");

        },

        error => {

            notify(
                `Unable to retrieve location: ${error.message}`,
                true
            );

        },

        {
            enableHighAccuracy: true,
            timeout: 15000,
            maximumAge: 0
        }

    );

});


/* ==========================================
   WEIGH-IN SUBMISSION
========================================== */

$("weigh-form").addEventListener("submit", async event => {

    event.preventDefault();

    const payload = {

        client_id: createId(),

        farmer_id: Number($("farmer_id").value),

        crop: $("crop").value,

        gross_kg: Number($("gross_kg").value),

        tare_kg: Number($("tare_kg").value || 0),

        moisture_pct: $("moisture_pct").value === ""
            ? null
            : Number($("moisture_pct").value),

        grade: $("grade").value,

        latitude: $("latitude").value === ""
            ? null
            : Number($("latitude").value),

        longitude: $("longitude").value === ""
            ? null
            : Number($("longitude").value),

        notes: $("notes").value.trim()

    };

    if (!payload.farmer_id) {
        notify("Please select a registered farmer.", true);
        return;
    }

    if (payload.gross_kg <= 0) {
        notify("Gross weight must be greater than zero.", true);
        return;
    }

    if (payload.gross_kg < payload.tare_kg) {
        notify("Gross weight cannot be below tare weight.", true);
        return;
    }

    if (
        (payload.latitude === null) !==
        (payload.longitude === null)
    ) {
        notify("Enter both GPS coordinates or leave both blank.", true);
        return;
    }

    try {

        if (navigator.onLine) {

            try {

                await apiRequest("/weigh-ins", {
                    method: "POST",
                    body: JSON.stringify(payload)
                });

                notify("Weigh-in successfully saved.");

            } catch (error) {

                // Preserve the record when a network request fails.
                await saveOffline(payload);

                notify(
                    "Connection interrupted. Record saved locally.",
                    true
                );

            }

        } else {

            await saveOffline(payload);

            notify(
                "Offline record saved. It will synchronize when online."
            );

        }

        event.target.reset();

        $("tare_kg").value = "0";

        calculateNetWeight();

        await loadDashboard();

    } catch (error) {

        notify(error.message, true);

    }

});


/* ==========================================
   OFFLINE SYNCHRONIZATION
========================================== */

async function syncOfflineRecords() {

    if (!navigator.onLine || state.syncing) return;

    state.syncing = true;

    try {

        const pending = await getOfflineRecords();

        for (const record of pending) {

            try {

                await apiRequest("/weigh-ins", {
                    method: "POST",
                    body: JSON.stringify(record)
                });

                await deleteOfflineRecord(record.client_id);

            } catch (error) {

                console.error(
                    "Synchronization paused:",
                    error.message
                );

                break;

            }

        }

    } finally {

        state.syncing = false;

        await updateQueueCount();

    }

}


/* ==========================================
   EXPORT LOT MANAGEMENT
========================================== */

function renderLots() {

    $("lots-list").innerHTML =
        state.lots.map(lot => {

            const assigned = state.weighIns.filter(
                slip => slip.lot_id === lot.id
            );

            const available = state.weighIns.filter(
                slip =>
                    !slip.lot_id &&
                    slip.crop.toLowerCase() === lot.crop.toLowerCase()
            );

            const totalWeight = assigned.reduce(
                (sum, slip) => sum + Number(slip.net_kg),
                0
            );

            return `

                <div class="data-row lot-row">

                    <div>
                        <strong>${escapeHTML(lot.lot_code)}</strong>

                        <small>
                            ${escapeHTML(lot.crop)}
                            · ${escapeHTML(lot.destination)}
                        </small>

                        <small>
                            ${assigned.length} weigh-ins
                            · ${totalWeight.toFixed(2)} kg
                        </small>

                        <small>
                            Container:
                            ${escapeHTML(lot.container_ref || "Not assigned")}
                        </small>
                    </div>

                    <div class="data-row-actions">

                        ${available.length ? `

                            <select id="assign-${lot.id}">
                                <option value="">Select slip</option>

                                ${available.map(slip => `
                                    <option value="${slip.id}">
                                        Slip #${slip.id}
                                        · ${slip.net_kg} kg
                                    </option>
                                `).join("")}

                            </select>

                            <button
                                class="secondary-button"
                                onclick="assignSlip(${lot.id})">
                                Assign
                            </button>

                        ` : ""}

                        <button
                            class="secondary-button"
                            onclick="openManifest(${lot.id})">
                            Manifest ↗
                        </button>

                    </div>

                </div>

            `;

        }).join("") || `
            <p class="muted">No export batches created yet.</p>
        `;
}

$("lot-form").addEventListener("submit", async event => {

    event.preventDefault();

    const payload = {

        lot_code: $("lot_code").value.trim(),

        crop: $("lot-crop").value,

        destination: $("destination").value.trim(),

        container_ref: $("container_ref").value.trim()

    };

    try {

        await apiRequest("/lots", {
            method: "POST",
            body: JSON.stringify(payload)
        });

        event.target.reset();

        $("destination").value = "EU";

        await loadDashboard();

        alert("Export lot created successfully.");

    } catch (error) {

        alert(error.message);

    }

});


/* ==========================================
   ASSIGN WEIGH-IN TO EXPORT LOT
========================================== */

window.assignSlip = async function(lotId) {

    const selected = $(`assign-${lotId}`).value;

    if (!selected) {
        alert("Select a weigh-in record first.");
        return;
    }

    try {

        await apiRequest(
            `/lots/${lotId}/weigh-ins/${selected}`,
            {
                method: "POST"
            }
        );

        await loadDashboard();

        alert("Weigh-in assigned to export lot.");

    } catch (error) {

        alert(error.message);

    }

};


/* ==========================================
   EXPORT MANIFEST
========================================== */

window.openManifest = async function(lotId) {

    try {

        const manifest = await apiRequest(
            `/lots/${lotId}/manifest`
        );

        const popup = window.open("", "_blank");

        if (!popup) {
            alert("Allow popups to view the manifest.");
            return;
        }

        const rows = manifest.records.map(record => `

            <tr>
                <td>${escapeHTML(record.farmer_code)}</td>
                <td>${escapeHTML(record.farmer_name)}</td>
                <td>${escapeHTML(record.crop)}</td>
                <td>${Number(record.net_kg).toFixed(3)}</td>
                <td>${escapeHTML(record.grade)}</td>
                <td>
                    ${record.latitude ?? "—"},
                    ${record.longitude ?? "—"}
                </td>
            </tr>

        `).join("");

        const anomalies = manifest.anomalies.map(item => `

            <li>
                <strong>${escapeHTML(item.severity)}</strong>:
                ${escapeHTML(item.message)}
                — Slip ${item.weigh_in_id}
            </li>

        `).join("");

        const qrUrl = `/api/lots/${lotId}/qr`;

        popup.document.write(`

            <!DOCTYPE html>
            <html>
            <head>
                <title>${escapeHTML(manifest.lot.lot_code)} Manifest</title>

                <style>
                    body {
                        font-family: Arial, sans-serif;
                        padding: 35px;
                        color: #20352a;
                    }

                    h1 { color: #245d43; }

                    table {
                        width: 100%;
                        border-collapse: collapse;
                        margin-top: 25px;
                    }

                    th, td {
                        border: 1px solid #ddd;
                        padding: 10px;
                        text-align: left;
                        font-size: 12px;
                    }

                    th { background: #edf4ed; }

                    .summary {
                        display: flex;
                        gap: 35px;
                        margin: 25px 0;
                    }

                    .summary strong {
                        display: block;
                        font-size: 23px;
                        color: #245d43;
                    }

                    @media print {
                        button { display: none; }
                    }
                </style>
            </head>

            <body>

                <h1>FARMTRACE</h1>

                <h2>Export Traceability Manifest</h2>

                <p>
                    <strong>Lot:</strong>
                    ${escapeHTML(manifest.lot.lot_code)}
                </p>

                <p>
                    <strong>Crop:</strong>
                    ${escapeHTML(manifest.lot.crop)}
                </p>

                <p>
                    <strong>Destination:</strong>
                    ${escapeHTML(manifest.lot.destination)}
                </p>

                <div class="summary">

                    <div>
                        <strong>${manifest.summary.farmer_count}</strong>
                        Farmers
                    </div>

                    <div>
                        <strong>${manifest.summary.weigh_in_count}</strong>
                        Weigh-ins
                    </div>

                    <div>
                        <strong>${manifest.summary.total_net_kg}</strong>
                        Net kilograms
                    </div>

                </div>

                <img src="${qrUrl}" width="130" alt="Lot QR code">

                <h3>Quality and data flags</h3>

                <ul>
                    ${anomalies || "<li>No automatic flags detected.</li>"}
                </ul>

                <h3>Farmer traceability records</h3>

                <table>
                    <thead>
                        <tr>
                            <th>Farmer code</th>
                            <th>Farmer name</th>
                            <th>Crop</th>
                            <th>Net kg</th>
                            <th>Grade</th>
                            <th>GPS</th>
                        </tr>
                    </thead>

                    <tbody>
                        ${rows || "<tr><td colspan='6'>No records.</td></tr>"}
                    </tbody>
                </table>

                <p>
                    Generated by FarmTrace.
                    Prototype traceability document;
                    not an official export certificate.
                </p>

                <button onclick="window.print()">
                    Print manifest
                </button>

                <p>
                    <a href="/api/lots/${lotId}/manifest">
                        JSON Manifest
                    </a>
                    |
                    <a href="/api/lots/${lotId}/manifest.csv">
                        Download CSV
                    </a>
                </p>

            </body>
            </html>

        `);

        popup.document.close();

    } catch (error) {

        alert(error.message);

    }

};


/* ==========================================
   SERVICE WORKER
========================================== */

if ("serviceWorker" in navigator) {

    window.addEventListener("load", () => {

        navigator.serviceWorker.register("/sw.js")
            .catch(error => {
                console.error("Service worker error:", error);
            });

    });

}


/* ==========================================
   APPLICATION INITIALIZATION
========================================== */

async function initializeFarmTrace() {

    updateNetworkStatus();

    calculateNetWeight();

    await loadDashboard();

    await syncOfflineRecords();

    await loadDashboard();

}

initializeFarmTrace();
