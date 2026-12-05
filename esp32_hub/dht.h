#ifndef DHT_H
#define DHT_H

#include <Arduino.h>
#include <SimpleDHT.h>

class DHT {
  private:
    uint8_t _dataPin;
    SimpleDHT22 _dht;
    float _temperature;
    float _humidity;
    unsigned long _lastReadMs;
    bool _validRead;

    bool updateRead() {
      unsigned long now = millis();
      // Maintain minium 2s interval between reads
      if (now - _lastReadMs < 2000) {
        return _validRead;
      }

      float temp = 0;
      float humi = 0;
      int err = _dht.read2(&temp, &humi, NULL);

      if (err != SimpleDHTErrSuccess) {
        _lastReadMs = now;
        digitalWrite(8, LOW);
        delay(20);
        digitalWrite(8, HIGH);
        return false;
      }

      _temperature = temp;
      _humidity = humi;
      _lastReadMs = now;
      _validRead = true;
      
      digitalWrite(8, LOW);
      delay(20);
      digitalWrite(8, HIGH);
      delay(100);
      digitalWrite(8, LOW);
      delay(20);
      digitalWrite(8, HIGH);


      return true;
    }

  public:
    DHT(uint8_t dataPin):
        _dataPin(dataPin),
        _dht(dataPin),
        _temperature(NAN),
        _humidity(NAN),
        _lastReadMs(0),
        _validRead(false) {}

    void begin() {
      pinMode(8, OUTPUT);
      digitalWrite(8, HIGH);
      _lastReadMs = millis();
      updateRead();
    }

    float getTemperature() {
      if (!updateRead()) {
        return NAN;
      }
      return _temperature;
    }

    float getHumidity() {
      if (!updateRead()) {
        return NAN;
      }
      return _humidity;
    }
};

#endif