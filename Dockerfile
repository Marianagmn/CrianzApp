# Imagen de CrianzApp: Python 3.12 slim, dependencias con hashes y usuario sin privilegios.
# Construir y arrancar: docker compose up --build (ver README).

# python:3.12-slim (3.12.16), fijada por digest para que la construcción sea reproducible.
FROM python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Usuario y grupo de sistema, sin shell ni contraseña.
RUN groupadd --system --gid 10001 crianzapp \
 && useradd --system --uid 10001 --gid crianzapp --no-create-home --shell /usr/sbin/nologin crianzapp

# Solo el runtime (sin herramientas de desarrollo), verificado contra los hashes del lockfile.
COPY requirements.txt ./
RUN python -m pip install --require-hashes -r requirements.txt

# El código queda como root y solo lectura para el usuario de la app.
COPY gunicorn.conf.py alembic.ini ./
COPY migrations/ ./migrations/
COPY src/ ./src/
# Almacén de recursos subidos (S5): fuera de la raíz web; en compose lo cubre un volumen propio,
# porque el resto del sistema de archivos del contenedor es de solo lectura.
RUN install -d -m 0700 -o crianzapp -g crianzapp /var/lib/crianzapp/archivos

USER crianzapp:crianzapp
EXPOSE 8000

# Comprobar también conexión y esquema en /health/ready.
# Envía como Host el primer host permitido: la app rechaza (400) cualquier otro.
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import os, sys, urllib.request as u; h = (os.environ.get('CRIANZAPP_HOSTS_PERMITIDOS') or 'localhost').split(',')[0].strip(); sys.exit(0 if u.urlopen(u.Request('http://127.0.0.1:'+os.environ.get('PORT', '8000')+'/health/ready', headers={'Host': h}), timeout=3).status == 200 else 1)"]

CMD ["gunicorn", "--config", "gunicorn.conf.py", "crianzapp:create_app()"]
