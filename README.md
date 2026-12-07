# IOT-agent-home-assistant

Home Assistant, Mosquitto, Caddy e um receptor de webhooks da Evolution em contêineres para a atividade de IoT.

## Preparação na VPS

1. Aponte os registros DNS (`home.richard.wiki.br` e `mqtt.richard.wiki.br`, além dos demais domínios configurados no `Caddyfile`) para o IP público da VPS. Ajuste ou remova qualquer registro `AAAA` que não corresponda ao IPv6 da VPS.
2. Confira o `Caddyfile` para os domínios desejados. Libere as portas TCP `80` e `443` (Caddy) e TCP `8883` (MQTTS com TLS do Mosquitto) no provedor (ex.: NSG/Security Group) e no firewall da VPS.
3. Confira se a rede `172.28.50.0/24` definida no Compose não conflita com outras redes da VPS.
4. No diretório do projeto, crie o usuário MQTT e sua senha interativamente:

   ```bash
   docker run --rm -it \
     -v "$PWD/mosquitto/config:/mosquitto/config" \
     --entrypoint mosquitto_passwd \
     eclipse-mosquitto:2 \
     -c /mosquitto/config/passwd homeassistant
   chmod 644 mosquitto/config/passwd
   ```

   O arquivo contém hashes de senha e não deve ser versionado. O parâmetro `-c` sobrescreve um arquivo existente; para adicionar outro usuário depois, omita-o e reinicie o Mosquitto.

5. Para uma nova instalação, gere uma CA e um certificado TLS para `mqtt.richard.wiki.br`. Os certificados têm validade de 10 anos.

   ```bash
   mkdir -p mosquitto/certs

   openssl req -x509 -new -nodes -newkey rsa:2048 -sha256 -days 3650 \
     -keyout mosquitto/certs/ca.key \
     -out mosquitto/certs/ca.crt \
     -subj "/CN=MQTT-IoT-CA" \
     -addext "basicConstraints=critical,CA:TRUE" \
     -addext "keyUsage=critical,keyCertSign,cRLSign"

   openssl req -new -nodes -newkey rsa:2048 \
     -keyout mosquitto/certs/server.key \
     -out mosquitto/certs/server.csr \
     -subj "/CN=mqtt.richard.wiki.br"

   openssl x509 -req -in mosquitto/certs/server.csr \
     -CA mosquitto/certs/ca.crt \
     -CAkey mosquitto/certs/ca.key \
     -CAcreateserial \
     -out mosquitto/certs/server.crt \
     -days 3650 -sha256 \
     -extfile <(printf "basicConstraints=CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:mqtt.richard.wiki.br")

   rm -f mosquitto/certs/server.csr mosquitto/certs/ca.srl
   chmod 644 mosquitto/certs/ca.crt mosquitto/certs/server.crt
   sudo chown 1883:1883 mosquitto/certs/server.key
   chmod 600 mosquitto/certs/server.key
   ```

   O UID/GID `1883` corresponde ao usuário `mosquitto` dentro do contêiner `eclipse-mosquitto:2`. Nunca compartilhe `ca.key` ou `server.key`; apenas o certificado público `ca.crt` deve ser copiado para os clientes externos (script Python ou ESP32).

6. Inicie os serviços:

   ```bash
   docker compose up -d
   docker compose logs -f caddy mosquitto
   ```

O Caddy obtém e renova os certificados HTTPS automaticamente. Seus dados e os dados do Home Assistant e Mosquitto são mantidos em volumes Docker. A interface HTTP do Home Assistant fica acessível apenas na própria VPS pela porta `8123`; o Mosquitto expõe externamente apenas a porta `8883` com TLS (`MQTTS`), mantendo a porta `1883` restrita à rede interna do Compose.

## Configurar o Home Assistant

Para o acesso inicial, abra um túnel a partir do seu computador:

```bash
ssh -L 8123:127.0.0.1:8123 usuario@IP_DA_VPS
```

Mantenha o túnel aberto, acesse `http://localhost:8123` e conclua a configuração inicial. Em **Configurações → Sistema → Rede**, na seção do servidor HTTP, ative **Confiar em X-Forwarded-For** e adicione `172.28.50.0/24` aos **Proxies confiáveis**. Salve e confirme as configurações após o reinício. Essa faixa concede confiança aos contêineres conectados à rede do projeto. Se ela mudar no Compose, atualize-a também no Home Assistant.

Depois, acesse o domínio configurado usando HTTPS. Use uma senha forte e ative a autenticação em duas etapas no Home Assistant.

Em **Configurações → Dispositivos e serviços**, adicione a integração MQTT com estes dados:

| Campo | Valor |
| --- | --- |
| Broker | `mosquitto` |
| Porta | `1883` |
| Usuário | `homeassistant` |
| Senha | A senha criada acima |

O nome `mosquitto` é resolvido pela rede do Compose. Para acompanhar a atividade, use a opção de escutar o tópico `casa/energia` na integração MQTT.

## Conexão de clientes externos via MQTTS (porta `8883`)

- **Host**: `mqtt.richard.wiki.br`
- **Porta**: `8883`
- **TLS**: valide com o certificado público `mosquitto/certs/ca.crt`. O repositório inclui a CA da VPS atual.
- **Autenticação**: usuário `homeassistant` (ou outro criado no `passwd`) e senha correspondente.

## Receber webhooks da Evolution API

Na VPS, defina `WHATSAPP_SELF_JID` com seu JID completo e `WHATSAPP_COMMAND_PREFIX` com o prefixo desejado no arquivo `.env`. Use o `.env.example` como referência. Na pasta do projeto, suba o serviço `ponte` e acompanhe os acessos.

```bash
docker compose up -d --build ponte
docker compose logs -f ponte
```

O Compose publica a porta TCP `1628` na VPS. Com a Evolution em outra rede Docker da mesma VPS, cadastre `http://10.0.0.4:1628/webhooks/evolution` na instância conectada ao WhatsApp. Em outra instalação, use um endereço da VPS acessível pelo contêiner da Evolution.

No Evolution Manager, ative o webhook da instância, selecione `MESSAGES_UPSERT` e deixe **Webhook by Events** e **Base64** desativados.

A ponte considera uma mensagem um comando quando o evento é `messages.upsert`, `fromMe` é `true`, o JID da conversa corresponde ao seu e o texto começa com o prefixo configurado. Se o JID ou o prefixo estiver vazio, a ponte ignora os eventos. O HTTP `204` confirma a entrega ao webhook, inclusive quando o evento é ignorado. Quando a mensagem passa pelo filtro, o log exibe `Comando do WhatsApp aceito pela ponte.` seguido do texto recebido.

Para encaminhar os comandos ao Hermes, configure `HERMES_URL` no `.env` com o endereço base da API acessível à ponte, como `http://IP_PRIVADO_DA_VPS_DO_HERMES:8642`. Use em `HERMES_API_KEY` a mesma chave configurada no servidor do Hermes. A ponte envia o texto após o prefixo em segundo plano para `/v1/responses`. Ela gera o nome da conversa a partir da instância da Evolution e de `WHATSAPP_SELF_JID`. O Hermes recupera o contexto pelo nome e o compacta conforme a conversa cresce. Acompanhe a resposta ou eventuais falhas com `docker compose logs -f ponte`. [Conversas nomeadas no Hermes](https://github.com/NousResearch/hermes-agent/blob/v0.23.6/website/docs/user-guide/features/api-server.md#named-conversations)

Para devolver a resposta ao WhatsApp, preencha `EVOLUTION_URL` com o endereço base da Evolution acessível ao contêiner da ponte e `EVOLUTION_API_KEY` com a chave que autoriza o envio. A ponte usa a instância informada no webhook e passa o JID completo de `WHATSAPP_SELF_JID` no campo `number` de `POST /message/sendText/{instance}`. O cabeçalho `🤖:` aparece acima da resposta do Hermes, definido na constante `RESPONSE_BOT_CONTENT` em `ponte/main.py` (evite usar um `WHATSAPP_COMMAND_PREFIX` que comece com esse prefixo para não reinterpretar a própria resposta como comando). [Referência do endpoint Send Text](https://skmtc.dev/evolution-foundation/apis/evolution-api-3/docs/message/sendText/%3Ainstance/post)
