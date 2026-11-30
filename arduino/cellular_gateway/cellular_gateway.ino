#include <KuivuriTelemetry.h>
#include <SoftwareSerial.h>

#include "BootCounter.h"
#include "Sim7600.h"

struct NodeConfig {
    uint8_t address;
    char source[101];
    uint8_t key[Kuivuri::KeySize];
};

#if __has_include("secret.h")
#include "secret.h"
#else
#include "config.example.h"
#endif

constexpr uint8_t DirectionPin = 2;
constexpr size_t NodeCount = sizeof(Nodes) / sizeof(Nodes[0]);
constexpr size_t FormSize = 227;
static_assert(NodeCount > 0 && NodeCount <= 247, "Configure 1 to 247 RS-485 nodes");
static_assert(sizeof(ApiSecret) <= 129, "API_SECRET exceeds 128 UTF-8 bytes");
static_assert(SampleIntervalMs >= 5000 && SampleIntervalMs < INT32_MAX, "Invalid sample interval");

SoftwareSerial bus(8, 9);  // Receive, transmit.
Sim7600 modem(Serial);
uint32_t bootId = 0;
uint32_t sequence = 0;
size_t nextNode = 0;

bool valid_source(const char *source) {
    if (!*source) {
        return false;
    }
    for (const char *c = source; *c; ++c) {
        if (!((*c >= 'A' && *c <= 'Z') || (*c >= 'a' && *c <= 'z') ||
              (*c >= '0' && *c <= '9') || *c == '-' || *c == '_' || *c == '.' || *c == '~')) {
            return false;
        }
    }
    return true;
}

bool configured() {
    if (sizeof(ApiSecret) == 1 || !pgm_read_byte(ApiSecret)) {
        return false;
    }
    for (size_t i = 0; i < NodeCount; ++i) {
        NodeConfig node;
        memcpy_P(&node, &Nodes[i], sizeof(node));
        if (!node.address || node.address > 247 || !valid_source(node.source) ||
            !Kuivuri::keyConfigured(node.key)) {
            return false;
        }
        for (size_t j = 0; j < i; ++j) {
            if (node.address == pgm_read_byte(&Nodes[j].address) ||
                strcmp_P(node.source, Nodes[j].source) == 0 ||
                memcmp_P(node.key, Nodes[j].key, sizeof(node.key)) == 0) {
                return false;
            }
        }
    }
    return true;
}

bool poll_node(const NodeConfig &node, int16_t &temperature, uint16_t &humidity) {
    bus.listen();
    Kuivuri::Frame request;
    for (uint8_t attempt = 0; attempt < 3 && sequence < UINT32_MAX; ++attempt) {
        // A delayed answer to an earlier attempt must never satisfy this poll.
        const uint32_t challenge = ++sequence;
        request.make(Kuivuri::Poll, node.address, bootId, challenge);
        request.sign(node.key);
        for (uint8_t i = 0; i < 64 && bus.available(); ++i) {
            bus.read();
        }
        Kuivuri::send(bus, DirectionPin, request);

        Kuivuri::Receiver receiver;
        const uint32_t started = millis();
        while (millis() - started < 350) {
            if (!receiver.receive(bus)) {
                continue;
            }
            const Kuivuri::Frame &reading = receiver.frame;
            if (reading.matches(Kuivuri::Reading, node.address) && reading.boot() == bootId &&
                reading.sequence() == challenge && reading.authentic(node.key)) {
                temperature = reading.temperature();
                humidity = reading.humidity();
                if (temperature >= -4500 && temperature <= 13000 && humidity <= 10000) {
                    bus.stopListening();
                    return true;
                }
            }
        }
    }
    bus.stopListening();
    return false;
}

void decimal_reading(char *text, int16_t hundredths) {
    const unsigned int magnitude = hundredths < 0 ? -static_cast<int32_t>(hundredths) : hundredths;
    snprintf_P(text, 8, PSTR("%s%u.%02u"), hundredths < 0 ? "-" : "",
               magnitude / 100, magnitude % 100);
}

bool make_form(char (&form)[FormSize], const char *source, uint32_t timestamp,
               int16_t temperature, uint16_t humidity) {
    char tempText[8];
    char humidityText[8];
    decimal_reading(tempText, temperature);
    decimal_reading(humidityText, humidity);

    char message[8 + 8 + 100 + 10 + 2];
    const int length = snprintf_P(message, sizeof(message), PSTR("%s:%s:%s:%lu"),
                                  tempText, humidityText, source, static_cast<unsigned long>(timestamp));
    if (length < 0 || static_cast<size_t>(length) >= sizeof(message)) {
        return false;
    }

    char secret[sizeof(ApiSecret)];
    memcpy_P(secret, ApiSecret, sizeof(secret));
    uint8_t digest[Kuivuri::DigestSize];
    Kuivuri::hmac(secret, sizeof(secret) - 1, message, length, digest, sizeof(digest));

    char hex[2 * sizeof(digest) + 1];
    for (size_t i = 0; i < sizeof(digest); ++i) {
        hex[2 * i] = pgm_read_byte(PSTR("0123456789abcdef") + (digest[i] >> 4));
        hex[2 * i + 1] = pgm_read_byte(PSTR("0123456789abcdef") + (digest[i] & 0xf));
    }
    hex[sizeof(hex) - 1] = '\0';

    // Configured sources are restricted to URL-unreserved ASCII characters.
    const int size = snprintf_P(form, sizeof(form), PSTR("temp=%s&humidity=%s&source=%s&timestamp=%lu&hash=%s"),
                                tempText, humidityText, source, static_cast<unsigned long>(timestamp), hex);
    return size > 0 && static_cast<size_t>(size) < sizeof(form);
}

bool sample_and_upload() {
    if (!modem.open(F("AT+CGDCONT=1,\"IP\",\"" KUIVURI_CELLULAR_APN "\""),
                    F("AT+CSSLCFG=\"cacert\",0,\"" KUIVURI_CA_FILE "\""),
                    F("AT+HTTPPARA=\"URL\",\"https://" KUIVURI_API_HOST "/temps/temps/api/\""))) {
        return false;
    }

    bool allStored = true;
    for (size_t visited = 0; visited < NodeCount; ++visited) {
        const uint32_t timestamp = modem.unixTime();
        if (!timestamp) {
            allStored = false;
            break;
        }

        NodeConfig node;
        memcpy_P(&node, &Nodes[nextNode], sizeof(node));
        nextNode = (nextNode + 1) % NodeCount;
        int16_t temperature;
        uint16_t humidity;
        if (!poll_node(node, temperature, humidity)) {
            allStored = false;
            continue;
        }

        char form[FormSize];
        if (!make_form(form, node.source, timestamp, temperature, humidity)) {
            allStored = false;
            continue;
        }
        // Django records every accepted POST. Do not resubmit after a lost ACK.
        const int status = modem.post(form);
        allStored = allStored && status == 200;
        if (status == 0 || status >= 600) {
            break;
        }
    }
    return modem.close() && allStored;
}

void setup() {
    Kuivuri::beginBus(DirectionPin);
    pinMode(LED_BUILTIN, OUTPUT);
    digitalWrite(LED_BUILTIN, HIGH);
    if (configured()) {
        bootId = reserve_boot_id();
        if (bootId) {
            bus.begin(9600);
            bus.stopListening();
            Serial.begin(115200);
        }
    }
}

void loop() {
    if (!bootId) {
        return;
    }
    const uint32_t started = millis();
    const bool success = sample_and_upload();
    digitalWrite(LED_BUILTIN, !success);
    const uint32_t elapsed = millis() - started;
    delay(elapsed < SampleIntervalMs - 5000 ? SampleIntervalMs - elapsed : 5000);
}
