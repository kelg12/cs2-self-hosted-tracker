# Security Policy & Architecture Controls

## Threat Model & Architectural Defenses

This project is designed for self-hosted deployment on a Raspberry Pi using a **zero-trust network posture** rather than perimeter port forwarding:

* **Zero Exposed Edge Ports:** No ports (`80`, `443`, or `5000`) are forwarded on the host router. All ingress occurs exclusively over an encrypted **Tailscale** (WireGuard) mesh VPN.
* **DNS-01 TLS Validation:** Wildcard Let's Encrypt SSL/TLS certificates (`*.domain.duckdns.org`) are provisioned and renewed via **DuckDNS DNS-01 challenges** in Nginx Proxy Manager, avoiding public HTTP-01 challenge exposure.
* **Container & Network Isolation:** The Flask application runs inside a non-privileged `python:3.12-slim` container attached solely to an internal reverse-proxy Docker bridge network (`npm`), avoiding host port bindings (`0.0.0.0:5000`).
* **Webhook Authentication:** Incoming `POST /gsi` telemetry payloads must include a matching secret token (`CS2_GSI_TOKEN`) configured via environment variables, returning `403 Forbidden` on invalid or missing tokens.
* **Source Identity Filtering:** Payloads are validated against a specific `SteamID64` (`MY_STEAM_ID`) so spectated teammate events cannot inject or corrupt match records.
* **SQL Injection Mitigation:** All SQLite read/write operations use parameterized queries (`?` placeholders) rather than string interpolation.
* **Secrets Management:** Live `.env` files, SQLite databases (`*.db`), and live CS2 `.cfg` files containing tokens are excluded from version control via `.gitignore`.

---

## Supported Versions

|     Version     | Supported |
| --------------- | --------- |
| `main` (latest) |    Yes    |

---

## Reporting a Vulnerability

If you discover a security flaw in the application code, Docker configuration, or webhook validation logic, **please do not open a public GitHub issue**.

Instead, report it privately using **GitHub Private Vulnerability Reporting**:
1. Navigate to this repository's **Security** tab.
2. Click **Report a vulnerability** to open a private draft advisory.
3. Include a description of the issue, affected file(s), and reproduction steps.

Reports are reviewed and acknowledged within 5 business days, and a fix will be coordinated prior to public disclosure.
