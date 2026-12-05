<p align="center">
  <img src="../docs/images/cozmo-oss-header.png" alt="Cozmo con un nudo en su pantalla" width="480">
</p>

<h1 align="center">cozmo-oss</h1>

<p align="center">
  <a href="../README.md">English</a> | <b>Español</b>
</p>

<p align="center">
  <a href="#qué-hace">Caso de uso</a> ·
  <a href="#qué-tan-rápido-es">Velocidad</a> ·
  <a href="#instalación">Instalación</a> ·
  <a href="#primeros-pasos">Primeros pasos</a> ·
  <a href="../docs/engineering.md">Documentación</a>
</p>

[Cozmo](https://en.wikipedia.org/wiki/Cozmo) es un pequeño robot de juguete hecho por Anki, una
empresa que cerró en 2019 y se llevó su app con ella. cozmo-oss lo revive como asistente de voz que
corre en una Raspberry Pi (una computadora chiquita y barata). Decí "Cosmo", preguntá lo que quieras
y te mira, responde en voz alta en alrededor de un segundo y muestra cómo se siente con sus ojos.


## Cómo funciona

1. **Palabra de activación**: un reconocedor de voz que funciona sin internet en la Pi
   ([Vosk](https://alphacephei.com/vosk/)) escucha todo el tiempo esperando "Cosmo". Solo conoce
   esa palabra y algunas parecidas ("cosmos", "cosas"), así que una charla común no lo despierta.
2. **Escucha**: abre grandes los ojos, y su cámara encuentra tu cara (con el detector de caras
   YuNet) y mueve su cabeza para seguirte. La pregunta empieza tras 0,4 s de habla y termina tras
   1 s de silencio.
3. **Comprensión**: el reconocimiento de voz de Google pasa tu pregunta a texto, en español
   rioplatense, con hasta tres versiones de lo que dijiste.
4. **Respuesta**: el texto va a un modelo de lenguaje de IA, GPT-OSS 120B (un modelo abierto
   publicado por OpenAI), que corre gratis en los servidores de [Groq](https://groq.com). También
   recibe su personalidad (escrita en `brain/persona.md`), los últimos minutos de charla y las
   notas que le pediste que guarde. Si el modelo necesita datos actuales, la pregunta se vuelve a
   enviar con la búsqueda web activada. "¿Qué hora es?" lo responde la Pi misma.
5. **Voz y emociones**: cada respuesta termina con una palabra de ánimo (como "feliz") que elige
   una de sus expresiones; la voz sintética de Google, un poco más aguda, dice la respuesta por
   su parlante.

Detalles (arquitectura, elección de tecnologías, los problemas de hardware resueltos con
software, archivos y ajustes): [docs/engineering.md](../docs/engineering.md) (en inglés).

Cómo se construyó, paso a paso: [docs/timeline_es.md](../docs/timeline_es.md).

## Qué hace

- **Responde preguntas** en voz alta, en español rioplatense, en alrededor de un segundo.
- **Te mira**: encuentra tu cara con su cámara y te sigue mientras hablás.
- **Muestra cómo se siente** con ojos animados: feliz, triste, enojado, asustado, sorprendido y más.
- **Busca en la web** cuando no sabe algo, como noticias, precios o el clima.
- **Recuerda** los últimos minutos de charla y las notas que le pedís que guarde (diciendo
  "acordate que...").
- **Reacciona como una persona**: amable si sos amable, dolido si lo insultás, perdona si te disculpás.
- **Reacciona cuando lo tocan**: si lo levantás, se cae, lo sacudís o lo das vuelta.
- **Vive en tu escritorio**: mira a los costados, se duerme si no le hablás y se despierta cuando lo llamás.

## Qué tan rápido es

Medido en la Pi con preguntas reales; el programa registra cuánto tarda cada paso.

| Paso | Tiempo |
|---|---|
| Desde tu última palabra hasta que deja de escuchar | 1,0 s (el silencio que termina una pregunta) |
| Reconocimiento de voz de Google | 0,4–1,0 s |
| Respuesta del modelo de lenguaje (Groq, GPT-OSS 120B) | 0,4–0,8 s, de los cuales el modelo en sí 0,1–0,2 s |
| Voz de Google para la respuesta | ~0,5 s, generada mientras sus ojos cambian de ánimo |
| Frases fijas ("¡Bajame!", mensajes de error) | 0,002 s, pregrabadas |
| Preguntas que necesitan buscar en la web | 3–4 s |

Mientras se construía el proyecto, el paso de la IA bajó de unos 30 s en su primera versión a
2,3 s, y a unos 0,4 s después de pasar a Groq. Los tokens por pregunta bajaron de 1.000–1.200 a
unos 500–800 (los tokens son los pedazos de texto que lee y escribe un modelo de IA; los planes
gratuitos limitan cuántos podés usar).

## Limitaciones

- **Necesita internet.** Se probó correr todo en la Pi: en una Raspberry Pi 3B+ (1 GB de RAM)
  Whisper, un reconocedor de voz local, tardaba unos 40 s en transcribir una pregunta, y Piper,
  una voz sintética local, 12–30 s en decir una frase. Por
  eso escuchar, responder y hablar se hacen en la nube; en la Pi corren solo la palabra de
  activación, el seguimiento de caras y las animaciones.
- **Los planes gratuitos tienen límites.** El plan gratuito de Groq permite unas 1.000 consultas
  por día y 8.000 tokens por minuto. Una pregunta normal usa unos 500–800 tokens y una búsqueda
  web 4.000–10.000, así que la pregunta siguiente a una búsqueda puede esperar unos segundos. El
  reconocimiento de voz y la voz gratuitos de Google no publican cuotas y podrían cambiar o
  volverse más lentos sin aviso.
- **Elegir modelo es un compromiso.** Las primeras versiones usaban los modelos gratuitos de
  opencode (una herramienta de programación con IA): unas 40 preguntas por día, y modelos que
  desaparecían sin aviso. En Groq, GPT-OSS 20B (la versión chica) era rápido pero daba respuestas
  tontas, Qwen 3.8 27B (otro modelo abierto) sonaba natural pero a veces no tenía sentido, y GPT-OSS 120B fue el único que siempre tuvo sentido, con la misma velocidad. Solo los
  modelos GPT-OSS pueden buscar en la web en Groq, así que las búsquedas usan GPT-OSS 20B.
- **Las búsquedas web son caras.** La búsqueda de Groq siempre abre una página web completa, que
  es la mayor parte de los tokens, y no hay forma de evitarlo. Se probaron titulares de Google News
  traídos por la Pi, más baratos, pero erraban mucho en datos como precios. Un servicio de búsqueda dedicado
  sería más barato, pero necesita otra cuenta.
- **Todavía puede equivocarse.** El modelo a veces lee mal o inventa. La hora la responde la Pi
  misma, porque todos los modelos la decían mal.
- **La memoria es corta.** Recuerda los últimos minutos de charla (se olvidan al reiniciar) y hasta
  15 notas guardadas. Cada nota se envía con cada pregunta, así que cada una cuesta tokens.
- **El robot tiene sus mañas.** No se puede leer la posición de su brazo (las pequeñas paletas de
  montacargas que tiene adelante): PyCozmo, la biblioteca de Python que habla con él, siempre
  informa 0 mm. Además su motor queda duro. A veces se cae de su propio Wi-Fi: la Pi se reconecta en segundos, pero si
  se apaga solo hay que despertarlo a mano.
- **La palabra de activación está ajustada al español.** Palabras parecidas ("como", "cosas")
  causaban falsas activaciones, así que "como" ya no lo despierta, y un "Cozmo" murmurado puede
  pasar de largo.

## Instalación

Necesitás un **Cozmo de Anki** con su cargador, una **Raspberry Pi 3B+** o más nueva con
Raspberry Pi OS / Debian conectada a internet por **Ethernet** (su Wi-Fi se usa para Cozmo), un
**micrófono USB** (sirve el de una webcam; este armado usa una Logitech C925e) y una **clave de
API de Groq** gratuita (un código secreto que le permite al programa usar Groq) de
[console.groq.com](https://console.groq.com).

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
mismo nombre en `COZMO_WIFI` dentro de `run.sh`. `run.sh` revisa su Wi-Fi cada 15 s y lo reconecta
si se cae; para que pueda hacerlo sin contraseña, agregá esta regla de permisos del sistema
(polkit) para el usuario `pi`:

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
- **En otros idiomas**, salvo que cambies su archivo de personalidad, la voz y la palabra de
  activación.
- **Para leer la posición de su brazo.** PyCozmo la informa siempre como 0 mm en este robot.

## Créditos

Construido sobre [PyCozmo](https://github.com/zayfod/pycozmo) de Kaloyan Tenchov, la
implementación abierta del protocolo de Cozmo que hace posible todo esto, y sobre
[Vosk](https://alphacephei.com/vosk/), [OpenCV Zoo YuNet](https://github.com/opencv/opencv_zoo),
[Groq](https://groq.com) y [gTTS](https://github.com/pndurette/gTTS) (la voz sintética de Google
para Python). Cozmo fue creado por Anki; este proyecto no está afiliado a Anki ni a Digital Dream
Labs, la empresa que compró los robots de Anki. La imagen de arriba es una foto de
producto de Anki, editada para mostrar un nudo en su pantalla; el nudo es el logo de OpenAI, marca
registrada de OpenAI, que tampoco está afiliada a este proyecto.

## Licencia

MIT: ver [LICENSE](../LICENSE). Los modelos descargados mantienen sus propias licencias (modelos
de Vosk Apache 2.0, YuNet MIT) y no se incluyen en este repositorio.
