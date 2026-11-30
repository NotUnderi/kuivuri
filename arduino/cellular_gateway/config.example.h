#pragma once

#define KUIVURI_API_HOST "dryer.example.invalid"
#define KUIVURI_CA_FILE "kuivuri-ca.pem"
#define KUIVURI_CELLULAR_APN "replace-with-carrier-apn"

// The UTF-8 API_SECRET configured in Django. Leave empty until provisioning.
const char ApiSecret[] PROGMEM = "";
constexpr uint32_t SampleIntervalMs = 60000;

// Each source is the stable identifier stored by Django. Use one key per node.
const NodeConfig Nodes[] PROGMEM = {
    {1, "dryer-1", {0}},
    // {2, "outside-1", { /* 32 random bytes for node 2 */ }},
};
