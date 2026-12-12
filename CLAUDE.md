# Ameisenfarm Terrarium

Interaktives 3D-Ameisenterrarium in einer einzigen Datei: `index.html` (three.js 0.169 per Import-Map von jsDelivr, kein Build-Schritt).

## Ausführen
`python -m http.server 5178` im Projektordner, dann http://localhost:5178 öffnen (Netzwerk für das CDN nötig).
Veröffentlicht als Claude-Artifact: https://claude.ai/artifact/A6rSipgCtcR7cA3B1VZsFo (Slug `49b36ffa-079c-451d-8132-cecf9916d9a2`).

## Aufbau von index.html
- Szene: ein durchgehender Acrylbehälter (12 cm breit, 1,5 cm Innentiefe), weißer Deckel, Luftpflanze, Lavastein. 1 Einheit = 120 mm.
- Sand: ein 3D-Voxelgitter vom Boden bis zur Oberfläche der oberen Kammer, darüber Luft. Voxelcode: 0 leer, 1–127 fest (+Farbton), 128–255 lose (+Farbton).
- Rendering: Box mit `MeshStandardMaterial` + `onBeforeCompile`; der Fragment-Shader raymarcht (DDA) durch das Gitter, berechnet Normalen, AO, Sonnenschatten und schreibt die echte Tiefe (`gl_FragDepth`).
- Simulation GPU (vorerst deaktiviert, Code bleibt erhalten; kennt weder Tragfähigkeit noch Körper): Gitter als 2D-Atlas (z-Schichten gekachelt) in zwei Ping-Pong-Rendertargets. Block-Automat 2×2×2 (Margolus, wechselnder Versatz); Körner setzen sich in Schwerkraftrichtung, seitliches Abrutschen mit Wahrscheinlichkeit (Haftreibung). Aktivitätsmaske pro 8³-Bereich überspringt ruhende Bereiche (`discard`, `renderer.autoClear = false` ist dafür nötig). Pinsel-Änderungen werden in zwei aufeinanderfolgenden Schritten angewendet, damit beide Puffer synchron bleiben. Abfragen (Zielen, Sandhöhe unter Stein/Pflanze) laufen über einen kleinen Query-Pass mit asynchronem Readback.
- Simulation CPU (Standard): JS-Granulat-Simulation mit Geschwindigkeiten (Int8), nur aktive 8³-Chunks.
- Tragfähigkeit (Kohäsion): `sup[]` = Abstand jedes festen Voxels zu tragendem Halt (kürzeste Wege, Dial). Aufliegen nach unten kostet 0, schräg aufliegen 1 (Bogenwirkung), seitlich/hängend 3, entlang der Scheibe 2; die Scheibe allein trägt nicht. Fester Sand jenseits `SPAN` (11 mm, `setCohesion`) bricht ab; unter einem Körper gilt die kürzere Spannweite `SPAN_L`. Neu berechnet nur in Bereichen, in denen gegraben wurde, ein Körper sich bewegt hat oder etwas eingestürzt ist (Nachprüfung nach 30/90 Schritten für Folgeeinstürze); nach dem Kippen einmal das ganze Gitter.
- Starre Körper (Stein, Pflanze): belegen Voxel in `obj[]` (Körner prallen ab). Ohne Kontakt fallen sie; trägt der Kontakt zu wenig (fest zählt voll, lose zu 25 %, Schwelle `press` × Unterseite), sinken sie ein und drücken/zerbrechen Sand zur Seite (Masse bleibt erhalten). Liegt der Halt nur auf einer Seite, kippen sie über die Kante; ab ~37° Neigung rutschen bzw. rollen sie.
- Start: Das neu befüllte Terrarium wird vor dem ersten Bild bis zur Ruhe vorsimuliert (`presettle`), damit sich am Anfang nichts bewegt.
- Entwicklermenü (oben rechts): Voxelgröße 1,4–0,35 mm, Live-Statistik. Auswahl in `localStorage` und im Hash (`#vox45-cpu`).
- Debug-/Erweiterungs-Hook: `window.terrarium` (Gitter, `sup`, `obj`, Körper, Solver, Schwerkraft).

## Nächster Schritt
Ameisen-Prototyp: instanziertes Modell mit Shader-Animation (Dreifußgang), Laufen auf Voxeloberflächen, Zustandsautomat (Erkunden, Graben, Tragen, Ablegen), Pheromone als grobes GPU-Gitter. Ameisen lesen und ändern das CPU-Gitter direkt und melden Grabstellen per `supDirty`, damit Untergrabenes einstürzt.

## Hinweise
- Vor jeder Veröffentlichung im Browser prüfen: Sandmenge bleibt erhalten, beide Puffer identisch, keine schwebenden Körner.
- Ziel: läuft flüssig auf Handys (adaptive Pixeldichte, kleinere Voxel nur auf Desktop).
