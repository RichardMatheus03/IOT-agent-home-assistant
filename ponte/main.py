import json
import logging
import os
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from fastapi import BackgroundTasks, FastAPI, Response

app = FastAPI()
logger = logging.getLogger("uvicorn.error")

WHATSAPP_SELF_JID = os.getenv("WHATSAPP_SELF_JID", "").strip()
WHATSAPP_COMMAND_PREFIX = os.getenv("WHATSAPP_COMMAND_PREFIX", "")
HERMES_URL = os.getenv("HERMES_URL", "").strip().rstrip("/")
HERMES_API_KEY = os.getenv("HERMES_API_KEY", "").strip()


def perguntar_ao_hermes(pergunta: str) -> str:
    payload = {
        "model": "hermes-agent",
        "messages": [{"role": "user", "content": pergunta}],
        "stream": False,
    }
    requisicao = Request(
        f"{HERMES_URL}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {HERMES_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlopen(requisicao, timeout=90) as resposta:
        dados = json.load(resposta)

    texto = dados["choices"][0]["message"]["content"]
    if not isinstance(texto, str) or not texto.strip():
        raise ValueError("O Hermes retornou uma resposta sem texto.")
    return texto


def processar_comando(pergunta: str) -> None:
    if not HERMES_URL or not HERMES_API_KEY:
        logger.warning("Defina HERMES_URL e HERMES_API_KEY para chamar o Hermes.")
        return

    try:
        resposta = perguntar_ao_hermes(pergunta)
    except HTTPError as erro:
        logger.warning("O Hermes respondeu com HTTP %s.", erro.code)
        erro.close()
    except (OSError, HTTPException):
        logger.warning("Falha na comunicação com o Hermes.")
    except (ValueError, KeyError, IndexError, TypeError):
        logger.warning("O Hermes retornou uma resposta inválida.")
    else:
        logger.info("Resposta do Hermes. %r", resposta)


@app.post("/webhooks/evolution", status_code=204, response_class=Response)
def receber_webhook(evento: dict, tarefas: BackgroundTasks) -> None:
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
    pergunta = texto.removeprefix(WHATSAPP_COMMAND_PREFIX).strip()
    if pergunta:
        tarefas.add_task(processar_comando, pergunta)
