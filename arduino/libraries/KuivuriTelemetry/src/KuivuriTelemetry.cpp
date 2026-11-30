#include "KuivuriTelemetry.h"

#include <Crypto.h>
#include <SHA256.h>

namespace Kuivuri {
namespace {

constexpr uint8_t ProtocolVersion = 1;
constexpr uint8_t Boundary = 0x7e;
constexpr uint8_t Escape = 0x7d;
constexpr uint8_t EscapeMask = 0x20;

void encode(uint8_t *bytes, uint32_t value, uint8_t length) {
    while (length--) {
        bytes[length] = value & 0xff;
        value >>= 8;
    }
}

uint32_t decode(const uint8_t *bytes, uint8_t length) {
    uint32_t value = 0;
    while (length--) {
        value = (value << 8) | *bytes++;
    }
    return value;
}

}

void hmac(const void *key, size_t keyLength, const void *message, size_t length,
          uint8_t *digest, size_t digestLength) {
    SHA256 sha;
    sha.resetHMAC(key, keyLength);
    sha.update(message, length);
    sha.finalizeHMAC(key, keyLength, digest, digestLength);
}

bool keyConfigured(const uint8_t key[KeySize]) {
    uint8_t bits = 0;
    for (uint8_t i = 0; i < KeySize; ++i) {
        bits |= key[i];
    }
    return bits != 0;
}

void Frame::make(FrameType type, uint8_t node, uint32_t bootId, uint32_t request) {
    bytes[0] = ProtocolVersion;
    bytes[1] = type;
    bytes[2] = node;
    encode(bytes + 3, bootId, 4);
    encode(bytes + 7, request, 4);
    setReading(0, 0);
}

bool Frame::matches(FrameType type, uint8_t node) const {
    return bytes[0] == ProtocolVersion && bytes[1] == type && bytes[2] == node;
}

uint32_t Frame::boot() const {
    return decode(bytes + 3, 4);
}

uint32_t Frame::sequence() const {
    return decode(bytes + 7, 4);
}

void Frame::setReading(int16_t temperature, uint16_t humidity) {
    encode(bytes + 11, static_cast<uint16_t>(temperature), 2);
    encode(bytes + 13, humidity, 2);
}

int16_t Frame::temperature() const {
    const uint16_t value = decode(bytes + 11, 2);
    return value <= INT16_MAX ? value : static_cast<int32_t>(value) - 65536;
}

uint16_t Frame::humidity() const {
    return decode(bytes + 13, 2);
}

void Frame::sign(const uint8_t key[KeySize]) {
    hmac(key, KeySize, bytes, PayloadSize, bytes + PayloadSize, TagSize);
}

bool Frame::authentic(const uint8_t key[KeySize]) const {
    uint8_t tag[TagSize];
    hmac(key, KeySize, bytes, PayloadSize, tag, sizeof(tag));
    return secure_compare(tag, bytes + PayloadSize, sizeof(tag));
}

bool Receiver::receive(Stream &port) {
    // Bound each read so a busy or noisy bus cannot hold the caller in this loop.
    for (uint8_t count = 0; count < 2 * sizeof(frame.bytes) + 2; ++count) {
        int input = port.read();
        if (input < 0) {
            break;
        }
        uint8_t value = input;
        if (value == Boundary) {
            const bool complete = inFrame && !escaped && length == sizeof(frame.bytes);
            length = 0;
            inFrame = true;
            escaped = false;
            if (complete) {
                return true;
            }
        } else if (inFrame) {
            if (escaped) {
                value ^= EscapeMask;
                escaped = false;
                if (value != Escape && value != Boundary) {
                    inFrame = false;
                    continue;
                }
            } else if (value == Escape) {
                escaped = true;
                continue;
            }
            if (length == sizeof(frame.bytes)) {
                inFrame = false;
            } else {
                frame.bytes[length++] = value;
            }
        }
    }
    return false;
}

void beginBus(uint8_t directionPin) {
    digitalWrite(directionPin, LOW);
    pinMode(directionPin, OUTPUT);
}

void send(Stream &port, uint8_t directionPin, const Frame &frame) {
    digitalWrite(directionPin, HIGH);
    delayMicroseconds(10);
    port.write(Boundary);
    for (uint8_t value : frame.bytes) {
        if (value == Boundary || value == Escape) {
            port.write(Escape);
            value ^= EscapeMask;
        }
        port.write(value);
    }
    port.write(Boundary);
    port.flush();
    digitalWrite(directionPin, LOW);
}

}
