# Operational Runbook & Troubleshooting Log

This document records real infrastructure, networking, and application issues encountered during deployment on Raspberry Pi OS, along with diagnostic commands and resolutions.

---

## 1. Split-Horizon DNS Overwrite (`npm` / `vw` / `cs2` Domains Timing Out)

* **Symptom:** Requests to `https://cs2.[domain].duckdns.org` (and sibling subdomains) hang and time out with *"The API is not healthy"*, despite the local containers running normally.
* **Diagnostic Check:**
  ```bash
  nslookup npm.[domain].duckdns.org
  ```
* **Root Cause:** Standard DuckDNS Linux cronjobs omit the `&ip=` query parameter, causing DuckDNS to auto-detect and overwrite the domain's A-record with the home router's **public WAN IP** instead of the Pi's static **Tailscale IPv4 address** (`100.x.y.x`). Because ports `80`/`443` are closed on the router, traffic drops at the WAN edge.
* **Resolution:** Retrieve the host's static **Tailscale IP** via `tailscale ip -4` and explicity lock the DuckDNS record to the Tailscale IP and disable public-IP cron updates:
  ```bash
  curl "[https://www.duckdns.org/update?domains=[domain]&token=](https://www.duckdns.org/update?domains=[domain]&token=)<TOKEN>&ip=100.x.y.z"
  ```
  Be sure to replace [domain] with your respective DuckDNS domain and paste your DuckDNS token where it says `&token=`.
  Then, flush client DNS cache using `ipconfig /flushdns` (Windows) or `sudo resolvectl flush-caches` (Linux).

## 2. Docker Socket Permission Denied (`unix:///var/run/docker.sock`)

* **Symptom:** Running `docker ps` or `docker logs` as a non-root user fails with `permission denied while trying to connect to the docker API`.
* **Root Cause:** `/var/run/docker.sock` is owned by `root:docker`, and the active Linux user had not yet been added to the `docker` group.
* **Resolution:**
  ```bash
  sudo usermod -aG docker $USER
  newgrp docker
  ```

  ## 3. Reverse Proxy Container Routing (`localhost` vs. External Docker Network)

  * **Symptom:** Nginx Proxy Manager returns 502 Bad Gateway when configured to forward traffic to localhost:5000.
  * **Root Cause:** Inside the NPM container, `localhost` resolves the NPM container's own loopback interface rather than the Raspberry Pi host or sibling containers. Additionally, spinning up a default Compose bridge network risks subnet conflicts with existing VPN/proxy routes.
  * **Resolution:** Attach `cs2-tracker` directly to NPM's existing external bridge network (`npm`) in `docker-compose.yml` and set the NPM Proxy Host target to `http://cs2-tracker:5000`.

  ## 4. Database Path & SQLite Query Debugging (500 `Internal Server Error`)
  * **Symptom:** Visiting / returns a Flask `500 Internal Server Error` after container startup.
  * **Diagnostic Check:**
    ```bash
    docker logs --tail 30 cs2-tracker
    ```
  * **Root Cause:** Container logs surfaced `sqlite3.OperationalError: no such function: COALSECE` (a typo for `COALESCE` in the aggregate SQL query). Fixed in `app.py`, rebuit via `docker compose up -d --build`, and synced back to GitHub.
  * **Volume Persistence Note:** Mount a directory (`./data:/app/data`) rather than a single file (`./cs2_stats.db:/app/cs2_stats.db) so Docker does not auto-create an empty directory if the .db file does not exist on first boot.
