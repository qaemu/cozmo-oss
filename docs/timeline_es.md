# Cronología

Cómo se construyó cozmo-oss, en orden. Volver al [README](../README/README_es.md).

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
