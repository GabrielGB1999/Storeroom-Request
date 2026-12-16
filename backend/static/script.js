const API_URL = ""; // same origin: the backend serves this page
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const authHeaders = () => ({ 'X-Auth': encodeURIComponent(storekeeperPass) });
let storekeeperPass = '';
let toolsArray = [];
let currentWorkerReqId = null;
let pollInterval = null;

// --- Navigation Logic ---
function showWorkerSection() {
    document.getElementById('worker-section').classList.remove('hidden');
    document.getElementById('login-section').classList.add('hidden');
    document.getElementById('storekeeper-dashboard').classList.add('hidden');
    clearInterval(pollInterval);
}

function showStorekeeperLogin() {
    document.getElementById('worker-section').classList.add('hidden');
    document.getElementById('login-section').classList.remove('hidden');
    document.getElementById('storekeeper-dashboard').classList.add('hidden');
}

// --- Worker Logic ---
function addTool() {
    const input = document.getElementById('w-tool-input');
    const tool = input.value.trim();
    if (tool) {
        toolsArray.push(tool);
        renderTools();
        input.value = '';
        input.focus();
    }
}

function renderTools() {
    const list = document.getElementById('tool-list');
    list.innerHTML = toolsArray.map(t => `<li>${esc(t)}</li>`).join('');
}

async function submitRequest() {
    console.log("Attempting to submit request...");

    const name = document.getElementById('w-name').value;
    const course = document.getElementById('w-course').value;
    const supervisor = document.getElementById('w-supervisor').value;
    
    // UX FIX: If user typed a tool but didn't click 'Add', add it for them
    const pendingTool = document.getElementById('w-tool-input').value.trim();
    if (pendingTool) {
        toolsArray.push(pendingTool);
        document.getElementById('w-tool-input').value = '';
        renderTools();
    }

    if (!name || !course || !supervisor || toolsArray.length === 0) {
        alert("Please, fill all field and request a tool");
        return;
    }

    // UI Feedback: Show immediately
    const overlay = document.getElementById('worker-status-overlay');
    const statusMsg = document.getElementById('status-message');
    overlay.classList.remove('hidden');
    statusMsg.innerText = "Sending...";
    statusMsg.style.color = "#333";

    try {
        const response = await fetch(`${API_URL}/submit_request`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, course, supervisor, tools: toolsArray })
        });

        if (response.status === 403) {
            overlay.classList.add('hidden');
            showBlocked((await response.json()).ban);
            return;
        }
        if (!response.ok) {
            if (response.status === 400) {
                overlay.classList.add('hidden');
                alert("Invalid data: fields max 100 characters, up to 50 tools");
                return;
            }
            throw new Error(`Server error: ${response.status}`);
        }

        const data = await response.json();
        console.log("Request Success:", data);
        currentWorkerReqId = data.id;
        localStorage.setItem('reqId', data.id);

        statusMsg.innerText = "Request Sent";
        statusMsg.style.color = "var(--primary)";
        
        // Start polling
        if (pollInterval) clearInterval(pollInterval);
        pollInterval = setInterval(checkWorkerStatus, 2000);

    } catch (error) {
        console.error("Fetch error:", error);
        statusMsg.innerText = "failed to connect";
        statusMsg.style.color = "red";
        alert("could not connect to server, Check WiFi connection");
        // Hide overlay so they can try again
        setTimeout(() => overlay.classList.add('hidden'), 2000);
    }
}

async function checkWorkerStatus() {
    if(!currentWorkerReqId) return;
    try {
        const res = await fetch(`${API_URL}/check_status/${currentWorkerReqId}`);
        if (!res.ok && res.status !== 404) return;
        const data = await res.json();

        const statusMsg = document.getElementById('status-message');
        const loader = document.querySelector('.loader');
        const resetBtn = document.getElementById('reset-worker-btn');

        if (res.status === 404) {
            if (await checkBlocked()) return; // the storekeeper blocked this request
            // Cleared by the storekeeper, or lost in a restart: we can't tell which.
            statusMsg.innerText = "REQUEST CLOSED. If you did not get your tools, send it again.";
            statusMsg.style.color = "#333";
            loader.style.display = 'none';
            resetBtn.classList.remove('hidden');
            clearInterval(pollInterval);
            localStorage.removeItem('reqId');
        } else if (data.status === 'ready') {
            statusMsg.innerText = "YOUR ORDER IS READY";
            statusMsg.style.color = "var(--secondary)";
        }
    } catch (e) {
        console.log("Polling error", e);
    }
}

function resetWorker() {
    currentWorkerReqId = null;
    localStorage.removeItem('reqId');
    toolsArray = [];
    document.getElementById('w-name').value = '';
    document.getElementById('w-course').value = '';
    document.getElementById('w-supervisor').value = '';
    document.getElementById('w-tool-input').value = ''; // Clear pending input too
    renderTools();
    document.getElementById('worker-status-overlay').classList.add('hidden');
    document.querySelector('.loader').style.display = 'block';
    document.getElementById('reset-worker-btn').classList.add('hidden');
}

// --- Storekeeper Logic ---
async function loginStorekeeper() {
    storekeeperPass = document.getElementById('sk-password').value;
    try {
        const res = await fetch(`${API_URL}/get_requests`, { headers: authHeaders() });
        if (!res.ok) throw new Error("bad password");
    } catch (e) {
        document.getElementById('login-error').innerText = "Invalid Password";
        return;
    }
    document.getElementById('login-error').innerText = "";
    document.getElementById('login-section').classList.add('hidden');
    document.getElementById('storekeeper-dashboard').classList.remove('hidden');
    fetchRequests();
    if (pollInterval) clearInterval(pollInterval);
    pollInterval = setInterval(fetchRequests, 3000);
}

function logoutStorekeeper() {
    clearInterval(pollInterval);
    document.getElementById('sk-password').value = '';
    storekeeperPass = '';
    showStorekeeperLogin();
}

async function fetchRequests() {
    try {
        const res = await fetch(`${API_URL}/get_requests`, { headers: authHeaders() });
        if (!res.ok) throw new Error("Failed to fetch");
        const requests = await res.json();
        const container = document.getElementById('requests-grid');
        
        container.innerHTML = requests.map(req => `
            <div class="req-box ${req.status === 'ready' ? 'ready' : ''}">
                <h3>${esc(req.name)}</h3>
                <p><strong>Course:</strong> ${esc(req.course)}</p>
                <p><strong>Sup:</strong> ${esc(req.supervisor)}</p>
                <hr>
                <ul>${req.tools.map(t => `<li>${esc(t)}</li>`).join('')}</ul>
                <div class="req-actions">
                    ${req.status === 'pending' 
                    ? `<button class="btn-secondary" onclick="updateStatus('${esc(req.id)}', 'ready')">Call Worker</button>` 
                    : `<span style="color:var(--secondary); font-weight:bold; padding: 10px 0;">CALLED</span>`}
                    
                    <button class="btn-danger" onclick="updateStatus('${esc(req.id)}', 'fulfilled')">Clear</button>
                    <button class="btn-danger" onclick="blockRequest('${esc(req.id)}')">Block</button>
                </div>
            </div>
        `).join('');
    } catch (error) {
        console.error("Storekeeper fetch error:", error);
    }
}

async function blockRequest(id) {
    if (!confirm("Block this user as a prank? Only administration can unblock them.")) return;
    const res = await fetch(`${API_URL}/block`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify({ id })
    });
    if (!res.ok && res.status !== 404) alert("Block failed, try again");
    fetchRequests();
}

async function clearAll() {
    if (!confirm("Clear ALL requests?")) return;
    const res = await fetch(`${API_URL}/clear_all`, { method: 'POST', headers: authHeaders() });
    if (!res.ok) alert("Update failed, try again");
    fetchRequests();
}

async function updateStatus(id, status) {
    try {
        const res = await fetch(`${API_URL}/update_status`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', ...authHeaders() },
            body: JSON.stringify({ id, status })
        });
        if (!res.ok && res.status !== 404) alert("Update failed, try again");
        fetchRequests();
    } catch (e) {
        console.error("Update status error:", e);
    }
}

// Resume after a page reload (phones often reload the tab)
const savedReqId = localStorage.getItem('reqId');
if (savedReqId) {
    currentWorkerReqId = savedReqId;
    document.getElementById('worker-status-overlay').classList.remove('hidden');
    document.getElementById('status-message').innerText = "Request Sent";
    pollInterval = setInterval(checkWorkerStatus, 2000);
}

// --- Blocked users ---
function showBlocked(ban) {
    clearInterval(pollInterval);
    localStorage.removeItem('reqId');
    document.getElementById('b-id').textContent = ban.id;
    document.getElementById('b-mac').textContent = ban.mac || "not available";
    document.getElementById('b-ip').textContent = ban.ip || "not available";
    document.getElementById('blocked-overlay').classList.remove('hidden');
}

async function checkBlocked() {
    try {
        const data = await (await fetch(`${API_URL}/me`)).json();
        if (data.blocked) showBlocked(data.ban);
        return data.blocked;
    } catch (e) {
        return false;
    }
}

checkBlocked();
