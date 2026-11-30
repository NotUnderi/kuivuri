#include <KuivuriTelemetry.h>
#include <Wire.h>

enum class SensorType : uint8_t { Sht85, Sht3x };

#if __has_include("secret.h")
#include "secret.h"
#else
#include "config.example.h"
#endif

static_assert(NodeAddress >= 1 && NodeAddress <= 247, "Invalid RS-485 node address");
static_assert(
    (Sensor == SensorType::Sht85 && SensorI2cAddress == 0x44) ||
    (Sensor == SensorType::Sht3x && (SensorI2cAddress == 0x44 || SensorI2cAddress == 0x45)),
    "Invalid sensor type or I2C address"
);

constexpr uint8_t DirectionPin = 2;
Kuivuri::Receiver receiver;
uint8_t nodeKey[Kuivuri::KeySize];
bool ready = false;

uint8_t sensor_crc(const uint8_t *bytes) {
    uint8_t crc = 0xff;
    for (uint8_t i = 0; i < 2; ++i) {
        crc ^= bytes[i];
        for (uint8_t bit = 0; bit < 8; ++bit) {
            crc = (crc & 0x80) ? (crc << 1) ^ 0x31 : crc << 1;
        }
    }
    return crc;
}

bool read_sensor(int16_t &temperature, uint16_t &humidity) {
    // SHT85 and SHT3x share this single-shot, high-repeatability command.
    Wire.beginTransmission(SensorI2cAddress);
    Wire.write(0x24);
    Wire.write(0x00);
    if (Wire.endTransmission() != 0) {
        return false;
    }
    delay(20);

    uint8_t data[6];
    if (Wire.requestFrom(SensorI2cAddress, static_cast<uint8_t>(sizeof(data))) != sizeof(data)) {
        return false;
    }
    for (uint8_t &value : data) {
        value = Wire.read();
    }
    if (sensor_crc(data) != data[2] || sensor_crc(data + 3) != data[5]) {
        return false;
    }

    const uint16_t rawTemperature = (static_cast<uint16_t>(data[0]) << 8) | data[1];
    const uint16_t rawHumidity = (static_cast<uint16_t>(data[3]) << 8) | data[4];
    temperature = static_cast<int16_t>((17500UL * rawTemperature + 32767) / 65535UL) - 4500;
    humidity = (10000UL * rawHumidity + 32767) / 65535UL;
    return true;
}

void setup() {
    Kuivuri::beginBus(DirectionPin);
    pinMode(LED_BUILTIN, OUTPUT);
    memcpy_P(nodeKey, NodeKey, sizeof(nodeKey));
    ready = Kuivuri::keyConfigured(nodeKey);
    digitalWrite(LED_BUILTIN, HIGH);
    if (ready) {
        Serial.begin(9600);
        Wire.begin();
        Wire.setWireTimeout(25000, true);
    }
}

void loop() {
    if (!ready || !receiver.receive(Serial)) {
        return;
    }
    Kuivuri::Frame &poll = receiver.frame;
    if (!poll.matches(Kuivuri::Poll, NodeAddress) || !poll.boot() || !poll.sequence() ||
        poll.temperature() || poll.humidity() || !poll.authentic(nodeKey)) {
        return;
    }

    int16_t temperature;
    uint16_t humidity;
    const bool sampled = read_sensor(temperature, humidity);
    digitalWrite(LED_BUILTIN, !sampled);
    if (sampled) {
        poll.make(Kuivuri::Reading, NodeAddress, poll.boot(), poll.sequence());
        poll.setReading(temperature, humidity);
        poll.sign(nodeKey);
        Kuivuri::send(Serial, DirectionPin, poll);
    }
}
