
import os
import json
import ssl
import paho.mqtt.client as mqtt
from dotenv import load_dotenv
from supabase import create_client

# Cargar las credenciales del archivo .env
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

MQTT_BROKER = os.getenv("MQTT_BROKER")
MQTT_PORT = int(os.getenv("MQTT_PORT", "8883"))
MQTT_USERNAME = os.getenv("MQTT_USERNAME")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD")
MQTT_TOPIC = os.getenv("MQTT_TOPIC")

# Verificar configuracion
variables = [
    SUPABASE_URL, SUPABASE_KEY, MQTT_BROKER,
    MQTT_USERNAME, MQTT_PASSWORD, MQTT_TOPIC
]

if not all(variables):
    raise ValueError("Faltan datos de configuracion en el archivo .env")

# Conexion con Supabase
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# Configurar cliente MQTT
cliente = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2
)

cliente.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)

# Configurar certificado TLS
cliente.tls_set(
    ca_certs="emqxsl-ca.crt",
    cert_reqs=ssl.CERT_REQUIRED,
    tls_version=ssl.PROTOCOL_TLS_CLIENT
)

def al_conectar(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Conexion con EMQX establecida correctamente.")
        client.subscribe(MQTT_TOPIC)
        print("Suscrito al topico:", MQTT_TOPIC)
    else:
        print("Error de conexion MQTT:", reason_code)

def al_recibir(client, userdata, mensaje):
    try:
        datos = json.loads(mensaje.payload.decode("utf-8"))

        campos = [
            "fecha", "hora", "temperatura", "humedad",
            "tvoc", "eco2", "aqi",
            "sht31_valido", "ens160_valido"
        ]

        registro = {campo: datos[campo] for campo in campos}

        respuesta = (
            supabase.table("mediciones_aire")
            .insert(registro)
            .execute()
        )

        print("\nMedicion guardada correctamente en Supabase.")
        print("ID del registro:", respuesta.data[0]["id"])
        print("Fecha:", registro["fecha"])
        print("Hora:", registro["hora"])
        print("TVOC:", registro["tvoc"])
        print("eCO2:", registro["eco2"])

    except Exception as error:
        print("\nError al procesar o guardar el mensaje:")
        print(error)

cliente.on_connect = al_conectar
cliente.on_message = al_recibir

print("Iniciando receptor MQTT-Supabase...")

cliente.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
cliente.loop_forever()
