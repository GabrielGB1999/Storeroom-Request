# 🛠️ Storeroom Request Manager

A lightweight, containerized web application designed to streamline the process of requesting tools in a workshop or storeroom environment. This app replaces paper tickets and shouting with a real-time digital queue system.

## ✨ Features

*   **Worker Interface**:
    *   Simple form to input Name, Course, Supervisor, and a list of Tools.
    *   **Real-time Status Updates**: Notify the worker immediately when their order is ready ("Come and take your order") or fulfilled.
    *   Mobile-friendly Material Design.
*   **Storekeeper Dashboard**:
    *   Password-protected access.
    *   View all active requests in a card layout.
    *   **Actions**: "Call Worker" (triggers alert on worker's screen) and "Clear Request" (removes from list).
*   **Architecture**:
    *   **App**: One Python Flask service (waitress) that serves both the HTML/CSS/JS page and the API.
    *   **Deployment**: Fully containerized with Docker Compose.

## 🚀 Prerequisites

*   Docker
*   Docker Compose
*   A server or computer reachable on your network (e.g., `192.168.1.100`).

## ⚙️ Configuration

### 1. Set the passwords
Copy `.env.example` to `.env` (next to `docker-compose.yml`) and set two **different** passwords:
```
STOREKEEPER_PASSWORD=choose-a-strong-password
ADMIN_PASSWORD=choose-another-one
```
The server checks them on every action. The storekeeper can block users; only the admin can unblock them. The app will not start without both.

### 2. Open the port (If running on a Linux Server)
The app uses one port: **6868** (page and API together).

**For Ubuntu (UFW):**
```bash
sudo ufw allow 6868/tcp
sudo ufw reload
```

**For CentOS/RHEL (Firewalld):**
```bash
sudo firewall-cmd --zone=public --add-port=6868/tcp --permanent
sudo firewall-cmd --reload
```

## 📦 How to Run

1.  Clone this repository:
    ```bash
    git clone https://github.com/GabrielGB1999/Storeroom-Request.git
    ```
2.  Create the `.env` file (see above), then build and start:
    ```bash
    docker compose up --build -d
    ```
3.  Check the status with `docker ps`. You should see `storeroom` running (it listens on port 6868 of the server; the container uses host networking, so Linux is required).

Open requests are saved in the `storeroom_data` Docker volume and survive restarts.

## 📖 Usage Guide

### For Workers (Requesting Tools)
1.  Connect your phone or laptop to the same Wi-Fi network as the server.
2.  Open a browser and go to: `http://<SERVER_IP>:6868`
3.  Fill in your details, add tools to the list, and click **Send Request**.
4.  Wait on the screen. The status updates automatically to **"YOUR ORDER IS READY"** when the storekeeper calls you. If you reload the page, it picks up where it left off.

### For Storekeepers (Managing Requests)
1.  Open `http://<SERVER_IP>:6868` and click **"StoreKeeper"**.
2.  Log in with the password from your `.env` file.
3.  When a request arrives, gather the tools, click **"Call Worker"**, and click **"Clear"** when they pick them up.

## 🚫 Anti-prank blocking

*   Every request records the student's **IP**, their **MAC address** and a **browser cookie ID** (set when they send the request).
*   The storekeeper presses **Block** on a prank request. It is saved forever (request, IP, MAC, cookie ID, times) under a block ID such as `B0001`, and removed from the queue.
*   The blocked student sees a "You are blocked" screen with the block ID, MAC and IP. They are blocked if their **cookie or MAC** matches. The IP is recorded for identification but is not used to block, because DHCP reuses addresses.
*   Administration opens `http://<SERVER_IP>:6868/admin.html`, logs in with `ADMIN_PASSWORD`, finds the block ID the student gives them, reads what was requested, and presses **Unblock**. Unblocked records stay in the list as history.
*   Blocks live in the `storeroom_data` Docker volume. `docker compose down -v` deletes them.

**Limits (a MAC address cannot be read reliably by a web server):**
*   The MAC is found only for IPv4 devices on the **same network segment** as the server. Devices behind a router get no MAC ("not available"), and the cookie is the only identifier.
*   Behind a Wi-Fi router in NAT mode, every phone shows the router's IP and MAC. Once a MAC has been seen with 3 different browser cookies it counts as shared and never blocks anyone, so one prank does not block the whole class. A student who clears cookies 3 times also escapes the MAC match.
*   After 10 wrong passwords in 10 minutes, an IP gets "429 Too Many Requests" for storekeeper/admin actions until the 10 minutes pass. A browser that has logged in correctly once is remembered (a cookie) and is never locked out, even behind a NAT router where students share its IP. **Log in once on each storekeeper and admin device** when you set the app up. Clearing that browser's cookies makes it a new device again.
*   A student can clear cookies, turn on a private/random Wi-Fi address, or change MAC. Blocking is a deterrent plus a record, not a lock.
*   MAC and IP are personal data. Tell students that devices are recorded.

## 🧪 Tests
```bash
cd backend && pip install -r requirements-dev.txt && pytest
```

## 🔧 Troubleshooting

**"Connection Refused" on other devices:**
*   Check your firewall settings (port 6868).
*   Type `http://` explicitly in the address bar; the app does not use SSL by default.

**Compose says "Set STOREKEEPER_PASSWORD":**
*   Create the `.env` file described above.

## 📝 License
GNU V 3.0
*Do not delete "Created by Gabrie1999" in backend/static/index.html file. Add your name in the "Deployed by" section in backend/static/index.html 
 
