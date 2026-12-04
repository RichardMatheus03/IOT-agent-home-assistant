#ifndef WIFI_MANAGER_H
#define WIFI_MANAGER_H

#include <Arduino.h>
#include <WiFi.h>

class WifiManager {
  private:
    const char* _ssid;
    const char* _password;

  public:
    WifiManager() : _ssid(nullptr), _password(nullptr) {}

    bool begin(const char* ssid, const char* password, unsigned long timeoutMs = 15000) {
      _ssid = ssid;
      _password = password;

      WiFi.mode(WIFI_STA);
      WiFi.begin(_ssid, _password);

      unsigned long start = millis();
      while (WiFi.status() != WL_CONNECTED) {
        if (millis() - start >= timeoutMs) {
          return false;
        }
        delay(250);
      }
      return true;
    }

    bool isConnected() {
      return WiFi.status() == WL_CONNECTED;
    }

    int getState() {
      return WiFi.status();
    }
};

#endif