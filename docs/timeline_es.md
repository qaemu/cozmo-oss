# Cronología

Cómo se construyó cozmo-oss, en orden, entre noviembre y diciembre de 2026. Volver al
[README](../README/README_es.md).

1. **Prueba de concepto (mediados de noviembre).** Primero Cozmo se manejó desde una Mac, usando
   opencode (una herramienta de programación con IA) como cerebro. Después pasó a una Mac y una
   Raspberry Pi trabajando juntas, y finalmente a **la Pi sola**, para no depender de ninguna
   computadora personal prendida.
2. **Oído.** Se conectó el micrófono de una webcam a la Pi, y la palabra de activación ("Cosmo")
   se detectó con Vosk, un reconocedor de voz que funciona sin internet, ajustado a cómo se dice
   su nombre en Argentina.
3. **Primera voz y pantalla.** Hablaba con espeak, una voz sintética robótica. Para cada respuesta
   la IA dibujaba una imagen de 128×32 píxeles para su pantalla; después se reemplazó por emoji,
   banderas y textos cortos.
4. **El bug de la voz muda.** Su voz se quedaba muda. La causa: la biblioteca del robot reenviaba
   la imagen de pantalla 30 veces por segundo, y las imágenes detalladas tapaban el sonido. Un
   filtro que reenvía una imagen sin cambios solo una vez por segundo lo resolvió.
5. **Seguimiento de caras.** El detector de caras viejo de OpenCV (clasificadores Haar) no veía
   caras de perfil; se reemplazó por YuNet, un detector de caras pequeño basado en redes
   neuronales.
6. **Mejor oído.** Transcribir las preguntas solo con Vosk no era confiable, y Whisper (un
   reconocedor de voz local) tardaba unos 40 s por pregunta en la Pi, así que ambos se
   reemplazaron por el reconocimiento de voz de Google.
7. **Velocidad y confiabilidad.** opencode quedó corriendo en segundo plano, precalentado para
   estar listo, y se lo llamó directamente por su interfaz web en lugar de arrancar un programa
   nuevo cada vez (4,7 s → 2,3 s por respuesta). Se agregaron controles que reinician lo que se
   cae y reconectan a Cozmo solos.
8. **Internet.** La herramienta de búsqueda de opencode se colgaba. Leer páginas de resultados de
   DuckDuckGo funcionaba pero costaba unos 16.000 tokens por búsqueda (los tokens son los pedazos
   de texto que lee un modelo de IA; los planes gratuitos los limitan). Después la Pi pasó a traer
   titulares cortos de Google News (~300 tokens).
9. **Sus propios ojos.** Su pantalla pasó a usar las expresiones de ojos de la app original de
   Anki, ajustadas para parecerse a ella y transformándose suavemente de una cara a otra. Se
   quitaron imágenes y textos: sus ojos quedaron como su única pantalla.
10. **Una voz de verdad.** Se probaron dos voces que corren en la Pi, Piper (demasiado lenta,
    12–30 s por frase) y MBROLA (todavía robótica); se eligió la voz sintética de Google.
11. **Personalidad.** Recibió una historia (sabe que es un robot de Anki revivido), notas que
    guarda cuando se le pide, y reacciones a que lo levanten, lo sacudan o lo den vuelta.
12. **Paso a Groq (23 de noviembre).** Se quitó opencode y la IA se llama directamente en Groq, un
    servicio que corre modelos de IA rápido y tiene un plan gratuito: las respuestas pasaron de
    2–3 s a unos 0,6 s, con menos de la mitad de tokens y unas 25 veces la cuota gratuita diaria.
    El modelo se eligió probando varios lado a lado: GPT-OSS 20B, después Qwen 3.8, después
    GPT-OSS 120B. Las búsquedas web pasaron a la búsqueda integrada de Groq.
13. **Pulido.** Una rueda de "pensando", miradas a los costados cuando está quieto, animaciones de
    dormirse y de respirar dormido, frases fijas pregrabadas, reacciones humanas con una memoria
    corta de la charla, reglas para que mantenga su dignidad (no acepta que le digan esclavo),
    palabras de ánimo en vez de emoji para elegir su expresión, y un candado para que dos
    animaciones nunca dibujen a la vez.
14. **Mantenerlo despierto (5 de diciembre).** Ahora su cabeza sigue tu cara mientras hablás.
    "Como" ya no lo despierta por error. Se apagó el ahorro de energía del Wi-Fi de la Pi, que
    hacía que se desconectara, y la Pi revisa cada 5 s que siga conectado.
