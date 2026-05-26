/**
 * Inqaz Command Center — Dashboard Application Logic
 *
 * Features:
 * - WebSocket: real-time incident feed from AI backend
 * - REST API: CRUD operations on incidents
 * - Chart.js: analytics visualizations
 * - Leaflet.js: incident map pins
 */

const API_BASE = window.location.origin;
const WS_URL = `ws://${window.location.host}/ws/incidents`;

let wsConnection = null;
let incidentMap = null;
let mapMarkers = [];
let typeChart = null;
let trendChart = null;
let wsReconnectDelay = 1000; // Start with 1 second backoff
const MAX_WS_RECONNECT_DELAY = 30000; // Cap at 30 seconds

// ── Authentication ────────────────────────────────────────────────────────────

function showLogin() {
    document.getElementById('login-overlay').style.display = 'flex';
}

function hideLogin() {
    document.getElementById('login-overlay').style.display = 'none';
}

async function secureFetch(url, options = {}) {
    const token = localStorage.getItem('inqaz_token');
    if (!token) {
        showLogin();
        throw new Error("No token");
    }
    options.headers = {
        ...options.headers,
        'Authorization': `Bearer ${token}`
    };
    const resp = await window.fetch(url, options);
    if (resp.status === 401) {
        localStorage.removeItem('inqaz_token');
        showLogin();
        throw new Error("Unauthorized");
    }
    return resp;
}

// ── Initialization ──────────────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
    const loginForm = document.getElementById('login-form');
    if (loginForm) {
        loginForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const user = document.getElementById('login-user').value;
            const pass = document.getElementById('login-pass').value;
            const formData = new URLSearchParams();
            formData.append('username', user);
            formData.append('password', pass);
            
            try {
                const resp = await window.fetch(`${API_BASE}/api/v1/auth/login`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                    body: formData
                });
                
                if (resp.ok) {
                    const data = await resp.json();
                    localStorage.setItem('inqaz_token', data.access_token);
                    document.getElementById('login-error').style.display = 'none';
                    hideLogin();
                    initDashboard();
                } else {
                    const err = document.getElementById('login-error');
                    err.textContent = "Invalid username or password";
                    err.style.display = 'block';
                }
            } catch (err) {
                console.error(err);
            }
        });
    }

    if (!localStorage.getItem('inqaz_token')) {
        showLogin();
    } else {
        initDashboard();
    }
});

function initDashboard() {
    initTabs();
    initWebSocket();
    initMap();
    loadIncidents();
    loadAnalytics();

    // Auto-refresh every 30 seconds
    setInterval(() => {
        loadIncidents();
        loadAnalytics();
    }, 30000);
}


// ── Tab Navigation ──────────────────────────────────────────────────────────

function initTabs() {
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
            btn.classList.add('active');
            document.getElementById(btn.dataset.tab).classList.add('active');

            if (btn.dataset.tab === 'tab-map' && incidentMap) {
                setTimeout(() => incidentMap.invalidateSize(), 100);
            }
            if (btn.dataset.tab === 'tab-analytics') {
                loadAnalytics();
            }
        });
    });
}


// ── WebSocket Connection ────────────────────────────────────────────────────

function initWebSocket() {
    const indicator = document.getElementById('ws-indicator');
    if (!indicator) return;

    try {
        const token = localStorage.getItem('inqaz_token');
        if (!token) {
            indicator.className = 'ws-indicator disconnected';
            indicator.innerHTML = '<span class="ws-dot"></span> Unauthenticated';
            return;
        }

        // Close any active connection before opening a new one
        if (wsConnection) {
            try { wsConnection.close(); } catch (_) {}
        }

        wsConnection = new WebSocket(`${WS_URL}?token=${token}`);

        wsConnection.onopen = () => {
            wsReconnectDelay = 1000; // Reset backoff delay on successful connection
            indicator.className = 'ws-indicator connected';
            indicator.innerHTML = '<span class="ws-dot"></span> Live';
        };

        wsConnection.onmessage = (event) => {
            const data = JSON.parse(event.data);
            showToast(data);
            loadIncidents();
            loadAnalytics();
        };

        wsConnection.onclose = () => {
            indicator.className = 'ws-indicator disconnected';
            indicator.innerHTML = `<span class="ws-dot"></span> Reconnecting in ${wsReconnectDelay / 1000}s...`;
            
            // Exponential Backoff Reconnect
            setTimeout(() => {
                wsReconnectDelay = Math.min(wsReconnectDelay * 2, MAX_WS_RECONNECT_DELAY);
                initWebSocket();
            }, wsReconnectDelay);
        };

        wsConnection.onerror = () => {
            indicator.className = 'ws-indicator disconnected';
            indicator.innerHTML = '<span class="ws-dot"></span> Connection Error';
        };
    } catch (e) {
        indicator.className = 'ws-indicator disconnected';
        indicator.innerHTML = '<span class="ws-dot"></span> Offline';
    }
}


// ── Load Incidents ──────────────────────────────────────────────────────────

async function loadIncidents() {
    try {
        const statusFilter = document.getElementById('filter-status')?.value || '';
        const typeFilter = document.getElementById('filter-type')?.value || '';

        let url = `${API_BASE}/api/v1/dashboard/incidents?limit=100`;
        if (statusFilter) url += `&status=${statusFilter}`;
        if (typeFilter) url += `&incident_type=${typeFilter}`;

        const resp = await secureFetch(url);
        const data = await resp.json();
        renderIncidents(data);
        updateMapMarkers(data);
    } catch (e) {
        console.error('Failed to load incidents:', e);
    }
}

function renderIncidents(incidents) {
    const tbody = document.getElementById('incidents-tbody');
    if (!tbody) return;

    if (incidents.length === 0) {
        tbody.innerHTML = `
            <tr><td colspan="7">
                <div class="empty-state">
                    <div class="icon">📡</div>
                    <h3>No incidents yet</h3>
                    <p>Incidents will appear here when the Inqaz AI detects emergencies</p>
                </div>
            </td></tr>`;
        return;
    }

    tbody.innerHTML = incidents.map(inc => `
        <tr class="clickable" onclick="openIncident('${inc.id}')">
            <td><code style="color: var(--accent); font-weight: 700;">${inc.id}</code></td>
            <td>${formatTime(inc.created_at)}</td>
            <td>${typeBadge(inc.incident_type)}</td>
            <td>${severityBadge(inc.severity_tier, inc.severity_score)}</td>
            <td>${priorityBadge(inc.priority)}</td>
            <td>${statusBadge(inc.status)}</td>
            <td>${inc.response_time_sec != null ? formatDuration(inc.response_time_sec) : '—'}</td>
        </tr>
    `).join('');
}


// ── Incident Detail Modal ───────────────────────────────────────────────────

async function openIncident(id) {
    try {
        const resp = await secureFetch(`${API_BASE}/api/v1/dashboard/incidents/${id}`);
        const data = await resp.json();
        renderModal(data.incident, data.activity_log);
        document.getElementById('modal-overlay').classList.add('open');
    } catch (e) {
        console.error('Failed to load incident:', e);
    }
}

function closeModal() {
    document.getElementById('modal-overlay').classList.remove('open');
}

function renderModal(incident, activity) {
    const body = document.getElementById('modal-body');
    const services = JSON.parse(incident.dispatched_services || '[]');

    body.innerHTML = `
        <div class="detail-grid">
            <div class="detail-item">
                <div class="label">Incident ID</div>
                <div class="value" style="color: var(--accent);">${incident.id}</div>
            </div>
            <div class="detail-item">
                <div class="label">Detection Time</div>
                <div class="value">${formatTime(incident.created_at)}</div>
            </div>
            <div class="detail-item">
                <div class="label">Type</div>
                <div class="value">${typeBadge(incident.incident_type)}</div>
            </div>
            <div class="detail-item">
                <div class="label">Status</div>
                <div class="value">${statusBadge(incident.status)}</div>
            </div>
            <div class="detail-item">
                <div class="label">AI Confidence</div>
                <div class="value">${incident.ai_confidence}%</div>
            </div>
            <div class="detail-item">
                <div class="label">Severity</div>
                <div class="value">${severityBadge(incident.severity_tier, incident.severity_score)}</div>
            </div>
            <div class="detail-item">
                <div class="label">Priority</div>
                <div class="value">${priorityBadge(incident.priority)}</div>
            </div>
            <div class="detail-item">
                <div class="label">Response Time</div>
                <div class="value">${incident.response_time_sec != null ? formatDuration(incident.response_time_sec) : 'Awaiting response'}</div>
            </div>
            <div class="detail-item" style="grid-column: 1 / -1;">
                <div class="label">Location</div>
                <div class="value">
                    <a href="${incident.google_maps_link}" target="_blank" style="color: var(--info); text-decoration: none;">
                        📍 ${incident.gps_lat?.toFixed(4)}, ${incident.gps_lon?.toFixed(4)} — Open in Google Maps
                    </a>
                </div>
            </div>
        </div>

        ${services.length > 0 ? `
            <h3 style="font-size: 14px; color: var(--text-secondary); margin-bottom: 12px;">Dispatched Services</h3>
            ${services.map(s => `
                <div style="padding: 10px; background: var(--bg-card); border-radius: 8px; margin-bottom: 8px; border: 1px solid var(--border);">
                    <strong>${s.service_name}</strong> — ${s.emergency_number}
                    <span style="float: right;" class="badge badge-info">${s.units_deployed} unit(s)</span>
                </div>
            `).join('')}
        ` : ''}

        <h3 style="font-size: 14px; color: var(--text-secondary); margin: 20px 0 12px;">Status Actions</h3>
        <div class="detail-actions">
            <button class="btn btn-respond" onclick="updateStatus('${incident.id}', 'RESPONDING')">Mark as Responding</button>
            <button class="btn btn-resolve" onclick="updateStatus('${incident.id}', 'RESOLVED')">Mark as Resolved</button>
            <button class="btn btn-dismiss" onclick="updateStatus('${incident.id}', 'DISMISSED')">Dismiss</button>
        </div>

        <h3 style="font-size: 14px; color: var(--text-secondary); margin: 20px 0 12px;">Quick Resolution Notes</h3>
        <div style="display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap;">
            <button class="btn" style="background: var(--bg-card); color: var(--text-primary); border: 1px solid var(--border); font-size: 12px; padding: 6px 12px;" onclick="addQuickNote('تم إرسال الإسعاف والدفاع المدني — ETA 10 mins')">عربات الإسعاف والمطافي</button>
            <button class="btn" style="background: var(--bg-card); color: var(--text-primary); border: 1px solid var(--border); font-size: 12px; padding: 6px 12px;" onclick="addQuickNote('تم توجيه المرور لتنظيم الحركة — ETA 5 mins')">توجيه المرور</button>
            <button class="btn" style="background: var(--bg-card); color: var(--text-primary); border: 1px solid var(--border); font-size: 12px; padding: 6px 12px;" onclick="addQuickNote('الوضع آمن، بلاغ كاذب — Dismissed')">بلاغ كاذب (False Alarm)</button>
        </div>
        <textarea id="notes-input" class="notes-area" placeholder="Add resolution notes...">${incident.resolution_notes || ''}</textarea>
        <button class="btn btn-respond" style="margin-top: 8px;" onclick="saveNotes('${incident.id}')">Save Notes</button>

        ${activity.length > 0 ? `
            <h3 style="font-size: 14px; color: var(--text-secondary); margin: 24px 0 12px;">Activity Timeline</h3>
            <div class="timeline">
                ${activity.map(a => `
                    <div class="timeline-item">
                        <div class="time">${formatTime(a.timestamp)}</div>
                        <div class="action">${a.action}: ${a.old_value || ''} → ${a.new_value}</div>
                        <div style="color: var(--text-muted); font-size: 11px;">by ${a.operator}</div>
                    </div>
                `).join('')}
            </div>
        ` : ''}
    `;

    document.getElementById('modal-title').textContent = `Incident #${incident.id}`;
}


// ── Status & Notes Updates ──────────────────────────────────────────────────

async function updateStatus(id, status) {
    try {
        await secureFetch(`${API_BASE}/api/v1/dashboard/incidents/${id}/status`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ status, operator: 'Dashboard Operator' }),
        });
        openIncident(id); // Refresh modal
        loadIncidents();
        loadAnalytics();
    } catch (e) {
        console.error('Failed to update status:', e);
    }
}

async function saveNotes(id) {
    const notes = document.getElementById('notes-input')?.value || '';
    try {
        await secureFetch(`${API_BASE}/api/v1/dashboard/incidents/${id}/notes`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ notes, operator: 'Dashboard Operator' }),
        });
        openIncident(id);
    } catch (e) {
        console.error('Failed to save notes:', e);
    }
}

function addQuickNote(text) {
    const input = document.getElementById('notes-input');
    if (input) {
        input.value = (input.value ? input.value + '\\n' : '') + '[ ' + new Date().toLocaleTimeString('en-US', {hour12: false}) + ' ] ' + text;
    }
}

// ── Map ─────────────────────────────────────────────────────────────────────

function initMap() {
    const mapEl = document.getElementById('incident-map');
    if (!mapEl) return;

    incidentMap = L.map('incident-map').setView([30.0444, 31.2357], 7); // Egypt center
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '© OpenStreetMap, © CARTO',
        maxZoom: 19,
    }).addTo(incidentMap);
}

function updateMapMarkers(incidents) {
    if (!incidentMap) return;

    // Clear existing markers
    mapMarkers.forEach(m => incidentMap.removeLayer(m));
    mapMarkers = [];

    incidents.forEach(inc => {
        if (!inc.gps_lat || !inc.gps_lon) return;

        const color = inc.severity_tier === 'SEVERE' ? '#ef4444' :
                      inc.severity_tier === 'MEDIUM' ? '#f59e0b' : '#3b82f6';

        const marker = L.circleMarker([inc.gps_lat, inc.gps_lon], {
            radius: 8,
            fillColor: color,
            color: color,
            weight: 2,
            opacity: 1,
            fillOpacity: 0.7,
        }).addTo(incidentMap);

        marker.bindPopup(`
            <b style="color: ${color};">${inc.incident_type}</b><br>
            ID: ${inc.id}<br>
            Severity: ${inc.severity_score}%<br>
            Status: ${inc.status}<br>
            <a href="${inc.google_maps_link}" target="_blank">Open in Google Maps</a>
        `);

        mapMarkers.push(marker);
    });
}


// ── Analytics ───────────────────────────────────────────────────────────────

async function loadAnalytics() {
    try {
        const resp = await secureFetch(`${API_BASE}/api/v1/dashboard/analytics`);
        const data = await resp.json();
        renderAnalytics(data);
        renderCharts(data);
    } catch (e) {
        console.error('Failed to load analytics:', e);
    }
}

function renderAnalytics(data) {
    setText('stat-total', data.total_incidents);
    setText('stat-pending', data.by_status.pending);
    setText('stat-responding', data.by_status.responding);
    setText('stat-resolved', data.by_status.resolved);
    setText('stat-avg-response', data.avg_response_time_sec > 0 ? formatDuration(data.avg_response_time_sec) : '—');
    setText('stat-resolution-rate', data.resolution_rate + '%');
}

function renderCharts(data) {
    // Type distribution donut
    const typeCtx = document.getElementById('chart-type');
    if (typeCtx) {
        if (typeChart) typeChart.destroy();

        const types = Object.keys(data.by_type);
        const counts = Object.values(data.by_type);
        const colors = types.map(t => {
            if (t.includes('SEVERE')) return '#ef4444';
            if (t.includes('MODERATE')) return '#f59e0b';
            if (t.includes('MILD')) return '#3b82f6';
            if (t.includes('FIRE')) return '#f97316';
            if (t.includes('INJURY')) return '#ec4899';
            return '#6366f1';
        });

        typeChart = new Chart(typeCtx, {
            type: 'doughnut',
            data: {
                labels: types,
                datasets: [{ data: counts, backgroundColor: colors, borderWidth: 0 }],
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { position: 'bottom', labels: { color: '#8899bb', font: { size: 11 } } },
                },
            },
        });
    }

    // Daily trend line chart
    const trendCtx = document.getElementById('chart-trend');
    if (trendCtx && data.daily_trend.length > 0) {
        if (trendChart) trendChart.destroy();

        trendChart = new Chart(trendCtx, {
            type: 'line',
            data: {
                labels: data.daily_trend.map(d => d.date),
                datasets: [{
                    label: 'Incidents',
                    data: data.daily_trend.map(d => d.count),
                    borderColor: '#6366f1',
                    backgroundColor: 'rgba(99, 102, 241, 0.1)',
                    fill: true,
                    tension: 0.4,
                    borderWidth: 2,
                    pointRadius: 4,
                    pointBackgroundColor: '#6366f1',
                }],
            },
            options: {
                responsive: true,
                scales: {
                    x: { ticks: { color: '#556688' }, grid: { color: '#2a3550' } },
                    y: { ticks: { color: '#556688', stepSize: 1 }, grid: { color: '#2a3550' }, beginAtZero: true },
                },
                plugins: {
                    legend: { display: false },
                },
            },
        });
    }
}


// ── Toast Notifications ─────────────────────────────────────────────────────

function showToast(data) {
    const container = document.getElementById('toast-container');
    const type = data.scene_classification || 'UNKNOWN';
    const isCritical = type.includes('SEVERE') || type.includes('FIRE');
    const cssClass = isCritical ? 'severe' : 'warning';

    const toast = document.createElement('div');
    toast.className = `toast ${cssClass}`;
    toast.innerHTML = `⚡ New Incident: <strong>${type}</strong> — Severity: ${data.severity_score}%`;

    container.appendChild(toast);
    setTimeout(() => toast.remove(), 5000);

    // Audio Alert handling
    if (!window.audioContext) {
        window.audioContext = new (window.AudioContext || window.webkitAudioContext)();
    }
    if (window.audioContext.state === 'suspended') {
        window.audioContext.resume();
    }

    if (isCritical) {
        playSiren();
    } else {
        playChime();
    }
}

function playSiren() {
    if (!window.audioContext) return;
    const ctx = window.audioContext;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.type = 'square';
    osc.frequency.setValueAtTime(800, ctx.currentTime);
    osc.frequency.linearRampToValueAtTime(1200, ctx.currentTime + 0.3);
    osc.frequency.linearRampToValueAtTime(800, ctx.currentTime + 0.6);
    gain.gain.setValueAtTime(0.05, ctx.currentTime);
    osc.start(ctx.currentTime);
    osc.stop(ctx.currentTime + 0.6);
}

function playChime() {
    if (!window.audioContext) return;
    const ctx = window.audioContext;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.type = 'sine';
    osc.frequency.setValueAtTime(880, ctx.currentTime);
    gain.gain.setValueAtTime(0.1, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.5);
    osc.start(ctx.currentTime);
    osc.stop(ctx.currentTime + 0.5);
}


// ── Helpers ─────────────────────────────────────────────────────────────────

function setText(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
}

function formatTime(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    return d.toLocaleString('en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function formatDuration(seconds) {
    if (seconds < 60) return `${Math.round(seconds)}s`;
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
    return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;
}

function typeBadge(type) {
    const map = {
        'SEVERE_CRASH': 'badge-severe',
        'MODERATE_CRASH': 'badge-warning',
        'MILD_CRASH': 'badge-info',
        'VEHICLE_FIRE': 'badge-fire',
        'SEVERE_INJURY': 'badge-severe',
        'MILD_INJURY': 'badge-info',
    };
    return `<span class="badge ${map[type] || 'badge-muted'}">${type}</span>`;
}

function severityBadge(tier, score) {
    const map = { 'SEVERE': 'badge-severe', 'MEDIUM': 'badge-warning', 'MILD': 'badge-info' };
    return `<span class="badge ${map[tier] || 'badge-muted'}">${tier} (${score}%)</span>`;
}

function priorityBadge(priority) {
    const map = { 'P1-CRITICAL': 'badge-severe', 'P2-URGENT': 'badge-warning', 'P3-ROUTINE': 'badge-info' };
    return `<span class="badge ${map[priority] || 'badge-muted'}">${priority}</span>`;
}

function statusBadge(status) {
    const map = {
        'PENDING': 'badge-warning',
        'RESPONDING': 'badge-info',
        'RESOLVED': 'badge-success',
        'DISMISSED': 'badge-muted',
    };
    return `<span class="badge ${map[status] || 'badge-muted'}">${status}</span>`;
}

// ── UX Additions & Actions ──────────────────────────────────────────────────

function toggleLanguage() {
    const isRtl = document.body.getAttribute('dir') === 'rtl';
    const btn = document.getElementById('lang-btn');
    if (isRtl) {
        document.body.removeAttribute('dir');
        btn.textContent = 'عربي';
        document.documentElement.lang = 'en';
    } else {
        document.body.setAttribute('dir', 'rtl');
        btn.textContent = 'English';
        document.documentElement.lang = 'ar';
    }
    // Fix map layout on direction change
    if (incidentMap) {
        setTimeout(() => incidentMap.invalidateSize(), 150);
    }
}

async function exportCSV() {
    try {
        const resp = await secureFetch(`${API_BASE}/api/v1/dashboard/incidents?limit=1000`);
        const incidents = await resp.json();
        
        let csvContent = "ID,Time,Type,Severity,Priority,Status,Lat,Lon\n";
        
        incidents.forEach(inc => {
            const row = [
                inc.id,
                inc.created_at,
                inc.incident_type,
                inc.severity_score,
                inc.priority,
                inc.status,
                inc.gps_lat || '',
                inc.gps_lon || ''
            ].join(",");
            csvContent += row + "\n";
        });
        
        const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.setAttribute("href", url);
        link.setAttribute("download", `shift_summary_${new Date().toISOString().split('T')[0]}.csv`);
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    } catch (e) {
        alert("Failed to export summary: " + e.message);
    }
}

