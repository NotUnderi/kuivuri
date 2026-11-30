#pragma once

#include <Arduino.h>

class Sim7600 {
public:
    explicit Sim7600(HardwareSerial &serial) : port(serial) {}

    bool open(const __FlashStringHelper *apn, const __FlashStringHelper *ca,
              const __FlashStringHelper *url);
    bool close();
    uint32_t unixTime();
    int post(const char *form);

private:
    HardwareSerial &port;
    char line[96];
    bool timedOut = false;

    bool readLine(uint32_t started, uint32_t timeout);
    bool waitFor(PGM_P expected, uint32_t timeout, bool prefix = false);
    void writeCommand(const __FlashStringHelper *command);
    bool command(const __FlashStringHelper *text, uint32_t timeout = 2000);
    bool registered();
};
