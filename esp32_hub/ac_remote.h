#ifndef AC_REMOTE_H
#define AC_REMOTE_H

#include <Arduino.h>
#include <IRremoteESP8266.h>
#include <IRsend.h>
#include <ir_Mirage.h>

class ACRemote {
  private:
    IRMirageAc _ac;
    uint8_t _lastTemp = 22; // Mantém a última temperatura configurada

  public:
    explicit ACRemote(uint16_t irPin) : _ac(irPin) {}

    void begin() {
      _ac.begin();
      _ac.setModel(mirage_ac_remote_model_t::KKG29AC1); //compativel com Philco
      _ac.setTemp(_lastTemp);
      _ac.setFan(0); //Auto
      _ac.off();
    }

    void send(int value) {
      if (value == 0) { //Desliga
        _ac.off();
        _ac.send();
      } else if (value == 1) { //liga no ultimo estado
        _ac.on();
        _ac.setTemp(_lastTemp);
        _ac.send();
      } else if (value >= 16 && value <= 32) { //liga e/ou define temperatura
        _lastTemp = static_cast<uint8_t>(value);
        _ac.on();
        _ac.setTemp(_lastTemp);
        _ac.send();
      } else {
        return;
      }
    }

    uint8_t getLastTemp() const {
      return _lastTemp;
    }
};

#endif