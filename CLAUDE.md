# Ameisenfarm Terrarium

Interaktives 3D-Ameisenterrarium in einer einzigen Datei: `index.html` (three.js 0.169 per Import-Map von jsDelivr, kein Build-Schritt).

## Ausführen
`python -m http.server 5178` im Projektordner, dann http://localhost:5178 öffnen (Netzwerk für das CDN nötig).
Veröffentlicht als Claude-Artifact: https://claude.ai/artifact/A6rSipgCtcR7cA3B1VZsFo (Slug `49b36ffa-079c-451d-8132-cecf9916d9a2`).

## Aufbau von index.html
- Szene: ein durchgehender Acrylbehälter (12 cm breit, ca. 3,4 cm tief), weißer Deckel, Luftpflanze, Lavastein. 1 Einheit = 120 mm.
- Sand: ein 3D-Voxelgitter vom Boden bis zur Oberfläche der oberen Kammer, darüber Luft. Voxelcode: 0 leer, 1–127 fest (+Farbton), 128–255 lose (+Farbton).
- Rendering: Box mit `MeshStandardMaterial` + `onBeforeCompile`; der Fragment-Shader raymarcht (DDA) durch das Gitter, berechnet Normalen, AO, Sonnenschatten und schreibt die echte Tiefe (`gl_FragDepth`).
- Simulation GPU (Standard): Gitter als 2D-Atlas (z-Schichten gekachelt) in zwei Ping-Pong-Rendertargets. Block-Automat 2×2×2 (Margolus, wechselnder Versatz); Körner setzen sich in Schwerkraftrichtung, seitliches Abrutschen mit Wahrscheinlichkeit (Haftreibung). Aktivitätsmaske pro 8³-Bereich überspringt ruhende Bereiche (`discard`, `renderer.autoClear = false` ist dafür nötig). Pinsel-Änderungen werden in zwei aufeinanderfolgenden Schritten angewendet, damit beide Puffer synchron bleiben. Abfragen (Zielen, Sandhöhe unter Stein/Pflanze) laufen über einen kleinen Query-Pass mit asynchronem Readback.
- Simulation CPU (Fallback, umschaltbar): JS-Granulat-Simulation mit Geschwindigkeiten (Int8), nur aktive 8³-Chunks.
- Entwicklermenü (oben rechts): Voxelgröße 1,4–0,35 mm, GPU/CPU, GPU-Schritte pro Bild (1–64), Live-Statistik. Auswahl in `localStorage` und im Hash (`#vox45-gpu`).
- Debug-/Erweiterungs-Hook: `window.terrarium` (Gitter, Renderer, GPU-Zustand, Schwerkraft).

## Nächster Schritt
Ameisen-Prototyp: instanziertes Modell mit Shader-Animation (Dreifußgang), Laufen auf Voxeloberflächen, Zustandsautomat (Erkunden, Graben, Tragen, Ablegen), Pheromone als grobes GPU-Gitter. Ameisen lesen den GPU-Sand über kleine asynchrone Abfragen und schicken Grab-/Ablege-Befehle in den nächsten Simulationsschritt.

## Hinweise
- Vor jeder Veröffentlichung im Browser prüfen: Sandmenge bleibt erhalten, beide Puffer identisch, keine schwebenden Körner.
- Ziel: läuft flüssig auf Handys (adaptive Pixeldichte, kleinere Voxel nur auf Desktop).
