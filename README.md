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

### 1. Set the Storekeeper password
Copy `.env.example` to `.env` (next to `docker-compose.yml`) and set your password:
```
STOREKEEPER_PASSWORD=choose-a-strong-password
```
The password is checked by the server on every storekeeper action. The app will not start without it.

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
3.  Check the status with `docker ps`. You should see `storeroom` on port 6868.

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
 
