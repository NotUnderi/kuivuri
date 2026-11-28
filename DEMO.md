# Run the Kuivuri demo

The demo uses the normal farm dashboard, dryer charts, drying event log, and inventory summary. It serves synthetic data anonymously, defaults to English, and has a **Suomi** language switch. The demo stores its data in `db.demo.sqlite3`, separate from the normal application's database. Its URL configuration exposes read views and the language switch.

## Start locally

From the repository root, install the web dependencies in your virtual environment. Install GNU gettext through your system package manager so that `msgfmt` is available.

```sh
python -m pip install Django==4.2.15 django-chartjs==2.3.0 python-decouple
python manage.py compilemessages -l fi
python manage.py migrate --settings=kuivuri.demo_settings
python manage.py seed_demo --settings=kuivuri.demo_settings
python manage.py runserver 127.0.0.1:8000 --insecure --settings=kuivuri.demo_settings
```

Open `http://127.0.0.1:8000/`. Use **Grain Dryer** for recent sensor readings and a sample estimate of **30 l/hour** for meter **DR-01** in the History chart. Open **Drying Events** from that page to see two completed batches and one in progress. Their ambient temperatures are derived from the **DR-02** outdoor sensor samples, which are spaced five minutes apart. Grain moisture values represent manual measurements in the sample batches. The event log and its [JSON endpoints](REST_API.md#drying-events) are read-only in demo mode. Use **Inventory** for sample stock balances. The demo requires no hardware or device API secret.

## Refresh and host

Run `python manage.py seed_demo --settings=kuivuri.demo_settings` again to refresh the last eight hours of sample telemetry and update the sample drying events. For a continuously available demo, schedule this command every five minutes and run one seeder at a time. Farm records and opening inventory entries are reused on repeat runs.

For a hosted preview, use a separate hostname and persistent volume for the demo database. Serve it over HTTPS with `DJANGO_SETTINGS_MODULE=kuivuri.demo_settings`, set `KUIVURI_DEMO_HOSTS` to the hostname and `KUIVURI_DEMO_SECRET_KEY` to a unique secret, and keep debug disabled. Build the Finnish catalog during deployment. Set `STATIC_ROOT` in the deployment settings and use `collectstatic` to publish the stylesheet through your static file server.

## Check both languages

```sh
python manage.py compilemessages -l fi
python manage.py test
```

The tests cover English and Finnish pages, the language cookie, Finnish decimal input, translated chart labels, read-only demo routes, and drying event creation, editing, and reseeding.
