# Manifest local — evidencia aportada por el operador
Fecha: 2026-11-29. Transcripción parcial; no es una verificación independiente de bytes.
- Dataset SHA256: 062023e186f537e26b3c21ea3b2614ddfc475e8a14825dfd20663bbb7e37bddc
- Modelo SHA256: a9788feec94bdfa20e23594b0ba30b36cec35d7607b9e6a6b2dde4793c1d1003
- Fixtures SHA256: fb6ffe798ed647e2430b46ef00535fff4b89ccbec506c62a8c2db08bae22f2c2
- TensorFlow 2.15.1; NumPy 1.26.4; seed 42; epochs 10; batch size 64.
- Índices validation: [1,4,10,25,0,9,3,2]; etiquetas [0,1,2,3,4,5,6,7].
- Input scale: 0.003921568859368563; input zero: -128.
- Output scale: 0.13229292631149292; output zero: 39.
- La expansión target/microflow-expansion.rs existe (128858 bytes según Get-Item).
- Concordancia 8/8; 6/8 aciertos en fixtures, sin estimar accuracy global.
- Conservar manifest.json completo localmente (incluye índices de calibración).
- Pendiente: comprobar hashes contra archivos, recuperar Cargo.lock y ejecutar evaluación completa validation. No abrir test ni flashear ESP32.
