#include "dht.h"
#include "wifi_manager.h"
#include "mqtt_manager.h"
#include "ac_remote.h"
#include "secrets.h"

DHT sensor(2); // gpio 2 
WifiManager wifi;
MqttManager mqtt;
ACRemote ac(10);

void setup() {
  Serial.begin(115200);
  sensor.begin();
  ac.begin();
  if (wifi.begin(WIFI_SSID, WIFI_PASSWORD)) {
    Serial.println("WiFi conectado");
  } else {
    Serial.print("impossível conectar Wi-Fi: ");
    Serial.println(wifi.getState());
  }
  if (mqtt.beginTLS(MQTT_BROKER, MQTT_USER, MQTT_PASS, MQTT_PORT, nullptr, MQTT_CA_CERT)) {
    Serial.println("MQTT conectado");
  } else {
    Serial.print("impossível conectar MQTT: ");
    Serial.println(mqtt.getState());
  }
  mqtt.sub("casa/sala/ar");
}

void loop() {
  mqtt.loop();

  static unsigned long lastReportMs = millis();
  static float lastTemp = NAN;
  static float lastHumi = NAN;

  //leitura do dht no intervalo em ms
  if (millis() - lastReportMs >= 5000) {
    lastReportMs = millis();
    
    float temp = sensor.getTemperature();
    float humi = sensor.getHumidity();
    
    if (isnan(temp) || isnan(humi)) {
      Serial.println("Falha ao ler o DHT22");
    } else {
      if (temp != lastTemp) {
        lastTemp = temp;
        mqtt.pub("casa/sala/temperatura", String(temp));
      }
      Serial.print("Temperatura: ");
      Serial.print(temp);
      if (humi != lastHumi) {
        lastHumi = humi;
        mqtt.pub("casa/sala/umidade", String(humi));
      }
      Serial.print(" °C | Umidade: ");
      Serial.print(humi);
      Serial.println(" %");
    }
  }

  String acCmd = mqtt.read("casa/sala/ar");
  if (acCmd.length() > 0) {
    Serial.println("Mensagem recebida: " + acCmd);
    int cmd = acCmd.toInt();
    ac.send(cmd);
  }

}