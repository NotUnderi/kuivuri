#pragma once

constexpr uint8_t NodeAddress = 1;  // 1 through 247, unique on this bus.
constexpr SensorType Sensor = SensorType::Sht85;
constexpr uint8_t SensorI2cAddress = 0x44;

// Paste 32 random bytes shared only with this node's gateway entry.
const uint8_t NodeKey[Kuivuri::KeySize] PROGMEM = {0};
