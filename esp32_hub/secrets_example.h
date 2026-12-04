#ifndef SECRETS_H
#define SECRETS_H

#include <Arduino.h>

static const char* WIFI_SSID     = "wifi_name";
static const char* WIFI_PASSWORD = "********";

static const char* MQTT_BROKER   = "192.168.1.1";
static const uint16_t MQTT_PORT  = 1883;
static const char* MQTT_USER     = "user";
static const char* MQTT_PASS     = "********";

static const char* MQTT_CA_CERT = R"EOF(
-----BEGIN CERTIFICATE-----
...
...
-----END CERTIFICATE-----
)EOF";

#endif