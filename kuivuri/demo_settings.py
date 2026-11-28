import os

from django.core.exceptions import ImproperlyConfigured

from .settings import *


DEMO_MODE = True
DRYER_AMBIENT_SENSOR_SOURCE = 'DR-02'
ROOT_URLCONF = 'kuivuri.demo_urls'
DEBUG = os.environ.get('KUIVURI_DEMO_DEBUG') == '1'
ALLOWED_HOSTS = os.environ.get('KUIVURI_DEMO_HOSTS', 'localhost,127.0.0.1').split(',')
SECRET_KEY = os.environ.get('KUIVURI_DEMO_SECRET_KEY', 'django-insecure-local-demo-key')
LANGUAGE_COOKIE_NAME = 'kuivuri_demo_language'

live_database = DATABASES['default']['NAME']
DEMO_DATABASE = BASE_DIR / 'db.demo.sqlite3'
if DEMO_DATABASE.resolve() == live_database.resolve() or (
    DEMO_DATABASE.exists() and live_database.exists() and DEMO_DATABASE.samefile(live_database)
):
    raise ImproperlyConfigured('The demo database must be separate from the live database.')

DATABASES = {
    'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': DEMO_DATABASE},
}
