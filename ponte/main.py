import logging
import os

from fastapi import FastAPI, Response

app = FastAPI()
logger = logging.getLogger("uvicorn.error")

WHATSAPP_SELF_JID = os.getenv("WHATSAPP_SELF_JID", "").strip()
WHATSAPP_COMMAND_PREFIX = os.getenv("WHATSAPP_COMMAND_PREFIX", "")


@app.post("/webhooks/evolution", status_code=204, response_class=Response)
def receber_webhook(evento: dict) -> None:
    if evento.get("event") != "messages.upsert":
        return
    if not WHATSAPP_SELF_JID or not WHATSAPP_COMMAND_PREFIX:
        return

    dados = evento.get("data") or {}
    chave = dados.get("key") or {}
    if chave.get("fromMe") is not True:
        return

    # A Evolution pode informar o JID da conversa no campo alternativo.
    if WHATSAPP_SELF_JID not in (chave.get("remoteJid"), chave.get("remoteJidAlt")):
        return

    # Mensagens de texto podem vir no formato simples ou estendido.
    mensagem = dados.get("message") or {}
    texto_estendido = mensagem.get("extendedTextMessage") or {}
    texto = mensagem.get("conversation") or texto_estendido.get("text")
    if not isinstance(texto, str) or not texto.startswith(WHATSAPP_COMMAND_PREFIX):
        return

    # Registre apenas o texto para preservar os demais campos do webhook.
    logger.info("Comando do WhatsApp aceito pela ponte. %r", texto)
