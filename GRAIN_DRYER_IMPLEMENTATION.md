# Grain dryer telemetry implementation

The MCU counts pulses from an Aquametro CONTOIL VZO 4 RE 0.00125 fuel meter and periodically sends the cumulative count to Kuivuri. Kuivuri converts each tick to 0.00125 L and displays the estimated l/hour in **Grain Dryer → History**. The MCU can also send temperature and relative humidity using the existing sensor endpoint. [Aquametro technical data](https://www.aquametro-oil-marine.com/files/aquametro/downloads/4200e_contoil_dn4-8.pdf)

## Record drying events

Run `python manage.py migrate` to apply the drying event migrations. Set `KUIVURI_AMBIENT_SENSOR_SOURCE` in the environment that runs Django to the outdoor sensor's exact `source` identifier. Have the dryer submit its outdoor temperature to the existing sensor endpoint every five minutes. If dryers use different outdoor sensors, enter the appropriate source on each event.

Open **Grain Dryer → Drying Events → Add drying event** and enter the dryer identifier and local start time. Measure grain moisture separately and enter the percentage for each batch. Leave the end time blank during drying. When the batch is complete, edit the event to enter the end time and the measured final grain moisture. The log shows elapsed duration for completed events. Operators record event start and end times manually. Exhaust temperature telemetry appears in **History**.

When an event is saved, Kuivuri looks up and stores the latest outdoor reading at or before each boundary, up to five minutes old. If there is no matching reading, the temperature is blank. A stored temperature is kept if a later edit leaves the corresponding time and source intact and the reading is unavailable. [Drying events API](REST_API.md#drying-events)

## Count pulses

1. Read the meter's dry reed contact through an input circuit suited to the MCU. Follow the meter and board documentation for connector pins, input levels, and the pull-up or input module. [Aquametro technical data](https://www.aquametro-oil-marine.com/files/aquametro/downloads/4200e_contoil_dn4-8.pdf)
2. Count one edge per pulse using a hardware pulse counter or GPIO interrupt. Filter contact bounce and verify the count at the highest expected flow. Aquametro lists approximately 18 pulses per second at maximum flow and an on-time as short as 17 ms for this variant. [Aquametro technical data](https://www.aquametro-oil-marine.com/files/aquametro/downloads/4200e_contoil_dn4-8.pdf#page=10)
3. Maintain a cumulative integer count and read it atomically when taking a sample. Keep counting during Wi-Fi outages and HTTP requests. Retain the counter across restarts if the hardware supports it. If the counter resets, send a new baseline promptly. Kuivuri skips an interval when it observes the count decrease and resumes once it has two fresh readings with a nondecreasing count.

## Send reports

Configure the production API origin, a stable meter ID such as `dryer-1`, and the same `API_SECRET` as the server. Keep the secret in device configuration. Use HTTPS with server certificate verification on a deployed instance. Synchronize the MCU clock before sending and use Unix UTC seconds from the time of sampling. Kuivuri accepts a clock difference of up to 120 seconds in either direction.

A 60-second reporting interval works for the chart's default 30-minute window. Send a report every interval, even when the count stays at zero or remains unchanged. Capture a new sample after reconnecting. An intervening lost report does not lose pulses from the cumulative count while the device continues counting.

| Reading | POST path | HMAC input before form encoding |
| --- | --- | --- |
| Fuel meter | `/temps/temps/fuel/` | `fuel:{pulse_count}:{source}:{timestamp}` |
| Temperature in °C and relative humidity in percent | `/temps/temps/api/` | `{temp}:{humidity}:{source}:{timestamp}` |

Send `application/x-www-form-urlencoded` with the fields named in the HMAC input and a `hash` field. The literal `fuel:` prefix belongs only in the fuel report's HMAC input. Compute HMAC-SHA256 with the UTF-8 secret and UTF-8 message, then encode all 32 digest bytes as 64 lowercase hexadecimal characters. Sign the exact strings sent in the form. For example, keep humidity as `52.0` in both the signed input and the form if that is the chosen representation.

```text
every 60 seconds, when the clock is synchronized:
    count = decimal_string(atomic_read_pulse_counter())
    timestamp = decimal_string(sample_time_unix_seconds)
    message = "fuel:" + count + ":" + source + ":" + timestamp
    signature = lowercase_hex(hmac_sha256(utf8(api_secret), utf8(message)))
    form = url_encode(pulse_count=count, source=source,
                      timestamp=timestamp, hash=signature)
    post(api_origin + "/temps/temps/fuel/", form,
         content_type="application/x-www-form-urlencoded")
```

On a timeout or a transient server error, retry the same fuel form with bounded backoff while its timestamp is still valid. Once the sample expires, take a new reading and sign it with its own timestamp. If the API responds with `Timestamp expired`, check clock synchronization. For `Invalid signature`, check the secret, message order, and exact field strings. A successful response is HTTP 200 with `{"status":"success"}`. Fuel retries are safe for the same source and timestamp. Each accepted temperature and humidity POST adds a row. [REST API status codes and examples](REST_API.md)

## Verify before connecting the dryer

1. Check the signing code with secret `demo-secret` and message `fuel:2400:dryer-1:1700000000`. The expected digest is `156463c040cb22bde690b5d33f0c876f6361e0b89131c5c793a12471de0eb1f3`. Use a current timestamp for real requests.
2. Run the [fuel submission example](REST_API.md#submit-a-fuel-meter-report) against a normal development instance with migrations applied. A difference of 400 ticks over 60 seconds represents 0.5 L in one minute, so `GET /temps/temps/chartJSON?minutes=30` returns 30.0 l/hour for the test meter.
3. Verify **Grain Dryer → History** shows the same result in the selected window. Send an unchanged count at the next sample time to verify that the display switches to 0 l/hour.
4. Check the hardware pulse count with a known number of input transitions. Verify one tick per pulse and confirm that count accumulation continues during a simulated network outage.
