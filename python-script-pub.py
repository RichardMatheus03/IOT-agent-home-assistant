import os
from pathlib import Path

from dotenv import load_dotenv
import paho.mqtt.publish as mqtt

ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

BROKER = "mosquitto"
PORTA = 1883
TOPICO = "casa/energia"
USUARIO = "homeassistant"

senha = os.getenv("MQTT_PASSWORD")
if not senha:
    raise RuntimeError(
        "Variável MQTT_PASSWORD não definida no arquivo .env da raiz "
        f"({ENV_PATH})."
    )

mqtt.single(
    topic=TOPICO,
    payload="Alto consumo de energia",
    hostname=BROKER,
    port=PORTA,
    auth={"username": USUARIO, "password": senha},
)

print(f"Mensagem publicada em {TOPICO}")
