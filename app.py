import base64
import io
import os
import secrets
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")  # Verplicht voor servers zonder beeldscherm (GitHub/Azure)
import matplotlib.pyplot as plt  # noqa: E402
from dotenv import load_dotenv  # noqa: E402
from flask import Flask, jsonify, redirect, render_template, url_for  # noqa: E402
from pymongo import DESCENDING, MongoClient  # noqa: E402

load_dotenv()

app = Flask(__name__)

# In-memory fallback voor als tests draaien zonder databaseverbinding
_fallback_measurements = []


def get_collection():
    """Geeft de MongoDB-collectie terug als MONGO_URI is ingesteld."""
    mongo_uri = os.getenv("MONGO_URI")
    if not mongo_uri:
        return None
    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=3000)
    db_name = os.getenv("MONGO_DB", "sportschool_iot")
    col_name = os.getenv("MONGO_COLLECTION", "metingen")
    return client[db_name][col_name]


def evaluate_climate(temperature: float, humidity: float) -> str:
    """Bepaalt het binnenklimaat voor sporters.

    >>> evaluate_climate(19.5, 45.0)
    'Optimaal'
    >>> evaluate_climate(26.0, 50.0)
    'Te warm'
    >>> evaluate_climate(20.0, 70.0)
    'Te vochtig'
    """
    if temperature > 24.0:
        return "Te warm"
    if humidity > 65.0:
        return "Te vochtig"
    return "Optimaal"


def generate_sample_reading() -> dict:
    """Genereert een realistische testmeting voor de sportschool."""
    temp = round(18.5 + (secrets.randbelow(55) / 10.0), 1)
    hum = round(42.0 + (secrets.randbelow(260) / 10.0), 1)
    now = datetime.now(timezone.utc).strftime("%H:%M:%S")
    return {
        "tijdstip": now,
        "locatie": "Begane Grond",
        "temperatuur": temp,
        "luchtvochtigheid": hum,
        "status": evaluate_climate(temp, hum),
    }


def fetch_recent_measurements(limit: int = 15) -> list[dict]:
    """Haalt de meest recente metingen op (oudste eerst voor de grafiek)."""
    collection = get_collection()
    if collection is not None:
        docs = list(collection.find({}, {"_id": 0}).sort("_id", DESCENDING).limit(limit))
        docs.reverse()
        return docs

    if not _fallback_measurements:
        for _ in range(6):
            _fallback_measurements.append(generate_sample_reading())
    return _fallback_measurements[-limit:]


def insert_measurement(reading: dict) -> None:
    """Slaat een nieuwe meting op in MongoDB of in de fallback-lijst."""
    collection = get_collection()
    if collection is not None:
        collection.insert_one(reading.copy())
    else:
        _fallback_measurements.append(reading)


def create_chart_base64(times: list[str], values: list[float], title: str,
                        ylabel: str, color: str) -> str:
    """Genereert een Matplotlib lijngrafiek en geeft deze terug als base64-string."""
    fig, ax = plt.subplots(figsize=(6, 3.2))
    ax.plot(times, values, marker="o", linestyle="-", color=color, linewidth=2)
    ax.set_title(title, fontsize=11, fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.grid(True, linestyle="--", alpha=0.5)
    plt.xticks(rotation=35, ha="right", fontsize=8)
    plt.tight_layout()

    buffer = io.BytesIO()
    fig.savefig(buffer, format="png")
    plt.close(fig)
    buffer.seek(0)
    return base64.b64encode(buffer.read()).decode("utf-8")


@app.route("/")
def index():
    """Hoofdpagina van de sportschool met tabel en grafieken."""
    measurements = fetch_recent_measurements(limit=12)
    times = [m["tijdstip"] for m in measurements]
    temps = [m["temperatuur"] for m in measurements]
    hums = [m["luchtvochtigheid"] for m in measurements]

    temp_chart = create_chart_base64(
        times, temps, "Temperatuur Zaal (°C)", "°C", "#e63946"
    )
    hum_chart = create_chart_base64(
        times, hums, "Luchtvochtigheid Zaal (%)", "%", "#1d3557"
    )

    return render_template(
        "index.html",
        measurements=list(reversed(measurements)),
        temp_chart=temp_chart,
        hum_chart=hum_chart,
        db_connected=(get_collection() is not None),
    )


@app.route("/api/charts")
def api_charts():
    """Endpoint waarmee de frontend elke 5 seconden nieuwe grafieken en tabeldata ophaalt."""
    if os.getenv("SIMULATE_LIVE", "false").lower() == "true":
        insert_measurement(generate_sample_reading())

    measurements = fetch_recent_measurements(limit=12)
    times = [m["tijdstip"] for m in measurements]
    temps = [m["temperatuur"] for m in measurements]
    hums = [m["luchtvochtigheid"] for m in measurements]

    return jsonify({
        "measurements": list(reversed(measurements)),
        "temp_chart": create_chart_base64(
            times, temps, "Temperatuur Zaal (°C)", "°C", "#e63946"
        ),
        "hum_chart": create_chart_base64(
            times, hums, "Luchtvochtigheid Zaal (%)", "%", "#1d3557"
        ),
    })


@app.route("/simulate", methods=["POST"])
def simulate():
    """Voegt handmatig een testmeting toe aan de database."""
    insert_measurement(generate_sample_reading())
    return redirect(url_for("index"))


if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    app.run(host=host, port=port, debug=False)
