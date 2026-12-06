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

[Cozmo](https://en.wikipedia.org/wiki/Cozmo) es un robot de juguete chiquito hecho por Anki. Anki
cerró en 2019 y se llevó su app. cozmo-oss lo convierte en un asistente de voz que corre en una
Raspberry Pi, una computadora chiquita y barata. Decís "Cosmo" y preguntás lo que quieras, en español o en
inglés. Te mira, responde en voz alta en tu idioma en un segundo y te muestra su ánimo con los ojos.


## Cómo funciona

1. **Palabra de activación**: [Vosk](https://alphacephei.com/vosk/), un reconocedor de voz que
   corre sin internet en la Pi, espera que digas "Cosmo". Conoce esa palabra y algunas parecidas
   ("cosmos", "cosas"), así que una charla común no lo despierta.
2. **Escucha**: abre grandes los ojos. Su cámara encuentra tu cara con el detector YuNet y él gira
   la cabeza para seguirte. Tu pregunta empieza tras 0,4 s de habla y termina tras 1 s de silencio.
3. **Comprensión**: el reconocimiento de voz de Google pasa tu pregunta a texto dos veces a la vez,
   en español rioplatense y en inglés. Palabras comunes como "qué" o "the" eligen el idioma, y él
   responde en ese.
4. **Respuesta**: la Pi manda el texto a GPT-OSS 120B, un modelo de IA abierto de OpenAI, que corre
   gratis en los servidores de [Groq](https://groq.com). La Pi suma su personalidad
   (`brain/persona.md`), los últimos minutos de charla y las notas que le pediste que guarde. Si el
   modelo necesita datos actuales, la Pi vuelve a preguntar con la búsqueda web activada. "¿Qué
   hora es?" lo responde la Pi.
5. **Voz y emociones**: el modelo termina cada respuesta con una palabra de ánimo, como "feliz",
   que elige la expresión de sus ojos. La voz sintética de Google, un poco más aguda, la dice por
   su parlante.

Arquitectura, elección de tecnologías, los problemas de hardware resueltos con software, archivos
y ajustes: [docs/engineering.md](../docs/engineering.md) (en inglés).

Cómo se construyó, paso a paso: [docs/timeline_es.md](../docs/timeline_es.md).

## Qué hace

- **Responde preguntas** en voz alta, en español rioplatense o en inglés, en un segundo.
- **Te mira**: encuentra tu cara con su cámara y te sigue mientras hablás.
- **Muestra su ánimo** con ojos animados: feliz, triste, enojado, asustado, sorprendido y más.
- **Busca en la web** noticias, precios o el clima.
- **Recuerda** los últimos minutos de charla y las notas que le pedís con "acordate que...".
- **Reacciona como una persona**: amable si sos amable, dolido si lo insultás, perdona si te
  disculpás.
- **Reacciona cuando lo agarrás**: si lo levantás, se te cae, lo sacudís o lo das vuelta.
- **Vive en tu escritorio**: mira a los costados, se duerme si no le hablás y se despierta cuando
  lo llamás.

## Qué tan rápido es

Los tiempos salen de preguntas reales en la Pi; el programa registra cada paso.

| Paso | Tiempo |
|---|---|
| Desde tu última palabra hasta que deja de escuchar | 1,0 s (el silencio que termina una pregunta) |
| Reconocimiento de voz de Google | 0,4–1,0 s |
| Respuesta del modelo de lenguaje (Groq, GPT-OSS 120B) | 0,4–0,8 s, de los cuales el modelo en sí 0,1–0,2 s |
| Voz de Google para la respuesta | ~0,5 s, generada mientras sus ojos cambian de ánimo |
| Frases fijas ("¡Bajame!", mensajes de error) | 0,002 s, pregrabadas |
| Preguntas que necesitan buscar en la web | 3–4 s |

En la primera versión el paso de la IA tardaba unos 30 s. Bajó a 2,3 s y después a unos 0,4 s en
Groq. Cada pregunta pasó de 1.000–1.200 tokens a 500–800. Los tokens son los pedazos de texto que
lee y escribe un modelo de IA, y los planes gratuitos limitan cuántos podés usar.

## Limitaciones

- **Necesita internet.** El primer plan corría todo en una Raspberry Pi 3B+ (1 GB de RAM). Whisper, un
  reconocedor de voz local, tardaba unos 40 s en transcribir una pregunta. Piper, una voz
  sintética local, tardaba 12–30 s por frase. Por eso escuchar, responder y hablar pasan en la
  nube, y la Pi se ocupa de la palabra de activación, el seguimiento de caras y las animaciones.
- **Los planes gratuitos tienen límites.** El plan gratuito de Groq permite unas 1.000 consultas
  por día y 8.000 tokens por minuto. Una pregunta normal usa 500–800 tokens y una búsqueda web
  4.000–10.000, así que la pregunta siguiente a una búsqueda puede esperar unos segundos. Google no
  publica cuotas de su reconocimiento de voz y su voz gratuitos, y puede cambiarlos o hacerlos más
  lentos sin aviso.
- **Elegir modelo es un compromiso.** Las primeras versiones usaban los modelos gratuitos de
  opencode, una herramienta de programación con IA: unas 40 preguntas por día, y modelos que
  desaparecían sin aviso. En Groq, GPT-OSS 20B (la versión chica) era rápido pero daba respuestas
  tontas. Qwen 3.8 27B, otro modelo abierto, sonaba natural pero a veces no tenía sentido. GPT-OSS
  120B tuvo sentido en todas las pruebas, con la misma velocidad. Groq deja buscar en la web solo a
  los modelos GPT-OSS, así que las búsquedas usan GPT-OSS 20B.
- **Las búsquedas web son caras.** La búsqueda de Groq abre una página web completa, que se come
  la mayor parte de los tokens, y Groq no tiene un ajuste para evitarlo. Los titulares de Google
  News traídos por la Pi, más baratos, erraban feo en precios. Un servicio de búsqueda
  dedicado costaría menos y necesita otra cuenta.
- **Puede equivocarse.** El modelo a veces entiende mal o inventa. La Pi responde la hora porque
  todos los modelos probados la decían mal.
- **La memoria es corta.** Guarda los últimos minutos de charla hasta que se reinicia, y hasta 15
  notas. La Pi manda todas las notas con cada pregunta, así que cada nota cuesta tokens.
- **El robot tiene sus mañas.** PyCozmo, la biblioteca de Python que habla con él, marca su brazo
  (las paletas de montacargas que tiene adelante) en 0 mm, y su motor queda duro. A veces se cae de
  su propio Wi-Fi. La Pi lo reconecta en segundos, pero si se apaga solo tenés que despertarlo a
  mano.
- **La palabra de activación está ajustada al español.** Palabras parecidas ("como", "cosas") lo
  despertaban sin querer. "Como" ya no lo despierta, y puede no escuchar un "Cosmo" murmurado.

## Instalación

Necesitás:

- un **Cozmo de Anki** con su cargador;
- una **Raspberry Pi 3B+** o más nueva con Raspberry Pi OS / Debian, conectada por **Ethernet**
  (Cozmo ocupa su Wi-Fi);
- un **micrófono USB** (sirve el de una webcam; este armado usa una Logitech C925e);
- una **clave de API de Groq** gratuita, el código secreto que le permite al programa usar Groq,
  de [console.groq.com](https://console.groq.com).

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

Poné a Cozmo en su cargador y subí y bajá su brazo. Su pantalla muestra el nombre de su red
(`Cozmo_XXXXXX`) y la contraseña. Después:

```bash
sudo nmcli dev wifi connect Cozmo_XXXXXX password <la-de-su-pantalla>
sudo nmcli con modify Cozmo_XXXXXX 802-11-wireless.powersave 2
```

La segunda línea apaga el ahorro de energía del Wi-Fi, que lo desconectaba. Poné el mismo nombre
en `COZMO_WIFI` dentro de `run.sh`. `run.sh` revisa su Wi-Fi cada 15 s y lo reconecta. Para que
pueda reconectarlo sin contraseña, agregá esta regla de polkit (un permiso del sistema) para el
usuario `pi`:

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

La clave vive en `~/.groq_key` en la Pi y queda fuera del repositorio. Buscá tu micrófono con
`arecord -L` y ponelo en `MIC_DEVICE` dentro de `cozmo.py` (por ejemplo `plughw:C925e`). `run.sh`
sube al máximo la ganancia del micrófono de la webcam; cambiá esa línea si usás otro.

## Primeros pasos

Corrélo en primer plano:

```bash
~/cozmo-venv/bin/python -u ~/cozmo/cozmo.py
```

Cuando muestre `listening: say "cosmo"`, decí *"Cosmo, ¿cuál es la capital de Francia?"*. Después
probá *"Cosmo, ¿cómo estás?"*, *"Cosmo, buscá en Google el precio del oro"*, *"Cosmo, acordate
que me llamo Ana"* o levantalo.

Para que arranque cada vez que prendés la Pi:

```bash
(crontab -l 2>/dev/null; echo '@reboot $HOME/cozmo/run.sh') | crontab -
```

El registro está en `~/cozmo.log`. Después de cambiar el código, cerrá solo el proceso de Python
(`pkill -f "[c]ozmo/cozmo.py"`) y `run.sh` lo vuelve a arrancar en 5 s. La Pi lee
`brain/persona.md`, su personalidad, en cada pregunta, así que tus cambios rigen desde la próxima
respuesta.

## Cuándo no usarlo

- **Sin internet.** El reconocimiento de voz, las respuestas y su voz natural necesitan internet.
  Sin conexión dice sus frases pregrabadas con una voz de respaldo robótica.
- **Para muchas búsquedas web seguidas.** El plan gratuito de Groq permite 8.000 tokens por
  minuto y una búsqueda usa 4.000–10.000, así que la pregunta siguiente puede esperar unos
  segundos.
- **En otros idiomas que no sean español o inglés**, salvo que cambies su archivo de
  personalidad, las voces y los idiomas del reconocimiento de voz.
- **Para leer la posición de su brazo.** PyCozmo marca 0 mm en este robot.

## Créditos

cozmo-oss se apoya en [PyCozmo](https://github.com/zayfod/pycozmo) de Kaloyan Tenchov, la
implementación abierta del protocolo de Cozmo, y en [Vosk](https://alphacephei.com/vosk/),
[OpenCV Zoo YuNet](https://github.com/opencv/opencv_zoo), [Groq](https://groq.com) y
[gTTS](https://github.com/pndurette/gTTS) (la voz sintética de Google para Python). Anki creó a
Cozmo. Este proyecto no tiene relación con Anki ni con Digital Dream Labs, la empresa que compró
los robots de Anki. La imagen de arriba es una foto de producto de Anki, editada para mostrar un
nudo en su pantalla. El nudo es el logo de OpenAI, marca registrada de OpenAI, que tampoco tiene
relación con este proyecto.

## Licencia

MIT: ver [LICENSE](../LICENSE). Los modelos descargados mantienen sus propias licencias (modelos
de Vosk Apache 2.0, YuNet MIT) y este repositorio no los incluye.
