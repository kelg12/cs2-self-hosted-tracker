# Zero-Trust CS2 Telemetry & Analytics Pipeline

A containerized, self-hosted telemetry ingestion server and web dashboard running on a Raspberry Pi. It ingests real-time match data from **Counter-Strike 2 (Game State Integration)** over HTTPS webhooks, persists match history in **SQLite**, and restricts access exclusively to authenticated devices on a private **Tailscale** mesh VPN.

![CS2 Telemetry Dashboard Preview](docs/dashboard-populated.PNG)

---

## Architecture & Network Topology

Rather than exposing home network ports (`80`/`443`) to the public internet, the stack routes all traffic over an encrypted WireGuard mesh VPN (**TailScale**) into **Nginx Proxy Manager**, which terminates TLS and forwards internal traffic over a shared Docker bridge network.

```mermaid
flowchart LR
    CS2[CS2 Client<br/>Gaming PC] -->|HTTPS POST /gsi<br/>via Tailscale VPN| NPM[Nginx Proxy Manager<br/>TLS Termination]
    User[Admin / Mobile<br/>Browser] -->|HTTPS GET /<br/>via Tailscale VPN| NPM
    NPM -->|Internal Docker Bridge<br/>http://cs2-tracker:5000| Flask[Python Flask Container<br/>Raspberry Pi]
    Flask -->|Parameterized SQL| DB[(SQLite Volume<br/>./data/cs2_stats.db)]
    DuckDNS[DuckDNS<br/>DNS-01 Challenge] -.->|Wildcard Let's Encrypt Cert| NPM
```

---

## Security & Infrastructure Highlights

* **Zero-Trust Network Isolation:** Hosted behind a private Tailscale tailnet with **zero open ports** on the edge router. DNS records point explicitly to the host's static Tailscale IPv4 address (`100.x.y.z`) rather than a public WAN IP.
* **Automated Wildcard TLS (DNS-01):** Provisions and renews Let's Encrypt wildcard certificates (`*.domain.duckdns.org`) via DuckDNS API DNS-01 challenges in Nginx Proxy Manager—requiring no public HTTP reachability.
* **Webhook Authentication & Data Filtering:** Validates a shared secret token on every incoming `POST /gsi` payload (`403 Forbidden` on mismatch) and filters telemetry by `SteamID64` to prevent unauthorized injection or spectator-mode stat pollution.
* **Container Isolation & Persistence:** Runs as a lightweight `python:3.12-slim` container attached to an external reverse-proxy Docker bridge network (eliminating host port exposure and subnet collisions), with SQLite data persisted via host volume mounts.
* **SQL Injection Prevention:** Uses parameterized SQLite queries (`?` placeholders) for all database writes.

---

## Tech Stack
* **Application:** Python 3.12, Flask, Jinja2, HTML5, CSS3
* **Database:** SQLite3
* **Containerization & OS:** Docker, Docker Compose, Raspberry Pi OS (Debian Linux)
* **Networking & Security:** Tailscale (WireGuard), Nginx Proxy Manager, DuckDNS, Let's Encrypt

---

## Repository Structure

```text
├── app.py                                  # Flask GSI webhook receiver, match state tracker, and dashboard
├── Dockerfile                              # Lightweight python:3.12-slim container build
├── docker-compose.yml                      # Container orchestration attached to external proxy network
├── requirements.txt                        # Python dependencies
├── .env.example                            # Template for GSI token, SteamID64, and DB path
├── gamestate_integration_pi.example.cfg    # Sanitized CS2 Game State Integration config
├── .gitignore                              # Excludes .env, SQLite databases, and live secrets
├── LICENSE                                 # MIT open-source license
├── README.md                               # Architecture overview and deployment guide
├── docs/
│   └── TROUBLESHOOTING.md                  # Operational runbook and deployment debugging log
    └── SECURITY.md                         # Zero-trust threat model and vulnerability reporting policy
```

---

## Deployment Guide

### 1. Configure Environment & Start Container
Clone the repository on your Linux host and create a `.env` file from the template:
```bash
git clone [https://github.com/kelg12/cs2-self-hosted-tracker.git](https://github.com/kelg12/cs2-self-hosted-tracker.git)
cd cs2-self-hosted-tracker
cp .env.example .env
nano .env
```
Build and start the container in detached mode:
```bash
docker compose up -d --build
```

### 2. Reverse Proxy & Private DNS Setup
1. **DuckDNS:** Point your subdomain's A-record explicitly to your host's static Tailscale IP (`&ip=100.x.y.z`). Avoid running standard public-IP DDNS cronjobs, which will overwrite the private VPN IP with your router's WAN address.
2. **Nginx Proxy Manager:**
   * Create a **Proxy Host** forwarding `cs2.<your-domain>.duckdns.org` to `http://cs2-tracker:5000` over the shared Docker bridge network.
   * Under **SSL**, attach your `*.<your-domain>.duckdns.org` Let's Encrypt certificate (issued via DNS-01 challenge) and enable **Force SSL**.
  
### 3. CS2 Client Configuration
Copy `gamestate_integration_pi.example.cfg` into your CS2 `cfg` directory as `gamestate_integration_pi.cfg`:
```text
Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\cfg\
```
Update the `uri` endpoint and `token` to match your `.env` configuration.

---

## Engineering & Troubleshooting Notes
* **Split-Horizon / Tailnet DNS Hygiene:** Standard DDNS update scripts auto-detect and publish a host's public WAN IP. Locking DuckDNS updates with an explicit `&ip=<TAILSCALE_IP>` parameter ensures internal services resolve strictly over the encrypted mesh network while still passing public DNS-01 certificate validation.
* **External Docker Bridge Networking:** Attaching the application container directly to the reverse proxy's external Docker network (`npm`) allows container-to-container DNS resolution (`http://cs2-tracker:5000`) without binding port `5000` on the host interface or creating overlapping bridge subnets.
