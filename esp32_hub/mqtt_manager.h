#ifndef MQTT_MANAGER_H
#define MQTT_MANAGER_H

#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>

class MqttManager {
  private:
    WiFiClientSecure _netClient;
    PubSubClient _client;
    const char* _broker;
    uint16_t _port;
    const char* _user;
    const char* _pass;
    String _clientId;
    String _lastTopic;
    String _lastMessage;
    String _subscribedTopic;

    static MqttManager* _instance;

    static void onMessage(char* topic, byte* payload, unsigned int length) {
      if (!_instance) return;

      String msg;
      msg.reserve(length);
      for (unsigned int i = 0; i < length; i++) {
        msg += (char)payload[i];
      }

      _instance->_lastTopic = String(topic);
      _instance->_lastMessage = msg;
    }

    String _resolveClientId(const char* clientId) {
      if (clientId && clientId[0] != '\0') {
        return String(clientId);
      }
      return "esp32_" + String((uint32_t)ESP.getEfuseMac(), HEX);
    }

    bool _connectBroker() {
      if (_broker == nullptr) return false;

      if (_user != nullptr && _user[0] != '\0') {
        return _client.connect(_clientId.c_str(), _user, _pass);
      }
      return _client.connect(_clientId.c_str());
    }

  public:
    MqttManager() :
    _client(_netClient),
    _broker(nullptr),
    _port(1883),
    _user(nullptr),
    _pass(nullptr) {
      _instance = this;
      _client.setCallback(onMessage);
    }

    //Sem autenticação
    bool begin(const char* broker, uint16_t port = 1883, const char* clientId = nullptr) {
      _broker = broker;
      _port = port;
      _user = nullptr;
      _pass = nullptr;
      _clientId = _resolveClientId(clientId);

      _client.setServer(_broker, _port);

      String id = clientId ? String(clientId) : ("esp32_" + String((uint32_t)ESP.getEfuseMac(), HEX));
      return _client.connect(id.c_str());
    }

    //Com autenticação
    bool begin(const char* broker, const char* user, const char* pass,
               uint16_t port = 1883, const char* clientId = nullptr) {
      _broker = broker;
      _port = port;
      _user = user;
      _pass = pass;
      _clientId = _resolveClientId(clientId);

      _client.setServer(_broker, _port);
      return _connectBroker();
    }

    //Com autenticação e TLS
    bool beginTLS(const char* broker, const char* user, const char* pass,
               uint16_t port = 1883, const char* clientId = nullptr,
               const char* caCert = nullptr) {
      _broker = broker;
      _port = port;
      _user = user;
      _pass = pass;
      _clientId = _resolveClientId(clientId);

      if (caCert != nullptr && caCert[0] != '\0') {
        _netClient.setCACert(caCert);
      } else {
        _netClient.setInsecure();
      }

      _client.setServer(_broker, _port);
      return _connectBroker();
    }

    void loop() {
      if (!_client.connected() && _broker != nullptr) {
        _connectBroker();
      }
      _client.loop();
    }

    bool pub(const char* topic, const char* message) {
      return _client.publish(topic, (const uint8_t*)message, strlen(message), true);
    }

    bool pub(const char* topic, const String& message) {
      return _client.publish(topic, message.c_str(), true);
    }

    bool sub(const char* topic) {
      if (!topic || topic[0] == '\0') return false;
      _subscribedTopic = String(topic);
      if (_client.connected()) {
        return _client.subscribe(_subscribedTopic.c_str());
      }
      return false;
    }

    String read(const char* topic) {
      if (_lastTopic == topic && _lastMessage.length() > 0) {
        String msg = _lastMessage;
        _lastMessage = ""; //Esvazia a mensagem quando lida, para evitar que repita a mesma ação no main loop
        return msg;
      }
      return "";
    }
  
    int getState() {
      return _client.state();
    }
};

MqttManager* MqttManager::_instance = nullptr;

#endif