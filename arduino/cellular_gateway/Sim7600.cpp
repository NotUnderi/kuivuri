#include "Sim7600.h"

namespace {

int digits(const char *text) {
    if (text[0] < '0' || text[0] > '9' || text[1] < '0' || text[1] > '9') {
        return -1;
    }
    return (text[0] - '0') * 10 + text[1] - '0';
}

uint32_t parse_clock(const char *clock) {
    // SIM7600 reports local time and an offset in 15-minute increments.
    if (!clock || strlen(clock) != 22 || clock[0] != '"' || clock[21] != '"' ||
        clock[3] != '/' || clock[6] != '/' || clock[9] != ',' ||
        clock[12] != ':' || clock[15] != ':' || (clock[18] != '+' && clock[18] != '-')) {
        return 0;
    }
    const int year = digits(clock + 1);
    const int month = digits(clock + 4);
    const int day = digits(clock + 7);
    const int hour = digits(clock + 10);
    const int minute = digits(clock + 13);
    const int second = digits(clock + 16);
    const int zone = digits(clock + 19);
    if (year < 24 || month < 1 || month > 12 || day < 1 ||
        hour < 0 || hour > 23 || minute < 0 || minute > 59 || second < 0 || second > 59 ||
        zone < 0 || zone > (clock[18] == '+' ? 48 : 47)) {
        return 0;
    }

    const uint8_t monthDays[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    const bool leap = year % 4 == 0;  // 2000 through 2099.
    if (day > monthDays[month - 1] + (leap && month == 2)) {
        return 0;
    }
    uint32_t days = year * 365UL + (year + 3) / 4 + day - 1;
    for (int m = 1; m < month; ++m) {
        days += monthDays[m - 1] + (leap && m == 2);
    }
    const uint32_t local = 946684800UL + days * 86400UL + hour * 3600UL + minute * 60UL + second;
    const uint32_t offset = zone * 900UL;
    return clock[18] == '+' ? local - offset : local + offset;
}

}

bool Sim7600::readLine(uint32_t started, uint32_t timeout) {
    size_t size = 0;
    bool overflow = false;
    while (millis() - started < timeout) {
        const int input = port.read();
        if (input == '\n') {
            if (size && !overflow) {
                line[size] = '\0';
                return true;
            }
            size = 0;
            overflow = false;
        } else if (input >= 0 && input != '\r') {
            if (size + 1 < sizeof(line)) {
                line[size++] = input;
            } else {
                overflow = true;
            }
        }
    }
    return false;
}

bool Sim7600::waitFor(PGM_P expected, uint32_t timeout, bool prefix) {
    timedOut = false;
    const uint32_t started = millis();
    const size_t length = strlen_P(expected);
    while (readLine(started, timeout)) {
        if ((prefix ? strncmp_P(line, expected, length) : strcmp_P(line, expected)) == 0) {
            return true;
        }
        if (strcmp_P(line, PSTR("ERROR")) == 0 || strncmp_P(line, PSTR("+CME ERROR:"), 11) == 0) {
            return false;
        }
    }
    timedOut = true;
    return false;
}

void Sim7600::writeCommand(const __FlashStringHelper *text) {
    port.print(text);
    port.write('\r');
}

bool Sim7600::command(const __FlashStringHelper *text, uint32_t timeout) {
    writeCommand(text);
    return waitFor(PSTR("OK"), timeout);
}

bool Sim7600::registered() {
    writeCommand(F("AT+CEREG?"));
    if (!waitFor(PSTR("+CEREG:"), 2000, true)) {
        return false;
    }
    const char *status = strchr(line, ',');
    if (status) {
        do {
            ++status;
        } while (*status == ' ');
    }
    const bool attached = status && (*status == '1' || *status == '5') &&
                          (status[1] == '\0' || status[1] == ',');
    return waitFor(PSTR("OK"), 2000) && attached;
}

bool Sim7600::open(const __FlashStringHelper *apn, const __FlashStringHelper *ca,
                   const __FlashStringHelper *url) {
    while (port.available()) {
        port.read();
    }
    if (!command(F("AT")) || !command(F("ATE0")) || !command(F("AT+CTZU=1")) ||
        !command(F("AT+CEREG=0"))) {
        return false;
    }

    // The modem can retain an HTTP session when only the Uno resets.
    close();
    if (timedOut) {
        return false;
    }
    if (!command(apn)) {
        // A dedicated modem may still have context 1 active from a previous session.
        if (timedOut || !command(F("AT+CGACT=0,1"), 30000) || !command(apn)) {
            return false;
        }
    }
    if (!registered() || !command(F("AT+CSSLCFG=\"sslversion\",0,3")) ||
        !command(F("AT+CSSLCFG=\"authmode\",0,1")) ||
        !command(F("AT+CSSLCFG=\"ignorelocaltime\",0,0")) ||
        !command(F("AT+CSSLCFG=\"enableSNI\",0,1")) ||
        !command(F("AT+CSSLCFG=\"negotiatetime\",0,20")) ||
        !command(ca) || !command(F("AT+HTTPINIT"), 120000)) {
        return false;
    }

    if (command(F("AT+HTTPPARA=\"SSLCFG\",\"0\"")) && command(url) &&
        command(F("AT+HTTPPARA=\"CONNECTTO\",20")) &&
        command(F("AT+HTTPPARA=\"RESPTO\",20")) &&
        command(F("AT+HTTPPARA=\"CONTENT\",\"application/x-www-form-urlencoded\""))) {
        return true;
    }
    close();
    return false;
}

bool Sim7600::close() {
    return command(F("AT+HTTPTERM"), 120000);
}

uint32_t Sim7600::unixTime() {
    writeCommand(F("AT+CCLK?"));
    if (!waitFor(PSTR("+CCLK:"), 2000, true)) {
        return 0;
    }
    const uint32_t epoch = parse_clock(strchr(line, '"'));
    return waitFor(PSTR("OK"), 2000) ? epoch : 0;
}

int Sim7600::post(const char *form) {
    const size_t size = strlen(form);
    port.print(F("AT+HTTPDATA="));
    port.print(size);
    port.print(F(",10000\r"));
    if (!waitFor(PSTR("DOWNLOAD"), 3000)) {
        return 0;
    }
    port.write(reinterpret_cast<const uint8_t *>(form), size);
    if (!waitFor(PSTR("OK"), 12000) || !command(F("AT+HTTPACTION=1")) ||
        !waitFor(PSTR("+HTTPACTION: 1,"), 120000, true)) {
        return 0;
    }
    char *end;
    const long status = strtol(line + sizeof("+HTTPACTION: 1,") - 1, &end, 10);
    return *end == ',' && status >= 100 && status <= 999 ? status : 0;
}
