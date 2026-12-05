# Cronología

Cómo se armó cozmo-oss, en orden, entre noviembre y diciembre de 2026. Volver al
[README](../README/README_es.md).

1. **Prueba de concepto (mediados de noviembre).** Al principio una Mac manejaba a Cozmo, con
   opencode (una herramienta de programación con IA) como cerebro. Después una Mac y una Raspberry
   Pi se repartieron el trabajo, y al final **la Pi quedó sola**, para no depender de ninguna
   computadora personal prendida.
2. **Oído.** El micrófono de una webcam se conectó a la Pi, y Vosk, un reconocedor de voz que
   funciona sin internet, escuchaba la palabra de activación ("Cosmo"), ajustado a cómo se dice su
   nombre en Argentina.
3. **Primera voz y pantalla.** Hablaba con espeak, una voz sintética robótica. Para cada respuesta
   la IA dibujaba una imagen de 128×32 píxeles para su pantalla; después la reemplazaron emoji,
   banderas y textos cortos.
4. **El bug de la voz muda.** Su voz se cortaba. La biblioteca del robot reenviaba la imagen de
   pantalla 30 veces por segundo, y las imágenes detalladas tapaban el sonido. Un filtro que
   reenvía una imagen sin cambios una vez por segundo lo resolvió.
5. **Seguimiento de caras.** El detector de caras viejo de OpenCV (clasificadores Haar) no veía
   caras de perfil. Lo reemplazó YuNet, un detector de caras chico basado en redes neuronales.
6. **Mejor oído.** Vosk solo transcribía mal las preguntas, y Whisper (un reconocedor de voz
   local) tardaba unos 40 s por pregunta en la Pi. El reconocimiento de voz de Google reemplazó a
   los dos.
7. **Velocidad y confiabilidad.** opencode quedó corriendo en segundo plano, precalentado, y la Pi
   lo llamaba por su interfaz web en lugar de arrancar un programa nuevo cada vez (4,7 s → 2,3 s
   por respuesta). Nuevos controles reinician lo que se cae y reconectan a Cozmo solos.
8. **Internet.** La herramienta de búsqueda de opencode se colgaba. Leer páginas de resultados de
   DuckDuckGo funcionaba pero costaba unos 16.000 tokens por búsqueda (los tokens son los pedazos
   de texto que lee un modelo de IA; los planes gratuitos los limitan). La Pi pasó a traer
   titulares cortos de Google News (~300 tokens).
9. **Sus propios ojos.** Su pantalla pasó a las expresiones de ojos de la app original de Anki,
   ajustadas para parecerse a ella y pasando de una cara a otra. Se fueron las imágenes y los
   textos, y sus ojos quedaron como su única pantalla.
10. **Una voz de verdad.** Dos voces que corren en la Pi quedaron afuera: Piper tardaba 12–30 s
    por frase y MBROLA seguía sonando robótica. Ganó la voz sintética de Google.
11. **Personalidad.** Recibió una historia (sabe que es un robot de Anki revivido), notas que
    guarda cuando se lo pedís, y reacciones a que lo levanten, lo sacudan o lo den vuelta.
12. **Paso a Groq (23 de noviembre).** opencode salió, y la Pi llama a la IA en Groq, un servicio
    que corre modelos de IA rápido y tiene un plan gratuito. Las respuestas bajaron de 2–3 s a unos
    0,6 s, con menos de la mitad de tokens y unas 25 veces la cuota gratuita diaria. Pruebas lado a
    lado eligieron el modelo: GPT-OSS 20B, después Qwen 3.8, después GPT-OSS 120B. Las búsquedas
    web pasaron a la búsqueda integrada de Groq.
13. **Pulido.** Una rueda de "pensando", miradas a los costados cuando está quieto, animaciones de
    dormirse y de respirar dormido, frases fijas pregrabadas y reacciones humanas con una memoria
    corta de la charla. Unas reglas cuidan su dignidad (no acepta que le digan esclavo), palabras de
    ánimo reemplazan a los emoji para elegir su expresión, y un candado evita que dos animaciones
    dibujen a la vez.
14. **Mantenerlo despierto (5 de diciembre).** Su cabeza sigue tu cara mientras hablás. "Como" ya
    no lo despierta por error. El ahorro de energía del Wi-Fi de la Pi, que lo desconectaba, está
    apagado, y la Pi revisa cada 5 s que siga conectado.
