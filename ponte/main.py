import json
import logging
import os
from http.client import HTTPException
from threading import Lock
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from fastapi import BackgroundTasks, FastAPI, Response

app = FastAPI()
logger = logging.getLogger("uvicorn.error")
hermes_lock = Lock()

WHATSAPP_SELF_JID = os.getenv("WHATSAPP_SELF_JID", "").strip()
WHATSAPP_COMMAND_PREFIX = os.getenv("WHATSAPP_COMMAND_PREFIX", "")
HERMES_URL = os.getenv("HERMES_URL", "").strip().rstrip("/")
HERMES_API_KEY = os.getenv("HERMES_API_KEY", "").strip()
EVOLUTION_URL = os.getenv("EVOLUTION_URL", "").strip().rstrip("/")
EVOLUTION_API_KEY = os.getenv("EVOLUTION_API_KEY", "").strip()
RESPONSE_BOT_CONTENT = "🤖:"


def perguntar_ao_hermes(pergunta: str, instancia: str) -> str:
    payload = {
        "model": "hermes-agent",
        "input": pergunta,
        "conversation": f"whatsapp:{instancia}:{WHATSAPP_SELF_JID}",
        "store": True,
        "stream": False,
    }
    requisicao = Request(
        f"{HERMES_URL}/v1/responses",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {HERMES_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    # O Hermes precisa salvar um turno antes que o próximo carregue o histórico.
    with hermes_lock, urlopen(requisicao, timeout=90) as resposta:
        dados = json.load(resposta)

    if dados["status"] not in ("completed", "incomplete"):
        raise ValueError("O Hermes não concluiu a solicitação.")

    trechos = []
    for item in dados["output"]:
        if (
            item["type"] != "message"
            or item["role"] != "assistant"
            or item.get("phase") == "commentary"
        ):
            continue
        for conteudo in item["content"]:
            if conteudo["type"] == "output_text":
                trechos.append(conteudo["text"])

    texto = "\n".join(trechos).strip()
    if not texto:
        raise ValueError("O Hermes retornou uma resposta sem texto.")
    return texto


def enviar_resposta_evolution(instancia: str, resposta: str) -> None:
    if not EVOLUTION_URL or not EVOLUTION_API_KEY:
        logger.warning("Defina EVOLUTION_URL e EVOLUTION_API_KEY para enviar a resposta.")
        return
    if not instancia:
        logger.warning("O webhook não informou a instância da Evolution para a resposta.")
        return

    if not WHATSAPP_SELF_JID.endswith("@s.whatsapp.net"):
        logger.warning("WHATSAPP_SELF_JID deve terminar em @s.whatsapp.net.")
        return

    texto = f"{RESPONSE_BOT_CONTENT}\n\n{resposta}"
    if texto.startswith(WHATSAPP_COMMAND_PREFIX):
        logger.warning("RESPONSE_BOT_CONTENT começa com o prefixo dos comandos.")
        return

    payload = {
        "number": WHATSAPP_SELF_JID,
        "text": texto,
        "linkPreview": False,
    }
    try:
        requisicao = Request(
            f"{EVOLUTION_URL}/message/sendText/{quote(instancia, safe='')}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"apikey": EVOLUTION_API_KEY, "Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(requisicao, timeout=15) as resultado:
            logger.info("A Evolution aceitou a resposta para envio. HTTP %s.", resultado.status)
    except HTTPError as erro:
        logger.warning("A Evolution recusou o envio da resposta. HTTP %s.", erro.code)
        erro.close()
    except (OSError, HTTPException, ValueError) as erro:
        logger.warning("Falha ao enviar a resposta pela Evolution. %s.", type(erro).__name__)


def processar_comando(pergunta: str, instancia: str) -> None:
    if not HERMES_URL or not HERMES_API_KEY:
        logger.warning("Defina HERMES_URL e HERMES_API_KEY para chamar o Hermes.")
        return

    try:
        resposta = perguntar_ao_hermes(pergunta, instancia)
    except HTTPError as erro:
        logger.warning("O Hermes respondeu com HTTP %s.", erro.code)
        erro.close()
    except (OSError, HTTPException):
        logger.warning("Falha na comunicação com o Hermes.")
    except (ValueError, KeyError, IndexError, TypeError):
        logger.warning("O Hermes não retornou uma resposta utilizável.")
    else:
        logger.info("Resposta do Hermes. %r", resposta)
        enviar_resposta_evolution(instancia, resposta)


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
    if not pergunta:
        return

    instancia = evento.get("instance")
    if not isinstance(instancia, str):
        instancia = ""
    tarefas.add_task(processar_comando, pergunta, instancia.strip())
