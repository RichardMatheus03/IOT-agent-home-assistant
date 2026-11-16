# IOT-agent-home-assistant

Home Assistant, Mosquitto e Caddy em contêineres, para a atividade de IoT.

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

5. Gere a CA própria e o certificado TLS do Mosquitto para `mqtt.richard.wiki.br` (validade de 10 anos; os arquivos em `mosquitto/certs/` são ignorados pelo Git):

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
- **TLS**: habilitado, validando contra o certificado público `mosquitto/certs/ca.crt` (copiado da VPS).
- **Autenticação**: usuário `homeassistant` (ou outro criado no `passwd`) e senha correspondente.
