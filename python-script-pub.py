import os
from pathlib import Path

from dotenv import load_dotenv
import paho.mqtt.publish as mqtt

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
CA_PATH = BASE_DIR / "mosquitto" / "certs" / "ca.crt"
load_dotenv(dotenv_path=ENV_PATH)

BROKER = "mqtt.richard.wiki.br"
PORTA = 8883
TOPICO = "casa/energia"
USUARIO = "homeassistant"
senha = os.getenv("MQTT_PASSWORD")


if not senha:
    raise RuntimeError(
        "Variável MQTT_PASSWORD não definida no arquivo .env da raiz "
        f"({ENV_PATH})."
    )

if not CA_PATH.is_file():
    raise RuntimeError(
        f"Certificado CA não encontrado em {CA_PATH}. "
        "Copie o arquivo ca.crt da VPS para esse caminho."
    )

mqtt.single(
    topic=TOPICO,
    payload="Alto consumo de energia",
    hostname=BROKER,
    port=PORTA,
    auth={"username": USUARIO, "password": senha},
    tls={"ca_certs": str(CA_PATH)},
)

print(f"Mensagem publicada em {TOPICO}")
