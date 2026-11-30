#pragma once

#include <EEPROM.h>

// Store the new boot ID before using it. Keep prior committed records while
// writing the next slot so an interrupted write cannot roll the counter back.
inline uint32_t reserve_boot_id() {
    constexpr uint8_t Slots = 16;
    constexpr uint8_t SlotSize = 9;
    constexpr uint8_t Committed = 0xa5;
    uint32_t newest = 0;
    uint8_t nextSlot = 0;
    for (uint8_t slot = 0; slot < Slots; ++slot) {
        const int address = slot * SlotSize;
        if (EEPROM.read(address) != Committed) {
            continue;
        }
        uint32_t value;
        uint32_t inverse;
        EEPROM.get(address + 1, value);
        EEPROM.get(address + 5, inverse);
        if (value == 0 || value != ~inverse) {
            return 0;
        }
        if (value > newest) {
            newest = value;
            nextSlot = (slot + 1) % Slots;
        }
    }
    if (newest == UINT32_MAX) {
        return 0;
    }
    const uint32_t value = newest + 1;
    const int address = nextSlot * SlotSize;
    EEPROM.update(address, 0);
    if (EEPROM.read(address) != 0) {
        return 0;
    }
    EEPROM.put(address + 1, value);
    EEPROM.put(address + 5, ~value);
    uint32_t stored;
    uint32_t storedInverse;
    EEPROM.get(address + 1, stored);
    EEPROM.get(address + 5, storedInverse);
    if (stored != value || storedInverse != ~value) {
        return 0;
    }
    EEPROM.update(address, Committed);
    return EEPROM.read(address) == Committed ? value : 0;
}
