#pragma once

#include <Arduino.h>

namespace Kuivuri {

constexpr uint8_t KeySize = 32;
constexpr uint8_t DigestSize = 32;
constexpr uint8_t TagSize = 16;
constexpr uint8_t PayloadSize = 15;

enum FrameType : uint8_t { Poll = 1, Reading = 2 };

struct Frame {
    uint8_t bytes[PayloadSize + TagSize];

    void make(FrameType type, uint8_t node, uint32_t boot, uint32_t sequence);
    bool matches(FrameType type, uint8_t node) const;
    uint32_t boot() const;
    uint32_t sequence() const;
    void setReading(int16_t temperature, uint16_t humidity);
    int16_t temperature() const;
    uint16_t humidity() const;
    void sign(const uint8_t key[KeySize]);
    bool authentic(const uint8_t key[KeySize]) const;
};

void hmac(const void *key, size_t keyLength, const void *message, size_t length,
          uint8_t *digest, size_t digestLength);
bool keyConfigured(const uint8_t key[KeySize]);

class Receiver {
public:
    bool receive(Stream &port);

    Frame frame;

private:
    uint8_t length = 0;
    bool inFrame = false;
    bool escaped = false;
};

void beginBus(uint8_t directionPin);
void send(Stream &port, uint8_t directionPin, const Frame &frame);

}
