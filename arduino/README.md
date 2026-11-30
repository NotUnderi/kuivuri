# Kuivuri Arduino Uno telemetry

Flash [sensor_node](sensor_node/sensor_node.ino) on each sensor Uno and [cellular_gateway](cellular_gateway/cellular_gateway.ino) on the Uno connected to the SIM7600. The gateway polls the sensor nodes over half-duplex RS-485 and sends one signed HTTPS POST per fresh sample to [Kuivuri’s sensor API](../REST_API.md#submit-a-sensor-reading).

The API stores temperature and relative humidity together. Select the hardware in the sensor node’s `Sensor` setting. Use `SensorType::Sht85` with address `0x44`, or `SensorType::Sht3x` with the SHT30, SHT31, or SHT35 module’s address (`0x44` or `0x45`). Set a distinct `source` for each node in the gateway. Use `type=temperature` or `type=humidity` when requesting a chart. [SHT85 datasheet](https://sensirion.com/media/documents/4B40CEF3/640B2346/Sensirion_Humidity_Sensors_SHT85_Datasheet.pdf), [SHT3x datasheet](https://sensirion.com/media/documents/213E6A3B/63A5A569/Datasheet_SHT3x_DIS.pdf), [chart API](../REST_API.md#read-recent-sensor-data)

## Wiring

Use classic Uno R3 boards (ATmega328P) and one Uno-compatible, half-duplex RS-485 transceiver per board. The bus uses 9600 baud, 8N1.

| Connection | Sensor Uno | Gateway Uno |
| --- | --- | --- |
| RS-485 RO | D0 (RX) | D8 |
| RS-485 DI | D1 (TX) | D9 |
| RS-485 DE and active-low RE, tied together | D2 | D2 |
| RS-485 A, B and signal reference | Shared trunk | Shared trunk |
| SHT85 SCL (pin 1), SDA (pin 4) | A5, A4 | |
| SHT85 VDD (pin 2), VSS (pin 3) | 5 V, GND for a bare SHT85 | |
| SIM7600 TX, RX | | D0 (RX), D1 (TX), through the carrier’s required level shifting |

For the bare SHT85, use pull-ups on SDA and SCL to VDD (for example 4.7 kΩ on a short connection). Follow the breakout’s voltage and pull-up specifications when using a carrier board. Keep I²C wiring local to each Uno. [Sensirion application circuit](https://sensirion.com/media/documents/4B40CEF3/640B2346/Sensirion_Humidity_Sensors_SHT85_Datasheet.pdf#page=8)

Use a twisted-pair trunk with short stubs and a 120 Ω terminator at each physical end. Use transceivers with idle fail-safe receivers or bias the bus at one location. Add a pull-down (for example 10 kΩ) on each board’s DE/RE control so the transmitter stays off during reset. Check A/B polarity against the actual transceiver labels. Use isolated transceivers where the installation can exceed the transceiver’s common-mode range. [TI RS-485 Design Guide](https://www.ti.com/lit/an/slla272d/slla272d.pdf)

Connect the modem’s LTE antenna and a data-enabled SIM ready without a PIN prompt. Power the SIM7600 from a supply rated for the carrier board and its transmit current peaks, with a signal ground shared with the gateway. Configure the modem carrier’s power-on or PWRKEY procedure and set the UART to 115200 baud, 8N1, with hardware flow control off. Check the carrier’s UART voltage before connecting it to the 5 V Uno. Disconnect external wiring from D0/D1 before uploading either sketch. [SIMCom hardware and AT command documentation](https://www.simcom.com/product/SIM7600.html)

## Configure and build

1. Copy `config.example.h` to `secret.h` inside each sketch directory. Keep a separate sensor configuration for each Uno you flash. The repository ignores `secret.h`.
2. Assign every node a unique address from 1 to 247. Generate a separate 32-byte key for each node and paste the same comma-separated byte literals into its `NodeKey` and corresponding gateway `Nodes` entry. The gateway rejects duplicate addresses, sources or keys. The all-zero example key disables operation.

   ```sh
   python3 -c 'import secrets; print(", ".join(f"0x{b:02x}" for b in secrets.token_bytes(32)))'
   ```

3. In the gateway, set `KUIVURI_CELLULAR_APN` to the LTE carrier’s APN, `KUIVURI_API_HOST` to the Django deployment’s DNS hostname on HTTPS port 443, and `ApiSecret` to the exact UTF-8 `API_SECRET` used by Django (up to 128 bytes). Set each stable `source` to 1–100 ASCII letters, digits, or characters from `-_.~`. For an outdoor node, use the same identifier in the dryer’s ambient sensor configuration. The examples use a 60-second polling interval. The number of attached nodes depends on the selected transceivers, bus loading and available flash. [Drying event setup](../GRAIN_DRYER_IMPLEMENTATION.md#record-drying-events)
4. Install the Arduino AVR Boards core and the **Crypto** library. For the Arduino IDE, copy `arduino/libraries/KuivuriTelemetry` into the sketchbook’s `libraries` directory, then open the appropriate `.ino` file and select **Arduino Uno**. For the CLI, run these commands from the repository root. [Crypto SHA256 library](https://rweather.github.io/arduinolibs/classSHA256.html)

   ```sh
   arduino-cli core install arduino:avr@1.8.6
   arduino-cli lib install Crypto@0.4.0
   arduino-cli compile --fqbn arduino:avr:uno --libraries arduino/libraries arduino/sensor_node
   arduino-cli compile --fqbn arduino:avr:uno --libraries arduino/libraries arduino/cellular_gateway
   ```

## Provision and check HTTPS

Use a TLS 1.2 endpoint. The SIM7600 V3.00 AT command manual documents CA validation and SNI. A private CA reserved for the Kuivuri endpoint limits trust to that endpoint on firmware with varying hostname checks. Keep the CA private key off-device. A public CA can also be used if your modem firmware rejects a trusted certificate issued for a different hostname. Using the modem’s AT terminal, run `AT+CCERTDOWN="kuivuri-ca.pem",<byte-length>`, then send the exact CA certificate file bytes after the `>` prompt and confirm `OK`. Match the file name in `KUIVURI_CA_FILE` and confirm the upload with `AT+CCERTLIST`. Test against a server certificate issued by an unrelated CA and confirm that the POST fails before using the installation. [SIMCom AT command manual, TLS and HTTP chapters](https://www.tinytronics.nl/product_files/005073_SIM7500_SIM7600_Series_AT_Command_Manual_V3.00.pdf)

The gateway uses the modem’s `AT+CCLK?` clock, converting the reported offset to UTC. Confirm the modem has a valid clock from the carrier’s network time service or provision a synchronized modem clock if the carrier lacks that service. Django requires the timestamp within 120 seconds of server time. Use the normal Django deployment with the final endpoint available directly, without redirects. [REST API request fields and status codes](../REST_API.md#submit-a-sensor-reading)

## Check on the bench

1. Start with one sensor node. Confirm its built-in LED goes out on a successful sample. An I²C read failure or CRC mismatch lights the LED and produces no reading.
2. After a gateway cycle, its LED goes out when every configured node posts successfully and the HTTP session closes. Check `/temps/temps/chartJSON?type=temperature&minutes=30` and the corresponding humidity chart for the configured source.
3. Add another node with its own address and key. Confirm both sources appear. Disconnect one sensor or temporarily configure a mismatched key. The affected source should stop updating while the other source continues.
4. Drop the LTE connection and restore it. The next successful cycle sends fresh samples. The gateway bounds RS-485 polling to three attempts per node and avoids repeating a POST whose outcome is unknown, because Django inserts a row for each accepted POST. Readings missed during an outage are dropped.

## RS-485 frame format

The gateway initiates all exchanges. The payload is 15 bytes in network byte order with protocol version (1 byte, value 1), type (1 byte, 1 for poll or 2 for a reading), address (1 byte), gateway boot ID (4 bytes), poll sequence (4 bytes), temperature (signed 2 bytes in hundredths of °C), and humidity (unsigned 2 bytes in hundredths of %RH). Polls set both reading fields to zero. Append the first 16 bytes of HMAC-SHA256 over the payload with the addressed node’s key. Delimit the result with `0x7e`. Within the frame, replace each `0x7d` or `0x7e` with `0x7d` followed by the original byte XOR `0x20`.

The gateway verifies the address, MAC, and exact boot ID and sequence of its outstanding poll. Each retry gets a new sequence. The gateway reserves EEPROM bytes 0–143 for its power-loss-tolerant boot counter. Preserve EEPROM on firmware upgrades, and rotate all affected node keys if the gateway is replaced or its counter storage is erased. The RS-485 frames protect integrity and freshness. The readings are visible on the wire and a device with physical bus access can disrupt communications.
