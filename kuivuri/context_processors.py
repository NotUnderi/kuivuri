from django.conf import settings


def site_mode(request):
    return {'demo_mode': settings.DEMO_MODE}
