# Repository Guidelines

## Project Structure

- `kuivuri/` contains Django settings, root URL configurations, and the shared `templates/base.html`.
- `farm/` owns field, vehicle, and farm records. `temps/` owns dryer telemetry, charts, and drying events. `inventory/` owns the stock ledger, parts catalog, and stock movement services.
- App templates and migrations live with their apps. The shared stylesheet is `farm/static/farm/workspace.css`. Finnish translations live in `locale/fi/LC_MESSAGES/django.po`.
- `esp8266/` contains firmware and a Python sensor simulator. See [REST_API.md](REST_API.md) and [GRAIN_DRYER_IMPLEMENTATION.md](GRAIN_DRYER_IMPLEMENTATION.md) for device contracts.

## Local Development

Run commands from the repository root in an activated virtual environment.

- `python -m pip install Django==4.2.15 django-chartjs==2.3.0 python-decouple` installs the web dependencies.
- `python manage.py migrate` applies migrations. Run `python manage.py makemigrations <app>` after changing models and include the resulting migration.
- `python manage.py runserver localhost:8000` starts the normal development server.
- `python manage.py compilemessages -l fi` builds the Finnish catalog using GNU gettext. Run it before tests that check Finnish output.

Use `--settings=kuivuri.demo_settings` with `migrate`, `seed_demo`, and `runserver` to try the read-only demo on its separate SQLite database. See [DEMO.md](DEMO.md).

## Style and Testing

Use four spaces for Python indentation, `snake_case` for functions and fields, and `PascalCase` for classes. Follow nearby Django form, template, and URL naming patterns. Mark new user-facing strings for translation and update the Finnish catalog.

Use Django’s `TestCase` in app-local `test*.py` files with descriptive `test_*` method names. Run `python manage.py test` for the full suite or `python manage.py test temps` for dryer tests. When changing shared routes, check both normal and demo behavior. When changing telemetry, cover signature validation and retry behavior where relevant.

## Commits and Pull Requests

Use short, imperative commit subjects, following recent examples such as “Record signed dryer fuel telemetry.” In pull requests, summarize the change, list verification commands, and flag migrations, configuration, or API changes. Link relevant issues and include screenshots for visible UI changes. Keep `.env`, API secrets, and local SQLite databases out of commits.
