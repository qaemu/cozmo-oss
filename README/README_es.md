<h1 align="center">cosmo-oss</h1>

<p align="center">
  El robot Cozmo de Anki, discontinuado, convertido en un asistente de voz con personalidad que habla en español y corre en una Raspberry Pi.
</p>

<p align="center">
  <a href="../README.md">English</a> | <b>Español</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.13-3776ab" alt="Python 3.13">
  <img src="https://img.shields.io/badge/Raspberry%20Pi-3B%2B-c51a4a" alt="Raspberry Pi 3B+">
  <a href="../LICENSE"><img src="https://img.shields.io/badge/licencia-MIT-blue" alt="Licencia MIT"></a>
</p>

<p align="center">
  <a href="#instalación">Instalación</a> ·
  <a href="#primeros-pasos">Primeros pasos</a> ·
  <a href="#qué-tan-rápido-es">Velocidad</a> ·
  <a href="#cronología">Cronología</a> ·
  <a href="../docs/engineering.md">Documentación</a>
</p>

Anki cerró en 2019 y la app de Cozmo desapareció con ella. Este proyecto le da un cerebro nuevo en
una Raspberry Pi 3B+ que hace de puente entre su propio Wi-Fi e internet. Le decís "Cosmo" y gira
la cabeza para encontrar tu cara, te sigue con la mirada mientras hablás, piensa (una rueda de
puntos girando en su pantalla), contesta en voz alta en alrededor de un segundo y muestra cómo se
siente con sus propios ojos animados. Busca en la web cuando no sabe algo, recuerda lo que le
pedís, protesta cuando lo levantás y se queda dormido cuando no le das bola. No hace falta dejar
prendido ningún teléfono, app ni computadora.

<p align="center">
  <img src="../docs/images/cozmo-oss-front.png" alt="Cozmo de frente, con un logo de nudo en su pantalla dibujado con sus propias líneas azules" width="640">
  <br>
  <sub>La cara de Cozmo con el nudo de GPT-OSS en su pantalla, dibujado con las mismas líneas azules que sus ojos.</sub>
</p>

## Qué tan rápido es

Medido en la Pi con preguntas reales; cada respuesta deja una línea de tiempos como estas.

| Paso | Tiempo |
|---|---|
| Desde tu última palabra hasta que deja de escuchar | 1,0 s (el silencio que termina una pregunta) |
| Reconocimiento de voz de Google | 0,4–1,0 s |
| Respuesta del modelo de lenguaje (Groq, GPT-OSS 120B) | 0,4–0,8 s, de los cuales el modelo en sí 0,1–0,2 s |
| Voz de Google para la respuesta | ~0,5 s, generada mientras sus ojos cambian de ánimo |
| Frases fijas ("¡Bajame!", mensajes de error) | 0,002 s, pregrabadas |
| Preguntas que necesitan buscar en la web | 3–4 s |

A lo largo del proyecto, el paso de la IA bajó de unos 30 s (primera versión) a 2,3 s, y a unos
0,4 s después de pasar a Groq. Los tokens por pregunta bajaron de 1.000–1.200 a unos 500–800.

## Instalación

Necesitás un **Cozmo de Anki** con su cargador, una **Raspberry Pi 3B+** o más nueva con
Raspberry Pi OS / Debian conectada a internet por **Ethernet** (su Wi-Fi se usa para Cozmo), un
**micrófono USB** (sirve el de una webcam; este armado usa una Logitech C925e) y una **clave de
API de Groq** gratuita de [console.groq.com](https://console.groq.com).

Paquetes del sistema, código y entorno de Python:

```bash
sudo apt update && sudo apt install -y python3-venv espeak-ng flac alsa-utils git
git clone https://github.com/qaemu/cozmo-oss.git ~/cozmo
python3 -m venv ~/cozmo-venv
~/cozmo-venv/bin/pip install -r ~/cozmo/requirements.txt
```

Modelos (palabra de activación y detector de caras):

```bash
mkdir -p ~/cozmo/models && cd ~/cozmo/models
wget https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip
unzip vosk-model-small-es-0.42.zip && rm vosk-model-small-es-0.42.zip
wget https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
```

### Conectarse al Wi-Fi de Cozmo

Poné a Cozmo en su cargador y subí y bajá su brazo: en su pantalla aparece el nombre de su red
(`Cozmo_XXXXXX`) y la contraseña. Después:

```bash
sudo nmcli dev wifi connect Cozmo_XXXXXX password <la-de-su-pantalla>
sudo nmcli con modify Cozmo_XXXXXX 802-11-wireless.powersave 2
```

La segunda línea apaga el ahorro de energía del Wi-Fi, que hacía que se desconectara. Poné el
mismo nombre en `COZMO_WIFI` dentro de `run.sh`, y dejá que el usuario `pi` maneje la red para que
el vigilante pueda reconectarla:

```bash
sudo tee /etc/polkit-1/rules.d/50-pi-network.rules > /dev/null <<'EOF'
polkit.addRule(function(action, subject) {
    if (action.id.indexOf("org.freedesktop.NetworkManager.") == 0 && subject.user == "pi") {
        return polkit.Result.YES;
    }
});
EOF
```

### Clave y micrófono

```bash
read -rsp "Clave de Groq: " k && printf %s "$k" > ~/.groq_key && chmod 600 ~/.groq_key && echo
```

La clave queda en `~/.groq_key` en la Pi y nunca entra al repositorio. Buscá tu micrófono con
`arecord -L` y ponelo en `MIC_DEVICE` dentro de `cozmo.py` (por ejemplo `plughw:C925e`); `run.sh`
sube al máximo la ganancia del micrófono de la webcam, así que ajustá esa línea si usás otro.

## Primeros pasos

Corrélo en primer plano:

```bash
~/cozmo-venv/bin/python -u ~/cozmo/cozmo.py
```

Cuando muestre `listening: say "cosmo"`, decí *"Cosmo, ¿cuál es la capital de Francia?"*. Después
probá *"Cosmo, ¿cómo estás?"*, *"Cosmo, buscá en Google el precio del oro"*, *"Cosmo, acordate
que me llamo Ana"* o levantalo.

Para que arranque solo cada vez que se prende la Pi:

```bash
(crontab -l 2>/dev/null; echo '@reboot $HOME/cozmo/run.sh') | crontab -
```

El registro está en `~/cozmo.log`. Después de cambiar el código, cerrá solo el proceso de Python
(`pkill -f "[c]ozmo/cozmo.py"`): `run.sh` lo vuelve a arrancar en 5 s. Su personalidad está en
`brain/persona.md`, que se lee en cada pregunta: editalo y la próxima respuesta ya lo usa.

## Cuándo no usarlo

- **Sin internet.** El reconocimiento de voz, las respuestas y su voz natural son en línea; sin
  conexión solo dice sus frases pregrabadas, con una voz de respaldo robótica.
- **Para muchas búsquedas web seguidas.** El plan gratuito de Groq permite 8.000 tokens por
  minuto y una búsqueda usa 4.000–10.000, así que la pregunta siguiente a una búsqueda puede
  esperar unos segundos.
- **En otros idiomas**, salvo que cambies las instrucciones, la voz y la palabra de activación.
- **Para leer la posición de su brazo.** PyCozmo la informa siempre como 0 mm en este robot.

## Cómo funciona

1. **Palabra de activación**: Vosk (modelo pequeño en español) con una gramática mínima,
   "cosmo" más palabras parecidas que absorben falsas alarmas, escucha todo el tiempo en la Pi.
2. **Escucha**: abre grandes los ojos, la conexión con Groq se abre en segundo plano y su cámara
   (detector de caras YuNet) mueve su cabeza para seguir tu cara. La pregunta empieza tras 0,4 s
   de habla y termina tras 1 s de silencio.
3. **Comprensión**: el reconocimiento de voz de Google (es-AR) devuelve hasta tres versiones.
4. **Respuesta**: GPT-OSS 120B en Groq, con su personalidad, los últimos minutos de charla y las
   notas guardadas. Si pide buscar, la pregunta vuelve a salir con la búsqueda web de Groq.
   "Qué hora es" se responde en la Pi, sin modelo.
5. **Voz y emociones**: la palabra de ánimo de la respuesta se convierte en una de sus
   expresiones; la voz de Google, un poco más aguda, suena en su parlante.

Detalles (arquitectura, elección de tecnologías, los problemas de hardware resueltos con
software, archivos y ajustes): [docs/engineering.md](../docs/engineering.md) (en inglés).

## Cronología

1. **Prueba de concepto (semana 1).** Cozmo manejado desde una Mac, con opencode como IA. Pasó a
   repartirse entre Mac y Pi, y después a **la Pi sola**, para no depender de ninguna computadora
   personal prendida.
2. **Oído.** Micrófono de webcam en la Pi, palabra de activación Vosk ajustada al "cosmo"
   argentino.
3. **Primera voz y pantalla.** Voz de espeak. El modelo dibujaba pixel art de 128×32 para cada
   respuesta, reemplazado después por emoji, banderas y textos.
4. **El bug de la voz muda.** Rastreado hasta los reenvíos de la imagen de pantalla 30 veces por
   segundo y resuelto con el filtro de envíos.
5. **Seguimiento de caras.** Los clasificadores Haar reemplazados por YuNet.
6. **Mejor oído.** La transcripción solo con Vosk y Whisper (demasiado lento) reemplazados por el
   reconocimiento de voz de Google.
7. **Velocidad y confiabilidad.** Servicio de IA en segundo plano con precalentamiento, API HTTP
   en lugar de línea de comandos (4,7 s → 2,3 s), vigilantes, reconexión automática.
8. **Internet.** Una herramienta de búsqueda que se colgaba, después páginas de DuckDuckGo (16.000
   tokens por búsqueda), después titulares de Google News traídos por la Pi (~300 tokens).
9. **Sus propios ojos.** Las expresiones procedurales de PyCozmo, ajustadas para parecerse a su
   app, transformándose de una cara a otra. Se quitaron imágenes y textos; sus ojos son su única
   pantalla.
10. **Una voz de verdad.** Se probaron Piper (demasiado lento) y MBROLA; se eligió Google TTS.
11. **Personalidad.** Instrucciones con su historia (sabe que es un robot de Anki revivido), notas
    de memoria, reacciones a que lo toquen.
12. **Paso a Groq (23 nov).** Se quitó el intermediario opencode: de 2–3 s a ~0,6 s por respuesta,
    menos de la mitad de tokens, ~25× la cuota gratuita. Modelo elegido con pruebas lado a lado
    (GPT-OSS 20B → Qwen 3.8 → GPT-OSS 120B). Búsqueda web real con la herramienta de Groq.
13. **Pulido.** Rueda de "pensando", miradas de reojo, animaciones de sueño con respiración,
    frases fijas pregrabadas, reacciones humanas con memoria de corto plazo, reglas de dignidad,
    palabras de ánimo en vez de emoji, un candado para que las animaciones nunca se pisen.
14. **Mantenerlo despierto (5 dic).** La cabeza sigue tu cara mientras escucha, se quitaron las
    falsas activaciones con "como", se desactivó el ahorro de energía del Wi-Fi, vigilante de
    conexión cada 5 s.

## Créditos

Construido sobre [PyCozmo](https://github.com/zayfod/pycozmo) de Kaloyan Tenchov, la
implementación abierta del protocolo de Cozmo que hace posible todo esto, y sobre
[Vosk](https://alphacephei.com/vosk/), [OpenCV Zoo YuNet](https://github.com/opencv/opencv_zoo),
[Groq](https://groq.com) y [gTTS](https://github.com/pndurette/gTTS). Cozmo fue creado por Anki;
este proyecto no está afiliado a Anki ni a Digital Dream Labs. La imagen de arriba es una foto de
producto de Anki, editada para mostrar un nudo en su pantalla; el nudo es el logo de OpenAI, marca
registrada de OpenAI, que tampoco está afiliada a este proyecto.

## Licencia

MIT: ver [LICENSE](../LICENSE). Los modelos descargados mantienen sus propias licencias (modelos
de Vosk Apache 2.0, YuNet MIT) y no se incluyen en este repositorio.
