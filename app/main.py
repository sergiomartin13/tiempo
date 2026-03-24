import requests
from pymongo import MongoClient
from datetime import datetime
import time
import os

# Configuración MongoDB desde variables de entorno
mongo_host = os.environ.get("MONGO_HOST", "localhost")
mongo_port = int(os.environ.get("MONGO_PORT", 27017))

client = MongoClient(f"mongodb://{mongo_host}:{mongo_port}/")
db = client["clima"]
coleccion = db["mediciones"]

def obtener_datos():
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": 40.4168,  # Madrid
        "longitude": -3.7038,
        "current_weather": True
    }

    try:
        respuesta = requests.get(url, params=params, timeout=10)
        datos = respuesta.json()

        registro = {
            "ciudad": "Madrid",
            "temperatura": datos["current_weather"]["temperature"],
            "viento": datos["current_weather"]["windspeed"],
            "fecha": datetime.utcnow()
        }

        coleccion.insert_one(registro)
        print("Dato guardado:", registro)

    except Exception as e:
        print("Error al obtener o guardar datos:", e)

if __name__ == "__main__":
    while True:
        obtener_datos()
        time.sleep(60)  # espera 1 minuto
