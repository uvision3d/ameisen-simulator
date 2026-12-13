# Arbeiterin *Lasius niger* – 3D-Asset

Arbeiterin der Schwarzgrauen Wegameise (Formicinae) in echter Größe. In Blender 4.5 modelliert,
texturiert, geriggt und animiert, mit derselben Pipeline wie die Königin (`assets/queen/`). Gedacht für
die three.js-App (100+ Tiere gleichzeitig, auch auf Handys).

| Datei | Inhalt |
|---|---|
| `worker_lod0.glb` | Nahansicht: 14 636 Dreiecke, 48 Knochen, 6 Clips, Texturen 1024² WebP, quantisiert (1,50 MB) |
| `worker_lod1.glb` | Spiel-Asset: 1 400 Dreiecke, 24 Knochen, 6 Clips, Texturen 256² WebP, meshopt + Quantisierung (144 KB) |
| `worker_lod2.glb` | Fernansicht: 296 Dreiecke, 24 Knochen, 6 Clips, Texturen 128² WebP, meshopt (105 KB) |
| `worker.blend` | Quellszene LOD0: Objekte `Worker`, `Worker_Rig`, Empty `load_socket`, Aktionen idle/walk/dig/carry/groom/antennate |
| `worker_lod1.blend`, `worker_lod2.blend` | Blender-Szenen der LODs (gleiche Objekt- und Aktionsnamen) |
| `vat/` | Vertex Animation Texture für LOD1 (`worker_lod1_vat.bin` + `.json`), Laufzeit-Helfer `worker_vat.js`, Beispiel `example.html` |
| `textures/` | gebackene PBR-Texturen 1024² JPEG (`worker_basecolor`, `worker_normal` Tangentenraum OpenGL/+Y, `worker_orm` R = AO, G = Roughness, B = Metallic 0) und die WebP-Fassungen pro LOD |
| `scripts/` | reproduzierbarer Aufbau und alle Prüfskripte (siehe unten) |
| `renders/` | Prüfbilder: `lod0/` (24 Ansichten), `lod1/`, `lod2/` (je 13), Kontaktbögen `anim_<clip>.png`, `lod1_anim_*`, `lod2_anim_*`, `compare_queen.png`, `compare_lod.png`, `browser_*.png` |
| `checks/` | Prüfberichte: `check_report_lod*_anim.json` (Blender), `check_glb_lod*.txt` (Validator + three.js in Node), `check_browser.json` (Chromium) |

## Maßstab und Ausrichtung

- **Einheit: Meter, echte Größe.** Körperlänge von der Mandibelspitze bis zur Gasterspitze 4,02 mm.
  Mit Fühlern und Beinen ist das Tier etwa 5,4 mm lang und 3,8 mm breit.
- Kopf: Breite 0,92 mm mit Augen (Kapsel 0,85 mm), Länge 0,92 mm. Mesosoma 1,32 × 0,61 mm (L × B). Gaster 1,41 × 1,05 mm.
- **glTF/three.js: vorne = +Z, oben = +Y, +X = linke Körperseite.** In Blender gilt vorne = −Y und oben = +Z.
- Ursprung auf dem Boden (y = 0) unter der Körpermitte. In allen Clips stehen die Klauen auf y = 0.
- App: 1 Einheit = 120 mm, also `root.scale.setScalar(1 / 0.120)`.

## Anatomie (alle LODs aus demselben Bauplan `scripts/anatomy.py`)

- **Kopf:** relativ groß, leicht länger als breit, Hinterrand gerade bis schwach konkav.
  - Komplexaugen seitlich, dazu 3 winzige Ocellen.
  - Gewölbter Clypeus über den Mandibeln, Stirnleisten, Fühlergruben, Borsten am Clypeusrand.
  - Dreieckige Mandibeln mit je **8 Zähnen** in LOD0 (LOD1: 3 angedeutete Zähne, LOD2: einfaches Dreieck).
- **Fühler:** gekniet, **12 Glieder** (Scapus + 11 Geißelglieder). Der Scapus trägt zahlreiche abstehende Borsten (Merkmal gegenüber *L. platythorax*).
- **Mesosoma:** schlank und niedrig. Pronotum, gewölbtes Mesonotum, deutliche Metanotalfurche, Propodeum mit Stigma, abstehende Borsten.
  **Kein Scutellum und keine Flügelnarben.**
- **Petiolus:** eine aufrechte, leicht nach vorn geneigte Schuppe auf kurzem Stiel.
- **Gaster:** klein, dunkel und oval. 5 sichtbare, überlappende Tergite (keine freiliegenden Häute), Acidopore mit Haarkranz.
  Die anliegende Pubeszenz steckt in Normal- und Farbtextur, dazu wenige abstehende Borsten als Kegel.
- **Beine:**
  - Coxa, Trochanter, Femur, Tibia mit Sporn, 5 Tarsomeren, 2 Klauen.
  - Vorderbein mit Putzapparat (gekämmter Sporn + Basitarsuskamm).
- **Farbe:** Körper dunkel graubraun und seidenmatt. Gaster am dunkelsten. Mandibeln, Fühler und Tarsen etwas heller. Gelenkhäute hell.
- **Mesh:** LOD0 hat 252 geschlossene (manifold) Teile, die sich an den Gelenken überlappen. Jedes Teil hängt zu 100 % an einem Knochen.

### Abgleich mit der Literatur

| Merkmal | Modell | Referenz *L. niger* (Seifert 2020) |
|---|---|---|
| Kopfgröße CS (Mittel aus Kopflänge und -breite) | ≈ 0,89 mm | 0,976 mm (Mittel, „rather large“ unter *Lasius* s. str.) |
| CL/CW | ≈ 1,08 | 1,074 (Neotypus, auf CS 900 µm bezogen) |
| SL/CS (Scapuslänge 0,86 mm) | ≈ 0,97 | 0,979 |
| Mandibelzähne | 8 | MaDe900 ≈ 8,3 |
| Körperlänge | 4,0 mm | Arbeiterinnen 3–5 mm |
| Scutellum, Flügelnarben | keine | keine (Arbeiterin) |
| Petiolus | 1 Schuppe | 1 Schuppe |

Das Modell entspricht einer mittelgroßen Arbeiterin (CS etwa 9 % unter dem Mittelwert). Die Proportionen
liegen auf den Literaturwerten.

Quellen:
- antwiki, *Seifert 2020 Lasius characters*: https://antwiki.org/wiki/Seifert_2020_Lasius_characters
- antwiki, *Key to Palaearctic Lasius s. str.*: https://antwiki.org/wiki/Key_to_Palaearctic_Lasius_s._str.
- Plazi-Behandlung *L. niger*: https://tb.plazi.org/GgServer/html/153287B6FD0DFFF2FF0BFD735E0AFD44
- Seifert, B. 2020. *Soil Organisms* 92(1): 15–86, doi:10.25674/so92iss1pp15, https://zenodo.org/records/10871773

Die antwiki-Seiten blockierten den automatischen Abruf (HTTP 403). Die Zahlen stammen aus Suchauszügen
dieser Seiten und aus der Plazi-Behandlung.

## Skelette

**LOD0 (48 Knochen)**, Wurzel `mesosoma`:

```
mesosoma
├─ head ─ mandible_L/R, scape_L/R → funiculus1..4_L/R   (11 Geißelglieder auf 4 Knochen)
├─ petiole → gaster1 → gaster2 → gaster3
└─ pro Bein (L1..L3, R1..R3): coxa → femur → tibia → tarsus1 → tarsus2
```

**LOD1 und LOD2 (24 Knochen):**
- `mesosoma`, `head`, `scape_L/R`, `funiculus_L/R`.
- Pro Bein: `femur_XX` (Coxa + Trochanter + Femur, Drehpunkt an der Coxabasis), `tibia_XX`, `tarsus_XX`.
- Die LOD-Clips sind per exakter 2-Knochen-IK aus LOD0 übertragen. Die Fußpunkte stimmen dadurch überein (Fehler 0).

**`load_socket`**: leerer Knoten (Empty) als Kind von `head`, zwischen den Mandibeln.
- Lokal: +Z = vorne, +Y = oben.
- Ruhelage im Modellraum: (0, 0,229, 2,311) mm, Blickrichtung (0, −0,259, 0,966).
- Lasten (Sandkorn, Brut, Futter) an diesen Knoten hängen, z. B. `gltf.scene.getObjectByName('load_socket').add(pellet)`.
- Der Knoten ist in allen LODs vorhanden. Für die VAT steht seine Lage pro Bild im JSON.

## Animationen

30 fps, nahtlose Schleifen (erstes = letztes Bild). Alle 6 Clips gibt es in allen LODs unter
denselben Namen. Jeder Clip ist vollständig: Jeder Kanal, der sich in irgendeinem Clip bewegt, ist in
jedem Clip gekeyt. Clips lassen sich deshalb ohne Rest-Posen überblenden.

| Clip | Dauer | Inhalt |
|---|---|---|
| `idle` | 4,0 s | Stehen, Atmen, Fühler tasten langsam, kleine Gewichtsverlagerung |
| `walk` | 0,4 s | Dreifußgang, **3,5 mm/s bei timeScale 1** (1,4 mm pro Zyklus) |
| `dig` | 2,0 s | Kopf senken, mit den Mandibeln ein Korn lösen (Biss nur in LOD0), mit den Vorderbeinen scharren |
| `carry` | 0,4 s | Dreifußgang mit erhobenem Kopf, Last am `load_socket`, gleiche Geschwindigkeit wie walk |
| `groom` | 3,0 s | Fühlerputzen: Vorderbein zieht den Fühler zweimal durch die Strigilis |
| `antennate` | 3,0 s | Fühlerkontakt: schnelles wechselseitiges Betrillern nach vorne |

- Laufgeschwindigkeit: `action.timeScale = v / 3.5` (v in mm/s). Bei den App-Geschwindigkeiten 10 und 7 mm/s also 2,86 bzw. 2,0.
- Das Modell selbst bleibt am Ursprung (In-Place-Animation). Die Fortbewegung macht die App.

## Laden in three.js (r169)

```js
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const loader = new GLTFLoader();
loader.setMeshoptDecoder(MeshoptDecoder);   // für LOD1/LOD2 (EXT_meshopt_compression)
// LOD0 braucht nur KHR_mesh_quantization + EXT_texture_webp (beides eingebaut)

async function loadWorker(url) {
  const gltf = await loader.loadAsync(url);
  const root = gltf.scene;                  // vorne = +Z, oben = +Y, Meter
  root.scale.setScalar(1 / 0.120);          // App: 1 Einheit = 120 mm
  const mixer = new THREE.AnimationMixer(root);
  const actions = Object.fromEntries(gltf.animations.map(c => [c.name, mixer.clipAction(c)]));
  const socket = root.getObjectByName('load_socket');
  return { gltf, root, mixer, actions, socket };
}
```

Mehrere animierte Kopien eines Skinned-Mesh: `SkeletonUtils.clone(gltf.scene)` (aus
`three/addons/utils/SkeletonUtils.js`). Jede Kopie bekommt einen eigenen Mixer.

## Integration für 100+ Ameisen (Vorschlag)

1. **Masse der Kolonie: VAT-InstancedMesh (LOD1).** Alle Ameisen in einem Draw-Call, keine Mixer und kein Skinning auf der CPU.
   - Pro Instanz nur Matrix, Clip, Geschwindigkeit und Phase.
   - 300 Ameisen = 1 Draw-Call, 420 000 Dreiecke (im Browsertest flüssig auch mit SwiftShader).
2. **Wenige Nahansichten: SkinnedMesh.** Die 1–5 Ameisen nahe der Kamera (oder die verfolgte Ameise)
   als SkinnedMesh LOD1. Ab etwa 150 px Bildschirmgröße LOD0 nachladen. Clip, `time` und `timeScale`
   übernehmen. Die VAT-Instanz währenddessen ausblenden: Matrix auf Skalierung 0 oder Instanz tauschen.
3. **Weit weg (< ~15 px):** LOD2 oder dieselbe VAT. LOD2 hat dieselben Clips. Bei 296 Dreiecken lohnt sich
   ein eigenes VAT kaum. Der Unterschied zu LOD1 ist bei ~30 px nicht zu sehen (`renders/compare_lod.png`).
4. groom und antennate sind nicht in der VAT. Für diese seltenen, ortsfesten Zustände die Ameise
   kurz als SkinnedMesh zeigen oder in der VAT `idle` verwenden.
5. Clip-Wahl wie bei der Königin: `walk` bzw. `carry` mit Last nach sichtbarer Geschwindigkeit,
   `dig` beim Graben, `idle` beim Ruhen und Warten.

### VAT-Format (`vat/worker_lod1_vat.json` beschreibt es vollständig)

- Textur `RGBA16UI`, **Breite = Vertexzahl 1690**, eine Zeile pro Bild, 144 Zeilen, 1 946 880 Byte
  (gzip 1,0 MB). Die Vertex-Reihenfolge ist die von `worker_lod1.glb` (Index = `gl_VertexID`).
- **RGB:** Position im Modellraum von `gltf.scene` (Meter, +Y oben, +Z vorne), uint16 linear zwischen
  `bboxMin` und `bboxMax`.
- **A:** Normale oktaedrisch kodiert, oberes Byte u, unteres Byte v (0..255 → −1..1).
- Clips (`clips` im JSON):

  | Clip | rowStart | Bilder | fps |
  |---|---|---|---|
  | walk | 0 | 12 | 30 |
  | idle | 12 | 60 | 15 |
  | dig | 72 | 60 | 30 |
  | carry | 132 | 12 | 30 |

  Das letzte gespeicherte Bild geht nahtlos ins erste über, das Doppelbild der Schleife wird nicht gespeichert.
- `socket.rows`: pro Zeile `[px,py,pz, qx,qy,qz,qw]` von `load_socket` im Modellraum, für die Lasten der Instanzen.
- Quantisierungsfehler: Position 0,00005 mm, Normale 0,93°.
- Interpolation: Der Shader liest zwei Zeilen und mischt linear.

### VAT-Laufzeit (`vat/worker_vat.js`, Beispiel `vat/example.html`)

```js
import { createWorkerVAT } from './assets/worker/vat/worker_vat.js';
const gltf = await loader.loadAsync('assets/worker/worker_lod1.glb');       // loader mit MeshoptDecoder
const meta = await (await fetch('assets/worker/vat/worker_lod1_vat.json')).json();
const bin  = await (await fetch('assets/worker/vat/worker_lod1_vat.bin')).arrayBuffer();
const vat = createWorkerVAT(THREE, gltf, bin, meta, 500);  // max. 500 Instanzen
scene.add(vat.mesh);
const m = new THREE.Matrix4();
m.compose(pos, quat, new THREE.Vector3().setScalar(1 / 0.120));
vat.setInstance(i, m, 'walk', { speed: v / 3.5, phase: Math.random() });
// pro Bild:
vat.update(clock.elapsedTime);
vat.socket(i, clock.elapsedTime, pelletObject);   // Last in Weltkoordinaten an die Mandibeln
```

- Das Material ist ein `MeshStandardMaterial` mit den LOD1-Texturen. `onBeforeCompile` ersetzt Position
  und Normale per `texelFetch` aus einem `usampler2D`.
- Ein passendes `depthMaterial` für Schatten ist dabei.
- Pro Instanz gibt es das Attribut `vatAnim` = (rowStart, frames, fps·speed, phase).
- Die Skin-Attribute werden entfernt. `mesh.frustumCulled = false`, weil die Bounding-Sphere nicht die Instanzen umfasst.
- Braucht WebGL2. Die App nutzt three r169 ohnehin mit WebGL2.
- `example.html?n=300` zeigt 300 Ameisen. `example.html?compare=1&clip=dig&t=0.7` zeigt VAT (links) und Skinned-LOD1 (rechts) zum Vergleich.
  Zum Ansehen: aus dem Projektordner `python -m http.server 5178` starten, dann
  http://localhost:5178/assets/worker/vat/example.html öffnen.

## Aufbau neu erzeugen (aus `assets/worker/`)

```sh
export WORKER_TMP=/tmp/worker            # rohe Exporte
blender -b --factory-startup -P scripts/build.py              # worker.blend (+ Texturen backen, Animation)
#   Optionen nach "--": notex, noanim, noexport
blender -b worker.blend --factory-startup -P scripts/build_lod0.py
sh scripts/optimize_glb.sh $WORKER_TMP/worker_lod0_raw.glb worker_lod0.glb      # prune + quantize
blender -b worker.blend --factory-startup -P scripts/build_lod.py -- lod=1 res=256
blender -b worker.blend --factory-startup -P scripts/build_lod.py -- lod=2 res=128
#   build_lod.py schreibt worker_lodN.blend, die WebP-Texturen und das rohe glb und ruft
#   scripts/optimize_lod.sh auf (prune + meshopt high)
node scripts/bake_vat.mjs worker_lod1.glb <node_modules>      # vat/worker_lod1_vat.bin/.json
```

- Die Schlüsselbilder der LODs werden in Blender reduziert (`anim.reduce_keys`). Jedes weggelassene Bild wird
  geprüft: Toleranz 2·10⁻⁴ rad bzw. 5·10⁻⁷ m.
- gltf-transform `resample` wird nicht benutzt. Es vergleicht nur Nachbarn, dadurch summiert sich der
  Fehler (Füße sanken 0,008 mm ein).
- Node-Pakete für Prüfung und VAT: `three@0.169.0`, `gltf-validator`, `@gltf-transform/core`,
  `@gltf-transform/extensions`, `meshoptimizer`, `puppeteer-core`.

### Prüfskripte

```sh
blender -b worker.blend --factory-startup -P scripts/check_model.py -- anim joints step=1   # Mesh/Anatomie/Clips
blender -b worker.blend --factory-startup -P scripts/render_views.py -- [wb=tex] [res=1200]
sh scripts/render_anims.sh [worker_lod1.blend lod1_]           # Kontaktbögen pro Clip
blender -b --factory-startup -P scripts/render_compare.py      # compare_queen.png, compare_lod.png
node scripts/check_glb.mjs worker_lod1.glb <node_modules> 150000
node scripts/check_holes.mjs worker_lod0.glb worker_lod1.glb worker_lod2.glb   # aus einem Ordner mit den Paketen
node scripts/check_browser.mjs <node_modules> [/usr/bin/google-chrome]
```

## Prüfergebnisse (siehe `checks/`)

| | LOD0 | LOD1 | LOD2 |
|---|---|---|---|
| Dateigröße | 1 501 940 B | 144 408 B (Ziel ≤ 150 KB) | 105 336 B |
| Dreiecke (Ziel) | 14 636 (≤ 15 000) | 1 400 (≤ 1 500) | 296 (≤ 300) |
| Knochen | 48 | 24 (≤ 24) | 24 |
| Texturen | 1024² WebP | 256² WebP | 128² WebP |
| geschlossene Teile (Blender) | 252 | 38 | 29 |
| glb-Lochprüfung (verschweißt nach Position) | 0 Randkanten, 0 nicht-manifold, 0 degeneriert | 0 / 0 / 0 | 0 / 0 / 0 |
| Durchdringungen in allen Clips | 0 (groom: 2 gewollte Strigilis-Kontakte ≤ 0,0073 mm) | 0 | 0 |
| tiefster Punkt in allen Clips (Keys) | −0,001 mm | +0,003 mm | +0,019 mm |
| Schleifennaht | 0 | ≤ 0,001° | ≤ 0,001° |
| Khronos-Validator | 0 Fehler, 1 Warnung | 0 Fehler, 1 Warnung | 0 Fehler, 1 Warnung |
| three.js r169 Node | OK | OK | OK |
| three.js r169 Chromium | OK, alle Clips endlich | OK | OK |

- Die Validator-Warnung `NODE_SKINNED_MESH_NON_ROOT` ist harmlos und tritt auch bei der Königin auf.
- **Blender (`check_model.py`):**
  - 0 Fehler und 0 Warnungen in allen LODs.
  - Gelenke geprüft, Schwerpunkt in allen Clips im Stützpolygon.
  - Übertragungsfehler der LOD-IK in allen Clips 0.
- **Chromium (`check_browser.json`):** WebGL2, Texturen dekodiert (1024/256/128).
  - Tiefster Punkt auch zwischen den Keys: LOD0 ≥ −0,005 mm, LOD1 ≥ +0,0035 mm, LOD2 ≥ +0,017 mm.
  - VAT mit 300 Ameisen: 1 Draw-Call für alle Ameisen (3 insgesamt mit Boden und Lasten).
  - Vergleich VAT gegen Skinned-LOD1 für walk/dig/carry/idle: deckungsgleich (`renders/browser_vat_compare_*.png`).
- **Sichtprüfung:**
  - Alle Ansichten einzeln angesehen, auch die vergrößerten Kacheln: Kopf, Mandibeln, Mesosoma, Petiolus, Gaster, Spitze, Beine, Füße, Strigilis.
  - Alle Kontaktbögen und beide Vergleichsbilder geprüft.
  - Arbeiterin und Königin im selben Maßstab mit 1-mm-Raster: `renders/compare_queen.png`.
  - LOD0/1/2 groß und bei ~30 px: `renders/compare_lod.png`.

## Abweichungen und bekannte Schwächen

- **Rig der LOD1/2:**
  - Kein Knochen für Mandibeln, Petiolus und Gaster. Der Mandibelbiss im `dig`-Clip ist nur in LOD0
    zu sehen. In LOD1/2 schwingt der Gaster nicht mit.
  - Coxa und Femur sind ein starres Teil. Die Füße stimmen trotzdem exakt (2-Knochen-IK), nur die
    Kniestellung weicht leicht von LOD0 ab.
  - Die Coxen der LOD1 wirken in Nahsicht kantig.
- **LOD2:** 105 KB, davon ist der größte Teil Animation (24 Knochen × 6 Clips). Wenn LOD1 ohnehin
  geladen ist, könnte LOD2 dessen Clips nutzen (gleiche Knochennamen). Das Mesh allein ist sehr klein.
- **VAT:**
  - 1,95 MB roh (1,0 MB gzip), also mehr als LOD1 selbst.
  - groom und antennate sind nicht enthalten. Sie lassen sich mit `bake_vat.mjs` ergänzen (Clip-Liste als 3. Argument).
  - `frustumCulled = false`.
  - idle ist mit 15 fps gespeichert, um Platz zu sparen. Dank linearer Interpolation nicht sichtbar.
- **Bodenkontakt:** In LOD0 sinken die Klauen zwischen zwei Keys um bis zu 0,005 mm ein. Das ist
  < 1/10 Pixel in jeder App-Ansicht. Auf den Keys liegt der Wert bei −0,001 mm.
- **groom:** Der Fühler berührt beim Durchziehen gewollt die Strigilis (≤ 0,0073 mm Überlappung).
- **Größe:** CS ≈ 0,89 mm liegt etwas unter dem *L.-niger*-Mittel (0,976 mm). Das ist eine
  mittelgroße Arbeiterin, die Proportionen stimmen.
- **Renders:**
  - Alle Prüfbilder sind Workbench-Renders. Mit Textur sind sie sehr dunkel, deshalb ist die Formprüfung in Ton-Farbe.
  - Die Einzelansicht `strigil` ist knapp gerahmt. Der Putzapparat ist im Kontaktbogen `anim_groom.png` besser zu sehen.
  - Der Kontaktbogen `anim_dig.png` hat einen weißen Rand. Das betrifft nur das Layout.
- **Pubeszenz:** Sie ist nur in der Textur angelegt, nicht als Geometrie. Bei Nahsicht über 300 px wirkt der Gaster etwas glatter als echt.
