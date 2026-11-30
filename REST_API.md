# Kuivuri REST API

Use the API to submit sensor readings and fuel meter reports, retrieve recent chart data and estimated fuel consumption, and manage drying events. The paths below are relative to the server origin and are case-sensitive.

| Method and path | Purpose | Write protection |
| --- | --- | --- |
| `POST /temps/temps/api/` | Store one temperature and humidity reading | HMAC-SHA256 |
| `POST /temps/temps/fuel/` | Store one cumulative fuel meter pulse count | HMAC-SHA256 |
| `GET /temps/temps/chartJSON` | Read recent chart data and available fuel estimates | None |
| `GET /temps/api/drying-events/` | List drying events, newest start first | None |
| `GET /temps/api/drying-events/{id}/` | Read one drying event | None |
| `POST /temps/api/drying-events/` | Create a drying event | Django CSRF |
| `PUT /temps/api/drying-events/{id}/` | Replace an existing drying event | Django CSRF |

Keep the repeated `/temps` segment in telemetry paths. Demo mode (`kuivuri.demo_settings`) serves synthetic chart data, fuel estimates, and drying events from its separate database. Write methods are available in normal mode. Farm and inventory records are available through HTML pages. For MCU setup and commissioning, see [Grain dryer telemetry implementation](GRAIN_DRYER_IMPLEMENTATION.md).

For Uno R3 sensor nodes and a SIM7600 gateway, see [Arduino Uno telemetry](arduino/README.md).

## Run locally

From the repository root, install the Django app dependencies and apply migrations to the local database. In the shell that starts Django, set `API_SECRET` to the shared value your sensor client will use. The server can also read the value from the repository's `.env` file.

```bash
python3 -m pip install Django==4.2.15 django-chartjs==2.3.0 python-decouple
export API_SECRET='replace-with-your-local-shared-secret'
python3 manage.py migrate --settings=kuivuri.settings
python3 manage.py runserver localhost:8000 --settings=kuivuri.settings
```

Set the same environment variable in the shell that runs the submission example. For a deployed instance, use its HTTPS origin in place of `http://localhost:8000`.

## Submit a sensor reading

Send an `application/x-www-form-urlencoded` POST with all five fields as nonempty strings. The view reads Django form data, so a JSON request body returns `400 Missing fields`.

| Field | Value |
| --- | --- |
| `temp` | Temperature in degrees Celsius, for example `24.5`. |
| `humidity` | Relative humidity as a percentage, for example `52.0`. |
| `source` | Sensor identifier, up to 100 characters. Reuse the same identifier for readings from the same sensor. |
| `timestamp` | Integer Unix time in seconds. It must be within 120 seconds of the server clock in either direction. |
| `hash` | Lowercase hexadecimal HMAC-SHA256 digest of the UTF-8 string `temp:humidity:source:timestamp`, using the UTF-8 `API_SECRET` as the key. |

Sign the exact field strings before form encoding. For example, a signature computed with `52.0` requires the field value `52.0`. The endpoint accepts the signed form without a login session or CSRF token. It uses the submitted timestamp to check freshness and stores the server's current time with the reading. Each successful submission inserts a row, including repeated submissions of the same reading.

This Python 3 example uses only the standard library.

```python
import hashlib
import hmac
import os
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

fields = {
    "temp": "24.5",
    "humidity": "52.0",
    "source": "dryer-1",
    "timestamp": str(int(time.time())),
}
message = "{temp}:{humidity}:{source}:{timestamp}".format(**fields)
fields["hash"] = hmac.new(
    os.environ["API_SECRET"].encode("utf-8"),
    message.encode("utf-8"),
    hashlib.sha256,
).hexdigest()

request = Request(
    "http://localhost:8000/temps/temps/api/",
    data=urlencode(fields).encode("ascii"),
    headers={"Content-Type": "application/x-www-form-urlencoded"},
    method="POST",
)

try:
    with urlopen(request, timeout=10) as response:
        print(response.status, response.read().decode("utf-8"))
except HTTPError as error:
    print(error.code, error.read().decode("utf-8"))
    raise SystemExit(1)
```

| HTTP status | JSON body | Meaning |
| --- | --- | --- |
| `200` | `{"status":"success"}` | The reading was stored. |
| `400` | `{"status":"error","message":"Missing fields"}` | At least one required form field is missing or empty. |
| `403` | `{"status":"error","message":"Timestamp expired"}` | The submitted time is outside the allowed window. |
| `403` | `{"status":"error","message":"Invalid signature"}` | The signature differs from the server's computed digest. |
| `405` | `{"status":"error"}` | The request method is other than POST. |

A timestamp that cannot be parsed as an integer returns `400 Invalid timestamp`. A signed reading with a value that cannot be parsed as a float can produce a `500` response outside this JSON format.

## Submit a fuel meter report

Send an `application/x-www-form-urlencoded` POST to `/temps/temps/fuel/` with all four fields. A VZO 4 RE 0.00125 pulse represents 0.00125 liters. [Aquametro technical data](https://www.aquametro-oil-marine.com/files/aquametro/downloads/4200e_contoil_dn4-8.pdf)

| Field | Value |
| --- | --- |
| `pulse_count` | Cumulative tick count from 0 through 9223372036854775807. Keep the count running across submissions and send it periodically, including when it stays the same. |
| `source` | Stable, nonblank meter identifier of up to 100 characters. |
| `timestamp` | Unix time in whole seconds when the MCU sampled the counter, within 120 seconds of the server clock. |
| `hash` | Lowercase hexadecimal HMAC-SHA256 digest of the UTF-8 string `fuel:{pulse_count}:{source}:{timestamp}` with the placeholders replaced by the exact form values. Use UTF-8 `API_SECRET` as the key and sign before form encoding. |

The server uses the MCU sample time for the estimate. A POST for an existing `(source, timestamp)` updates that report's count. Repeating the same signed form leaves one report. Use distinct timestamps for distinct samples.

| HTTP status | JSON `message` | Meaning |
| --- | --- | --- |
| `200` | Omitted | The response is `{"status":"success"}`. |
| `400` | `Missing fields` | A required field is absent or empty. |
| `400` | `Invalid timestamp` | The sample time is invalid. |
| `400` | `Invalid pulse count` | The count is outside the supported integer range or cannot be parsed as an integer. |
| `400` | `Invalid source` | The identifier is whitespace-only or longer than 100 characters. |
| `403` | `Timestamp expired` | The timestamp differs from the server clock by more than 120 seconds. |
| `403` | `Invalid signature` | The signature differs from the server's computed digest. |
| `405` | Omitted | The request used a method other than POST. |

Run this Python 3 example against a local development server to create two synthetic samples. With no other samples for this source, the final request returns a fuel estimate of `30.0` for `dryer-pulse-test`.

```python
import hashlib
import hmac
import os
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

origin = "http://localhost:8000"
secret = os.environ["API_SECRET"].encode("utf-8")
now = int(time.time())
for timestamp, pulse_count in [(now - 60, 2000), (now, 2400)]:
    fields = {
        "pulse_count": str(pulse_count),
        "source": "dryer-pulse-test",
        "timestamp": str(timestamp),
    }
    message = "fuel:{pulse_count}:{source}:{timestamp}".format(**fields)
    fields["hash"] = hmac.new(secret, message.encode("utf-8"), hashlib.sha256).hexdigest()
    request = Request(
        origin + "/temps/temps/fuel/",
        data=urlencode(fields).encode("ascii"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urlopen(request, timeout=10) as response:
        print(response.read().decode("utf-8"))

with urlopen(origin + "/temps/temps/chartJSON?minutes=30", timeout=10) as response:
    print(response.read().decode("utf-8"))
```

## Read recent sensor data

```bash
curl -fsS 'http://localhost:8000/temps/temps/chartJSON?type=humidity&minutes=30'
```

| Query parameter | Behavior |
| --- | --- |
| `type` | Use `humidity` for relative humidity. Omit it or use `temperature` for Celsius. Any other value also selects temperature. |
| `minutes` | Lookback window in whole minutes. Omitted or invalid values use `480`. Integers below `1` use `1` and those above `480` use `480`. |

A successful request returns HTTP `200` and JSON. This example shows humidity from one sensor in the default English locale.

```json
{
  "labels": ["2026-05-04T12:35:00", "2026-05-04T12:36:00"],
  "datasets": [
    {
      "label": "dryer-1 (Humidity)",
      "data": [52.0, 51.8],
      "borderColor": "rgba(75, 192, 192, 1)",
      "fill": false,
      "tension": 0.1,
      "hidden": false
    }
  ]
}
```

`datasets` contains one series per sensor with values in chronological order. The label combines the sensor name and a localized reading type. `borderColor`, `fill`, `tension`, and `hidden` are chart display options. The sensor whose identifier sorts first is visible by default.

`labels` contains the timestamps from the first returned series only. With multiple sensors, other series can have different lengths or sampling times. Only the first series can be paired with `labels` by index. Timestamps are ISO 8601 strings without a UTC offset under the repository's Europe/Helsinki settings. If the window contains no readings or estimates, the response is `{"labels":[],"datasets":[]}`.

When a meter has two reports in the selected window, the response can also include `"fuel_consumption_l_per_hour": {"dryer-1": 30.0}`. The server considers samples from the cutoff through its current time and uses the two latest for each meter. It calculates `(new_count - old_count) × 0.00125 × 3600 / elapsed_seconds`. A drop in count suppresses that meter's estimate for the pair. An unchanged count yields zero. The field is omitted when no meter has an estimate and can appear with empty temperature and humidity data. It is available for both chart types.

The URL declarations and view implementations are in [kuivuri/urls.py](kuivuri/urls.py), [temps/urls.py](temps/urls.py), and [temps/views.py](temps/views.py). The simulator in [esp8266/fake_esp8266.py](esp8266/fake_esp8266.py) still uses `/api/`. Point it at `/temps/temps/api/` when using it with this URL configuration.

## Drying events

`GET /temps/api/drying-events/` returns `results`, `count`, `page`, and `num_pages`, with up to 25 events per page. Use `?page=2` to request the second page. The detail endpoint returns one event or HTTP 404 if the ID is unknown. Both GET endpoints work in demo mode.

Send an `application/json` object to create or replace an event in normal mode. The shipped settings use Europe/Helsinki local times. Send ISO 8601 date and time strings without a UTC offset.

| Input field | Value |
| --- | --- |
| `dryer_source` | Required dryer identifier, up to 100 characters. |
| `start_time` | Required local start time, such as `2026-09-10T08:15:00`. |
| `end_time` | Optional local end time, later than the start. Omit it or use `null` while drying is in progress. |
| `grain` | Optional grain name or batch identifier, up to 100 characters. |
| `ambient_sensor_source` | Optional outdoor sensor identifier as reported by the telemetry API. Defaults to `KUIVURI_AMBIENT_SENSOR_SOURCE` if configured. |
| `grain_moisture_start`, `grain_moisture_end` | Optional manually measured grain moisture as JSON numbers from 0 to 100 percent. |
| `notes` | Optional text. |

Final grain moisture requires an end time. Responses include all event fields, the numeric `id`, the calculated `duration_seconds`, and the read-only `ambient_temp_start` and `ambient_temp_end` temperatures in °C. On save, each ambient value comes from the most recent reading from the outdoor sensor at or before the boundary and no more than five minutes old. Missing measurements and the duration of an open event are `null`. A successful POST returns HTTP 201 with the detail URL in the `Location` header. A PUT returns HTTP 200 and uses the default or empty value for omitted optional inputs. Invalid input returns HTTP 400, and an unsupported content type returns HTTP 415.

Writes use the same application access as the browser forms and require Django CSRF protection. With default settings, GET the collection first to obtain a `csrftoken` cookie, then return the cookie and send its value in the `X-CSRFToken` header. For example, this script starts a batch on a local instance.

```sh
origin=http://localhost:8000
events_url="$origin/temps/api/drying-events/"
cookie_jar=$(mktemp)
curl -fsS -c "$cookie_jar" "$events_url" >/dev/null
csrf_token=$(awk '$6 == "csrftoken" {print $7}' "$cookie_jar")
curl -fsS -b "$cookie_jar" -H "X-CSRFToken: $csrf_token" \
  -H 'Content-Type: application/json' \
  --data '{"dryer_source":"dryer-1","grain":"Barley","start_time":"2026-09-10T08:15:00","ambient_sensor_source":"outside-1","grain_moisture_start":19.8}' \
  "$events_url"
rm -f "$cookie_jar"
```
