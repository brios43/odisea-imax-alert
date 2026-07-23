"""
Bot de alerta: avisa por notificación push (ntfy.sh) cuando aparecen
funciones IMAX NUEVAS de "La Odisea" en IMAX Theatre (Norcenter).

CÓMO FUNCIONA
-------------
Pega directo a la API que usa el sitio para cargar los horarios de TODOS
los complejos Showcase (https://api.voyalcine.net/films/{FILM_ID}/tree/showcase)
y se queda solo con la sala "IMAX Theatre (Norcenter)" (un cine aparte del
Showcase Norcenter común, con su propio id).

Lo que este bot vigila es que aparezcan funciones NUEVAS que hoy no están
en la lista (ej. si el cine agrega más horarios o más días por demanda).
No verifica si quedan asientos libres en las funciones ya existentes: ese
dato no viene en esta API.

La primera vez que corre, guarda como "ya vistas" todas las funciones
IMAX que encuentra en ese momento SIN avisar (para no spamear con las
~80 que ya existen). De ahí en adelante, cada chequeo compara contra
lo guardado en STATE_FILE y avisa solo por las que sean nuevas.

ANTES DE CORRERLO
------------------
1. pip install -r requirements.txt
2. Instalá la app ntfy (iOS/Android, gratis) y suscribite a un tema tuyo,
   inventado y difícil de adivinar (ej. "odisea-juan-4kq81mz").
   Ojo: los temas de ntfy son públicos y sin contraseña — quien sepa el
   nombre puede leerlo y también publicar en él.
3. Exportá ese tema y corré el script en background:
   export NTFY_TOPIC="odisea-juan-4kq81mz"
   nohup python3 monitor_entradas_odisea.py > log.txt 2>&1 &

Este bot NO corta solo — sigue corriendo indefinidamente chequeando
por funciones nuevas. Cortalo con Ctrl+C o "pkill -f monitor_entradas_odisea".
"""

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

# ---------- CONFIGURÁ ESTO ----------
FILM_ID = 5875
HOUSE_ID = 3204  # Norcenter (Showcase Norcenter e IMAX Theatre comparten este ewaveId)
API_URL = f"https://api.voyalcine.net/films/{FILM_ID}/tree/showcase"
FILM_URL = f"https://entradas.todoshowcase.com/showcase/pelicula.aspx?filmid={FILM_ID}"
CHECK_INTERVAL_SECONDS = 300  # cada cuánto chequea (300 = 5 min)

# Tu tema de ntfy, vía variable de entorno (no lo hardcodees si vas a
# publicar el repo: cualquiera podría publicar notificaciones en él).
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "")
# -------------------------------------

NTFY_URL = f"https://ntfy.sh/{NTFY_TOPIC}"
CINEMA_NAME_KEYWORD = "imax"
STATE_FILE = Path.home() / ".odisea_imax_seen.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    )
}


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)


def obtener_funciones_imax(data: dict) -> dict[int, dict]:
    """Devuelve {performanceId: {"dia": ..., "hora": ..., "formato": ...}}
    para la sala IMAX de Norcenter, across todos los días."""
    funciones = {}
    for day, cinemas in data.get("days", {}).items():
        for cinema in cinemas:
            if cinema.get("ewaveId") != HOUSE_ID:
                continue
            if CINEMA_NAME_KEYWORD not in cinema.get("name", "").lower():
                continue
            for fmt in cinema.get("formats", []):
                for perf in fmt.get("performances", []):
                    funciones[perf["performanceId"]] = {
                        "dia": day,
                        "hora": perf["showTime"],
                        "formato": fmt.get("formatDescription", ""),
                    }
    return funciones


def cargar_vistas() -> set[int] | None:
    if STATE_FILE.exists():
        return set(json.loads(STATE_FILE.read_text()))
    return None


def guardar_vistas(ids: set[int]) -> None:
    STATE_FILE.write_text(json.dumps(sorted(ids)))


def enviar_notificacion(nuevas: list[dict]) -> None:
    detalle = "; ".join(f"{f['dia']} {f['hora']}" for f in nuevas)
    requests.post(
        NTFY_URL,
        data=f"¡Nuevas funciones IMAX de La Odisea en Norcenter! {detalle}".encode("utf-8"),
        headers={
            "Title": "🎬 Nueva función IMAX".encode("utf-8"),
            "Click": FILM_URL,
            "Priority": "urgent",
            "Tags": "movie_camera",
        },
        timeout=15,
    ).raise_for_status()

    log(f"Notificación push enviada ({len(nuevas)} función/es nueva/s).")


def chequear(vistas: set[int]) -> set[int]:
    resp = requests.get(API_URL, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    funciones = obtener_funciones_imax(resp.json())

    nuevas_ids = set(funciones) - vistas
    if nuevas_ids:
        nuevas = [funciones[i] for i in nuevas_ids]
        log(f"¡{len(nuevas)} función/es IMAX nueva/s detectada/s!")
        enviar_notificacion(nuevas)
    else:
        log(f"Sin funciones IMAX nuevas ({len(funciones)} conocidas).")

    return vistas | set(funciones)


def main() -> None:
    if not NTFY_TOPIC:
        sys.exit(
            "Falta la variable de entorno NTFY_TOPIC.\n"
            'Ejemplo: export NTFY_TOPIC="odisea-juan-4kq81mz"\n'
            "Suscribite a ese mismo tema en la app ntfy para recibir los avisos."
        )

    log(f"Arrancó el monitoreo de funciones IMAX nuevas: {FILM_URL}")
    log(f"Chequeando cada {CHECK_INTERVAL_SECONDS} segundos...")

    vistas = cargar_vistas()
    if vistas is None:
        try:
            resp = requests.get(API_URL, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            vistas = set(obtener_funciones_imax(resp.json()))
            guardar_vistas(vistas)
            log(f"Primera corrida: baseline de {len(vistas)} funciones IMAX ya existentes guardada, sin avisar por esas.")
        except requests.RequestException as e:
            log(f"Error de red en la carga inicial, reintento en el próximo ciclo: {e}")
            vistas = set()

    while True:
        time.sleep(CHECK_INTERVAL_SECONDS)
        try:
            vistas = chequear(vistas)
            guardar_vistas(vistas)
        except requests.RequestException as e:
            log(f"Error de red, reintento en el próximo ciclo: {e}")


if __name__ == "__main__":
    main()
