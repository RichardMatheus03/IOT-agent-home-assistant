from fastapi import FastAPI, Response

app = FastAPI()


@app.post("/webhooks/evolution", status_code=204, response_class=Response)
def receber_webhook(evento: dict) -> Response:
    print(f"Recebido evento: {evento}")
    return Response(status_code=204)
