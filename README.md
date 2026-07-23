# Bot de alerta — funciones IMAX de "La Odisea" (Showcase Norcenter)

Te avisa por notificación push en el celular cuando el cine **agrega funciones
IMAX nuevas** de *La Odisea* en el IMAX Theatre de Norcenter (Buenos Aires).

Un script de Python de ~150 líneas, sin dependencias más allá de `requests`.

## Qué hace (y qué NO hace)

- ✅ Detecta **funciones/horarios nuevos** que hoy no están en la grilla.
- ❌ **No** avisa si se liberan asientos en una función que ya existe. Ese dato
  no viene en la API que consulta, así que no hay forma de saberlo desde acá.
- ❌ **No** avisa cuando una función *desaparece* de la grilla. Solo mira altas.

Cada 5 minutos consulta la API que usa el propio sitio de Showcase
(`api.voyalcine.net/films/{FILM_ID}/tree/showcase`) y se queda solo con la sala
IMAX de Norcenter. Compara los `performanceId` contra los que ya vio y notifica
por [ntfy.sh](https://ntfy.sh) si aparece alguno nuevo.

## Setup

### 1. Instalá la app de notificaciones

Bajá **ntfy** (gratis, [iOS](https://apps.apple.com/app/ntfy/id1625396347) y
[Android](https://play.google.com/store/apps/details?id=io.heckel.ntfy)).
Abrila → "+" → suscribite a un tema inventado por vos, largo y difícil de
adivinar, por ejemplo `odisea-juan-4kq81mz`.

> ⚠️ Los temas de ntfy son **públicos y sin contraseña**: cualquiera que sepa el
> nombre puede leerlo y también publicar en él. Por eso conviene un nombre
> aleatorio, y por eso el tema **no** está hardcodeado en el código.

### 2. Instalá la dependencia

```bash
pip3 install -r requirements.txt
```

### 3. Corrélo

```bash
export NTFY_TOPIC="odisea-juan-4kq81mz"   # el mismo tema del paso 1
nohup python3 monitor_entradas_odisea.py > log.txt 2>&1 &
```

Queda corriendo indefinidamente. Para ver qué está haciendo:

```bash
tail -f log.txt
```

Para frenarlo:

```bash
pkill -f monitor_entradas_odisea.py
```

## Cosas que conviene saber

- **La primera corrida no notifica nada.** Guarda como "ya vistas" las ~80
  funciones que existen en ese momento (baseline) en `~/.odisea_imax_seen.json`,
  para no spamearte. A partir de ahí avisa solo por las nuevas. Si querés
  resetear y empezar de cero, borrá ese archivo.
- **La compu tiene que estar despierta.** Si se suspende, el bot deja de
  chequear hasta que vuelva. En el log se nota como un hueco de tiempo.
- **Es un script suelto, no un servicio.** Si reiniciás la máquina hay que
  volver a levantarlo a mano. En macOS se puede envolver en un `launchd` plist
  y en Linux en una unit de systemd, pero eso no está incluido acá.
- **Si la peli cambia de ID** (`FILM_ID = 5875`) o el cine de `HOUSE_ID = 3204`,
  el bot va a loguear "0 conocidas" para siempre sin avisar de nada. Ahí hay que
  sacar los IDs nuevos mirando las requests que hace la web.

## Adaptarlo a otra peli / otro cine

Todo está arriba de `monitor_entradas_odisea.py`:

| Variable | Qué es |
|---|---|
| `FILM_ID` | ID de la película en el sistema de Showcase (5875 = La Odisea) |
| `HOUSE_ID` | `ewaveId` del complejo (3204 = Norcenter) |
| `CINEMA_NAME_KEYWORD` | Filtro por nombre de sala (`"imax"`) |
| `CHECK_INTERVAL_SECONDS` | Cada cuánto chequea (300 = 5 min) |
| `NTFY_TOPIC` (env) | Tu canal de notificaciones |

Para sacar los IDs: abrí la ficha de la película en
`entradas.todoshowcase.com`, mirá la pestaña Network del navegador y buscá la
llamada a `api.voyalcine.net`. El `filmid` está en la URL de la página; el
`ewaveId` de cada complejo viene en el JSON de la respuesta.

## Descargo

Proyecto personal, sin relación con Showcase ni con ntfy. Usa una API pública no
documentada que puede cambiar o dejar de funcionar en cualquier momento. El
intervalo de 5 minutos es deliberadamente conservador — no lo bajes a algo que
haga ruido en su infraestructura.

## Licencia

MIT — ver [LICENSE](LICENSE).
