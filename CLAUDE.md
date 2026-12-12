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
- Tragfähigkeit (Kohäsion): `sup[]` = Abstand jedes festen Voxels zu tragendem Halt (kürzeste Wege, Dial). Aufliegen nach unten kostet 0, schräg aufliegen 1 (Bogenwirkung), seitlich/hängend 3, entlang der Scheibe 2; die Scheibe allein trägt nicht. Fester Sand jenseits `SPAN` bricht ab (Entwicklermenü-Regler „Zusammenhalt“ 0–100 %: 3–80 mm freie Spannweite, Standard 31 % ≈ 16 mm; steuert auch `FRICT` der losen Körner); unter einem Körper gilt die kürzere Spannweite `SPAN_L`. Neu berechnet nur in Bereichen, in denen gegraben wurde, ein Körper sich bewegt hat oder etwas eingestürzt ist (Nachprüfung nach 30/90 Schritten für Folgeeinstürze); nach dem Kippen einmal das ganze Gitter.
- Starre Körper, allgemeines Modell (`addBody({mesh, material, collider?})`, Materialien in `MATERIALS`): Form wird einmal voxelisiert (geschlossenes Mesh, Paritäts-Strahlen) → Volumen, Masse, Schwerpunkt, Trägheitstensor in SI. Gewicht = eigene Masse + Sand darauf + aufliegende Körper. Tragfähigkeit: Wände/Boden/Körper voll, fester Sand `SAND.qPacked` je Kontaktfläche, loser Sand nach Terzaghi ρ·g·(d·Nq + ½·B·Nγ) (wächst mit Einbindetiefe d und Breite B). Kein Kontakt → freier Fall; zu wenig Tragkraft → einsinken (Sand wird verdrängt/zerdrückt, Masse bleibt); Schwerpunkt außerhalb der Auflage → Kippen um die Kante mit τ/I (rollt dadurch); Neigung > Reibungswinkel (`mu`) → Rutschen. Ameisen können später denselben Weg nutzen.
- Start: Das neu befüllte Terrarium wird vor dem ersten Bild bis zur Ruhe vorsimuliert (`presettle`), damit sich am Anfang nichts bewegt.
- Entwicklermenü (oben rechts): Voxelgröße 1,4–0,35 mm, Live-Statistik. Auswahl in `localStorage` und im Hash (`#vox45-cpu`).
- Debug-/Erweiterungs-Hook: `window.terrarium` (Gitter, `sup`, `obj`, Körper, Solver, Schwerkraft).

- Ameisen (Punktmodell, `ants`, Parameter `ANT`): laufen auf allem, woran sie sich festhalten können (Sand, Stein, Scheibe), fallen ohne Halt, rutschen an losen Hängen. Verhalten: Erkunden mit Richtungsbeständigkeit, Geotaxis, Graben nach Stigmergie (Grabpheromon D, Tunnelspitzen), Körnchen in Körperbreite abbeißen (Tunnel ≈ 2 mm), losen Schutt zuerst wegräumen, Wände beim Laufen festdrücken, Korn nach draußen tragen und einige mm vom Ausgang ablegen (Kraterhaufen), Rückweg per Wegintegration und Routengedächtnis (`pherH`: Weglänge zum Ausgang), Spurpheromon T, Putz- und Ruhepausen, verschüttete Ameise gräbt sich frei. Pheromone auf ~1-mm-Raster mit zeitlichem Zerfall. Geschwindigkeiten real (Laufen 10 mm/s, beladen 7 mm/s, unter der Erde ×0,75, Abbeißen 2,5–5 s); Standard Echtzeit, Zeitraffer (5–100×) in der Leiste gilt nur für die Ameisen. Uhr oben links: simulierte Uhrzeit (startet bei der echten Ortszeit beim Befüllen) und vergangene Zeit, beide laufen mit dem Zeitraffer. Button „Ameise“: Kamera verfolgt die Ameise (erneut klicken = nächste Ameise, nach der letzten aus), oranger Ring zeigt sie auch im Sand.

## Nächster Schritt
Ameise als Modell mit Körper (Dreifußgang-Animation), Futter, Königin/Brut, Trophallaxis, mehrere Arbeiterinnen mit Aufgabenteilung. Ameisen lesen und ändern das CPU-Gitter direkt und melden Grabstellen per `supDirty`, damit Untergrabenes einstürzt.

## Hinweise
- Jede Änderung am Ameisenverhalten vom Projekt-Agenten `ameisen-experte` (`.claude/agents/ameisen-experte.md`) biologisch gegenprüfen lassen, bevor sie veröffentlicht wird.
- Jede Änderung an Rendering, Simulation oder Ameisen-Schleife vom Projekt-Agenten `echtzeit-3d-experte` (`.claude/agents/echtzeit-3d-experte.md`) auf Performance (vor allem Handy) prüfen lassen.
- Vor jeder Veröffentlichung im Browser prüfen: Sandmenge bleibt erhalten, beide Puffer identisch, keine schwebenden Körner.
- Ziel: läuft flüssig auf Handys (adaptive Pixeldichte, kleinere Voxel nur auf Desktop).
