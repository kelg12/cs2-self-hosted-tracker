import os
import sqlite3
from datetime import datetime
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

# Load config and secrets from environment variables
# Must match the token in gamestate_integration_pi.cfg and your SteamID
GSI_TOKEN = os.environ.get("CS2_GSI_TOKEN", "CHANGE_THIS_SECRET_TOKEN")
MY_STEAM_ID = os.environ.get("MY_STEAM_ID", "XXXXXXXXXXXXXXXXX") 
DB_PATH = "cs2_stats.db"

# Track live match state in memory until the match ends
current_match = {}

# Create the SQLite database file and 'matches' tables on first startup
def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                played_at TEXT,
                map_name TEXT,
                score_ct INTEGER,
                score_t INTEGER,
                kills INTEGER,
                assists INTEGER,
                deaths INTEGER,
                mvps INTEGER,
                score INTEGER
            )
        """)

# Insert a finished match as a new row using parameterized placeholders (?) to prevent SQL injection
def save_match(data):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT INTO matches (played_at, map_name, score_ct, score_t, kills, assists, deaths, mvps, score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            data["map_name"],
            data["score_ct"],
            data["score_t"],
            data["kills"],
            data["assists"],
            data["deaths"],
            data["mvps"],
            data["score"],
        ))

# Receive live JSON telemetry from CS2, validate the token, and log stats when a match finishes
@app.route("/gsi", methods=["POST"])
def gsi_listener():
    payload = request.get_json(silent=True) or {}

    # Reject unauthorized requests from the public internet
    if payload.get("auth", {}).get("token") != GSI_TOKEN:
        return jsonify({"error": "Unauthorized"}), 403

    player = payload.get("player", {})
    map_info = payload.get("map", {})

    # Ignore stats when spectating teammates after dying
    if player.get("steamid") != MY_STEAM_ID:
        return jsonify({"status": "ignored_spectator"}), 200

    match_stats = player.get("match_stats", {})
    phase = map_info.get("phase")

    # Continuously update in-memory stats while a match is active
    if phase in ("live", "warmup", "intermission"):
        current_match.update({
            "map_name": map_info.get("name", "unknown"),
            "score_ct": map_info.get("team_ct", {}).get("score", 0),
            "score_t": map_info.get("team_t", {}).get("score", 0),
            "kills": match_stats.get("kills", 0),
            "assists": match_stats.get("assists", 0),
            "deaths": match_stats.get("deaths", 0),
            "mvps": match_stats.get("mvps", 0),
            "score": match_stats.get("score", 0),
            "saved": False,
        })
    # Write to SQLite once when the match hits 'gameover'
    elif phase == "gameover" and current_match and not current_match.get("saved"):
        current_match["score_ct"] = map_info.get("team_ct", {}).get("score", current_match["score_ct"])
        current_match["score_t"] = map_info.get("team_t", {}).get("score", current_match["score_t"])
        save_match(current_match)
        current_match["saved"] = True

    return jsonify({"status": "ok"}), 200

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>My CS2 Stats</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: system-ui, sans-serif; background: #121417; color: #e6e8eb; max-width: 900px; margin: 40px auto; padding: 0 20px; }
        h1 { color: #de9b35; }
        .cards { display: flex; gap: 16px; margin-bottom: 24px; flex-wrap: wrap; }
        .card { background: #1c2026; padding: 16px 24px; border-radius: 8px; flex: 1; min-width: 140px; }
        .card span { display: block; font-size: 1.8rem; font-weight: bold; color: #fff; }
        table { width: 100%; border-collapse: collapse; background: #1c2026; border-radius: 8px; overflow: hidden; }
        th, td { padding: 12px 16px; text-align: left; border-bottom: 1px solid #2a2f38; }
        th { background: #232830; color: #de9b35; }
    </style>
</head>
<body>
    <h1>Counter-Strike 2 Stats</h1>
    <div class="cards">
        <div class="card">Matches Logged<span>{{ summary.total_matches }}</span></div>
        <div class="card">Overall K/D<span>{{ summary.kd }}</span></div>
        <div class="card">Total Kills<span>{{ summary.kills }}</span></div>
        <div class="card">Total MVPs<span>{{ summary.mvps }}</span></div>
    </div>

    <table>
        <thead>
            <tr><th>Date</th><th>Map</th><th>Score (CT-T)</th><th>K / A / D</th><th>K/D</th><th>MVPs</th></tr>
        </thead>
        <tbody>
            {% for m in matches %}
            <tr>
                <td>{{ m[1] }}</td>
                <td>{{ m[2] }}</td>
                <td>{{ m[3] }} - {{ m[4] }}</td>
                <td>{{ m[5] }} / {{ m[6] }} / {{ m[7] }}</td>
                <td>{{ "%.2f"|format(m[5] / (m[7] if m[7] > 0 else 1)) }}</td>
                <td>{{ m[8] }}</td>
            </tr>
            {% else %}
            <tr><td colspan="6">No matches recorded yet. Finish a CS2 match to populate data!</td></tr>
            {% endfor %}
        </tbody>
    </table>
</body>
</html>
"""

# Query aggregate totals and recent matches from SQLite, then render the web dashboard
@app.route("/")
def dashboard():
    with sqlite3.connect(DB_PATH) as conn:
        matches = conn.execute("SELECT * FROM matches ORDER BY id DESC LIMIT 50").fetchall()
        totals = conn.execute("SELECT COUNT(*), COALESCE(SUM(kills),0), COALESCE(SUM(deaths),0), COALESCE(SUM(mvps),0) FROM MATCHES").fetchone()

    total_matches, total_kills, total_deaths, total_mvps = totals
    kd = round(total_kills / total_deaths, 2) if total_deaths > 0 else float(total_kills)

    return render_template_string(
        HTML_TEMPLATE,
        matches=matches,
        summary={"total_matches": total_matches, "kills": total_kills, "mvps": total_mvps, "kd": kd},
    )

# Initialize the database table and start the Flask web server on all network interfaces
if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000)