import os

import logfire
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Logfire só envia com LOGFIRE_TOKEN. O Django não grava corpo nem cabeçalhos (onde vai o
# token de sessão), e os caminhos da API não têm dado pessoal.
logfire.configure(
    service_name="sotaque-core-api", send_to_logfire="if-token-present", console=False
)
logfire.instrument_django()
logfire.instrument_psycopg()

application = get_wsgi_application()
