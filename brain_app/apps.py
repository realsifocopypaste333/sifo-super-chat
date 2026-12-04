import atexit
import os
import subprocess

from django.apps import AppConfig


class BrainAppConfig(AppConfig):
    name = 'brain_app'

    def ready(self):
        if os.environ.get('SIFO_STOP_SERVICES_ON_EXIT') == '1':
            atexit.register(self._stop_services)

    @staticmethod
    def _stop_services():
        script = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'sifo-services.sh',
        )
        try:
            subprocess.run(
                ['bash', script, 'stop'],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
        except Exception:
            pass
