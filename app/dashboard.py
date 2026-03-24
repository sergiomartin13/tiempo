from flask import Flask, jsonify, render_template_string
from pymongo import MongoClient
from datetime import datetime
import os
import requests
import threading
import time

# Configuración MongoDB desde variables de entorno
mongo_host = os.environ.get("MONGO_HOST", "localhost")
mongo_port = int(os.environ.get("MONGO_PORT", 27017))

client = MongoClient(f"mongodb://{mongo_host}:{mongo_port}/")
db = client["clima"]
coleccion = db["mediciones"]

app = Flask(__name__)

TEMPLATE = """ 
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Dashboard Clima</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>
  body { font-family: Arial, sans-serif; margin: 40px; }
  canvas { max-width: 800px; max-height: 400px; margin-bottom: 50px; }
</style>
</head>
<body>
<h2>Temperatura y viento (últimos 20 registros)</h2>
<canvas id="chart1"></canvas>

<h2>Media diaria de viento (últimos 20 días)</h2>
<canvas id="chart2"></canvas>

<script>
let ctx1 = document.getElementById('chart1').getContext('2d');
let ctx2 = document.getElementById('chart2').getContext('2d');

let chart1 = new Chart(ctx1, {
    type: 'bar',
    data: { labels: [], datasets: [
        { label: 'Viento (km/h)', data: [], backgroundColor: 'rgba(0,123,255,0.5)', yAxisID: 'y2' },
        { label: 'Temperatura (°C)', data: [], borderColor: 'red', type: 'line', fill: false, yAxisID: 'y1' }
    ]},
    options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
            x: { title: { display: true, text: 'Hora' } },
            y1: { type: 'linear', position: 'left', title: { display: true, text: 'Temperatura (°C)' } },
            y2: { type: 'linear', position: 'right', title: { display: true, text: 'Viento (km/h)' }, grid: { drawOnChartArea: false } }
        }
    }
});

let chart2 = new Chart(ctx2, {
    type: 'bar',
    data: { labels: [], datasets: [
        { label: 'Media Viento (km/h)', data: [], backgroundColor: 'rgba(0,123,255,0.5)', yAxisID: 'y' }
    ]},
    options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { x: { title: { display: true, text: 'Día' } }, y: { type: 'linear', position: 'left', title: { display: true, text: 'Viento (km/h)' } } }
    }
});

function cargarDatos() {
    fetch('/data')
    .then(resp => resp.json())
    .then(d => {
        chart1.data.labels = d.data1.map(r => r.fecha);
        chart1.data.datasets[0].data = d.data1.map(r => r.viento);
        chart1.data.datasets[1].data = d.data1.map(r => r.temperatura);
        chart1.update();

        chart2.data.labels = d.data2.map(r => r.dia);
        chart2.data.datasets[0].data = d.data2.map(r => r.media_viento);
        chart2.update();
    });
}

cargarDatos();
setInterval(() => {
    fetch('/data1')
    .then(resp => resp.json())
    .then(d => {
        chart1.data.labels = d.map(r => r.fecha);
        chart1.data.datasets[0].data = d.map(r => r.viento);
        chart1.data.datasets[1].data = d.map(r => r.temperatura);
        chart1.update();
    });
}, 60000);
</script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(TEMPLATE)

@app.route("/data")
def data():
    registros = list(coleccion.find().sort("fecha", -1).limit(20))
    data1 = [{"fecha": r["fecha"].strftime("%H:%M:%S"),
              "temperatura": r.get("temperatura", 0),
              "viento": r.get("viento", 0)} for r in registros]

    pipeline = [
        {"$group": {
            "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$fecha"}},
            "media_viento": {"$avg": "$viento"}
        }},
        {"$sort": {"_id": -1}},
        {"$limit": 20}
    ]
    resultados = list(coleccion.aggregate(pipeline))
    resultados.reverse()
    data2 = [{"dia": r["_id"], "media_viento": r.get("media_viento", 0)} for r in resultados]

    return jsonify({"data1": data1, "data2": data2})

@app.route("/data1")
def data1():
    registros = list(coleccion.find().sort("fecha", -1).limit(20))
    data1 = [{"fecha": r["fecha"].strftime("%H:%M:%S"),
              "temperatura": r.get("temperatura", 0),
              "viento": r.get("viento", 0)} for r in registros]
    return jsonify(data1)

# --- Recolección de datos en segundo plano ---
def recolectar_datos():
    url = "https://api.open-meteo.com/v1/forecast"
    params = {"latitude": 40.4168, "longitude": -3.7038, "current_weather": True}

    while True:
        try:
            print("Consultando API...")
            respuesta = requests.get(url, params=params, timeout=20)
            datos = respuesta.json()
            if "current_weather" in datos:
                registro = {
                    "ciudad": "Madrid",
                    "temperatura": datos["current_weather"]["temperature"],
                    "viento": datos["current_weather"]["windspeed"],
                    "fecha": datetime.utcnow()
                }
                coleccion.insert_one(registro)
                print("Dato guardado:", registro)
            else:
                print("No hay current_weather en la respuesta:", datos)
        except Exception as e:
            print("Error al obtener o guardar datos:", e)
        time.sleep(60)  # cada minuto

if __name__ == "__main__":
    # Lanzar hilo de recolección de datos
    hilo = threading.Thread(target=recolectar_datos, daemon=True)
    hilo.start()
    # Ejecutar Flask
    app.run(host="0.0.0.0", port=5000)
