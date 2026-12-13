# Königin *Lasius niger* – 3D-Asset

Entflügelte, begattete Königin der Schwarzgrauen Wegameise (Formicinae), maßstabsgetreu
in Blender 4.5 modelliert, texturiert, geriggt und animiert. Gedacht für die three.js-App
(Ameisenfarm, läuft auch auf Handys).

| Datei | Inhalt |
|---|---|
| `queen.glb` | Quelle: Mesh + Skelett + 4 Animationen, Texturen eingebettet (1,82 MB) |
| `queen_lod0.glb` | Nahansicht: wie `queen.glb`, Texturen 1024² als WebP (1,72 MB) |
| `queen_lod1.glb` | Normalansicht (Spiel-Asset): 4 132 Dreiecke, 37 Knochen, Texturen 512² WebP, meshopt-komprimiert (360 KB) |
| `queen_lod1.blend` | Blender-Szene der LOD1 (Objekte `Queen`, `Queen_Rig` wie in der Quelle, Aktionen idle/walk/groom/lay) |
| `queen.blend` | Blender-Szene (Objekte `Queen`, `Queen_Rig`, Aktionen idle/walk/groom/lay als NLA-Spuren, prozedurales Ausgangsmaterial `Queen_Procedural` mit Fake-User) |
| `textures/` | gebackene PBR-Texturen 1024² (JPEG): `queen_basecolor`, `queen_normal` (Tangentenraum, OpenGL/+Y), `queen_orm` (R = AO, G = Roughness, B = Metallic 0); dazu die WebP-Fassungen `queen_lod0_*.webp` (1024²) und `queen_lod1_*.webp` (512², vom Hochpoly gebacken) |
| `scripts/` | reproduzierbarer Aufbau (siehe unten) |
| `renders/` | Prüfbilder (Workbench, Ton-Farbe, ortho Vorder-/Seiten-/Draufsicht, 3/4, Kopf, Gaster, Beine, Strigilis, Gasterspitze…), je Animation ein Kontaktbogen `anim_<clip>.png`, zwei EEVEE-Schaubilder mit Texturen `showcase_q34.jpg`, `showcase_head.jpg`. LOD1: dieselben Ansichten als `lod1_*.png`, Kontaktbögen `lod1_anim_<clip>.png`, Vergleich LOD0/LOD1 `lod_compare.png` |
| `checks/` | Prüfberichte (Mesh, Animation, glb), für die LODs `check_report_lod1*.json`, `check_glb_lod0.txt`, `check_glb_lod1.txt` |

## Maßstab und Ausrichtung

- **Einheit: Meter, 1 glTF-Einheit = 1 m, echte Größe.** Körperlänge Mandibelspitze bis Gasterspitze
  8,93 mm; mit Fühlern und Beinen ca. 11,3 mm lang und 8,4 mm breit.
- Kopfbreite 1,99 mm (mit Augen; Kapsel 1,85 mm), Mesosoma 3,16 × 1,73 × 1,78 mm (L × B × H),
  Gaster 3,73 × 3,00 × 2,28 mm.
- **glTF/three.js: vorne = +Z, oben = +Y, +X = linke Körperseite des Tieres.**
  (In Blender: vorne = −Y, oben = +Z; der Exporter dreht +Y-up.)
- Ursprung: auf dem Boden (y = 0) unter der Körpermitte, etwa am hinteren Ende des Mesosomas.
  In allen Clips stehen die Klauen auf y = 0 (größte Abweichung −0,003 mm).
- Die App rechnet mit 1 Einheit = 120 mm, also `queen.scale.setScalar(1 / 0.120)`.

## Mesh

- 22 672 Dreiecke, 18 851 Vertices (nach Export), ein Mesh, ein Material `Queen_Cuticle`.
- 224 einzelne, geschlossene (manifold) Teile, die sich an den Gelenken überlappen (kein
  Verschweißen, damit sich nichts verzieht). Starre Teile hängen zu 100 % an einem Knochen, nur der
  Gaster ist weich über `gaster1–3` gewichtet.
- Anatomie:
  - **Kopf:** herzförmig-rund mit hinterer Einbuchtung. Seitliche Komplexaugen, 3 Ocellen, Clypeus,
    Stirnleisten, Fühlergruben. Dreieckige Mandibeln mit je 8 Zähnen.
  - **Fühler:** gekniet, Scapus + 11 Geißelglieder.
  - **Mesosoma:** hoch und gewölbt. Pronotum, Scutum, Scutellum, Metanotum/Propodeum, je 2 Flügelnarben pro Seite.
  - **Petiolus:** aufrechte Schuppe.
  - **Gaster:** 5 sichtbare Segmente, helle Intersegmentalhäute, Acidopore mit Haarkranz.
  - **Beine:** Coxa, Trochanter, Femur, Tibia mit Sporn, 5 Tarsomeren und 2 Klauen. Vorderbein mit
    Putzapparat (Strigilis: gekämmter Sporn + Basitarsuskamm).
  - **Borsten:** sparsam, als dünne Kegel. Die Pubeszenz steckt in Normal- und Farbtextur.
- Farbe: Körper dunkelbraun bis schwarz und seidenmatt (Roughness ca. 0,55–0,7). Beine, Fühler und
  Mandibeln heller braun, Gelenkhäute hell graubeige.

## Skelett (48 Knochen)

Wurzel `mesosoma` (Kind des Objekts `Queen_Rig`):

```
mesosoma
├─ head
│  ├─ mandible_L, mandible_R
│  ├─ scape_L → funiculus1_L → funiculus2_L → funiculus3_L → funiculus4_L
│  └─ scape_R → funiculus1_R → … → funiculus4_R
├─ petiole → gaster1 → gaster2 → gaster3
└─ je Bein L1 R1 L2 R2 L3 R3 (1 = vorn, 3 = hinten, L = +X):
   coxa_XX → femur_XX → tibia_XX → tarsus1_XX (Basitarsus) → tarsus2_XX (Tarsomere 2–5 + Klauen)
```

Funiculus-Knochen: Geißelglieder 1–3, 4–6, 7–9, 10–11.

## Animationen (30 fps, nahtlose Schleifen, erstes = letztes Bild)

| Clip | Länge | Inhalt |
|---|---|---|
| `idle` | 5,0 s (150 Bilder) | Fühler tasten abwechselnd, Gaster atmet, leichtes Kopfnicken, Mandibeln zucken |
| `walk` | 0,5 s (15 Bilder) | Dreifußgang L1-R2-L3 / R1-L2-R3 auf der Stelle, Schritt 2,4 mm, Stützphase 55 %, Fußhub 0,32 mm, Körper wippt leicht |
| `groom` | 3,0 s (90 Bilder) | linkes Vorderbein zieht den linken Fühler zweimal durch die Strigilis |
| `lay` | 4,0 s (120 Bilder) | Eiablage-Haltung: Körper hebt sich, Gaster krümmt sich nach unten und pulsiert |

`walk` läuft auf der Stelle. Bei `timeScale = 1` entspricht er **4,8 mm/s**. Für eine Geschwindigkeit v
(in mm/s) also `action.timeScale = v / 4.8` setzen und das Objekt mit v verschieben.

## Laden in three.js (r169)

```js
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const loader = new GLTFLoader();
const gltf = await loader.loadAsync('assets/queen/queen.glb');
const queen = gltf.scene;                 // vorne = +Z, oben = +Y, Meter
queen.scale.setScalar(1 / 0.120);        // App: 1 Einheit = 120 mm
queen.traverse(o => { if (o.isMesh) { o.castShadow = true; o.frustumCulled = false; } });
scene.add(queen);

const mixer = new THREE.AnimationMixer(queen);
const clip = name => THREE.AnimationClip.findByName(gltf.animations, name);
const actions = Object.fromEntries(['idle', 'walk', 'groom', 'lay']
  .map(n => [n, mixer.clipAction(clip(n))]));
let current = actions.idle; current.play();

function play(name, fade = 0.25) {        // weich überblenden
  const next = actions[name];
  if (next === current) return;
  next.reset().play();
  current.crossFadeTo(next, fade, false);
  current = next;
}
// beim Laufen: play('walk'); actions.walk.timeScale = speedMm / 4.8;
// in der Render-Schleife: mixer.update(dt);
```

Hinweise:
- Das glb nutzt **`KHR_mesh_quantization`** (Positionen, Normalen, UV und Tangenten als 16-Bit-Ganzzahlen).
  three.js unterstützt das ohne Decoder, viele andere Viewer auch.
- `frustumCulled = false` ist bei Skinned Meshes sicherer, da three.js die Bounding-Box der Ruhepose nimmt.
- Für viele Königinnen gleichzeitig (selten nötig) `SkeletonUtils.clone(gltf.scene)` verwenden.
- Material: `MeshStandardMaterial` mit map, normalMap, roughnessMap/metalnessMap und aoMap (alle aus dem
  glb). Für das Handy lässt sich die Normal-Map weglassen; den Unterschied sieht man nur in der Nahansicht.

## LOD-Stufen für die Web-App

`queen.glb` bleibt die Quelle. Für die App gibt es zwei daraus abgeleitete Stufen mit **gleicher
Ausrichtung, gleichen Einheiten (Meter, vorne +Z, oben +Y, Ursprung am Boden) und gleichen Clip-Namen**
(`idle`, `walk`, `groom`, `lay`, gleiche Längen):

| | `queen_lod0.glb` (Nahansicht) | `queen_lod1.glb` (Normalansicht, 20–80 px) |
|---|---|---|
| Größe | 1 715 232 B (1,72 MB) | 360 276 B (352 KB), Ziel ≤ 400 KB |
| Dreiecke / Vertices | 22 672 / 18 851 | 4 132 / 3 764 |
| Knochen | 48 | 37 |
| Texturen | 1024² WebP (Farbe 157 KB, ORM 234 KB, Normal 116 KB) | 512² WebP (Farbe 20 KB, ORM 33 KB, Normal 52 KB) |
| Kompression | `KHR_mesh_quantization` | `EXT_meshopt_compression` + `KHR_mesh_quantization` |
| benötigte Erweiterungen | `EXT_texture_webp`, `KHR_mesh_quantization` | zusätzlich `EXT_meshopt_compression` (MeshoptDecoder) |
| Ladezeit (Chromium, lokal) | ca. 530 ms | ca. 35 ms |

### LOD1 im Detail

- Gleiche Anatomie und Maße wie die Quelle (Kopfbreite 1,93 mm, Mesosoma 3,16 mm, Gaster 3,71 × 3,00 mm,
  Länge 8,91 mm), aber mit weniger Unterteilungen. 46 geschlossene Teile.
- Weggelassen: Borsten, Ocellen, Fühlergruben-Wülste, Stirnleisten, Radicula, Flügelnarben, Tibiasporne,
  Strigilis und Kämme, Klauen, Relief der Gasterbänder. Die Mandibeln haben 3 statt 8 Zähne.
- Die Fühler bestehen aus Scapus und 2 Geißelrohren. Die Gliederung der Geißel steckt nur in der Textur.
  Jeder Tarsus ist ein einziges, leicht geknicktes Rohr.
- Farbe, Normal-Map und ORM sind vom Hochpoly-Modell auf das LOD1-Mesh gebacken (selected-to-active,
  1024² gebacken, auf 512² verkleinert). Die Normal-Map enthält also auch die Form der weggelassenen
  Details und die Pubeszenz.

Skelett LOD1 (37 Knochen), Zuordnung zur Quelle:

```
mesosoma
├─ head
│  ├─ mandible_L, mandible_R
│  ├─ scape_L → funiculus1_L (= funiculus1+2) → funiculus2_L (= funiculus3+4)
│  └─ scape_R → funiculus1_R → funiculus2_R
├─ petiole → gaster1 → gaster2 (= gaster2+3)
└─ je Bein L1 R1 L2 R2 L3 R3: coxa_XX → femur_XX → tibia_XX → tarsus_XX (= tarsus1+2)
```

Weiter auf ~30 Knochen ginge nur, wenn Beinglieder zusammengelegt würden (z. B. Coxa + Femur). Dann
wären die Beinglieder nicht mehr einzeln beweglich, deshalb bleiben es 37.

Die Clips wurden auf dieses Skelett übertragen: Jeder LOD1-Knochen folgt dem ersten zugehörigen
Quellknochen. Zusammengelegte Ketten werden so gedreht, dass ihr Ende auf das Ende der Quellkette zeigt.
Größte Abweichung am Kettenende: idle 0,012 mm, walk 0,003 mm, groom 0,004 mm, lay 0,015 mm.

**Die Skelette der beiden Stufen sind verschieden.** Clips lassen sich nicht zwischen LOD0 und LOD1
austauschen. Jede Stufe nimmt ihre eigenen `gltf.animations`. Weil die Namen gleich sind, bleibt der
Mixer-Code derselbe.

### Laden (three.js r169) mit MeshoptDecoder

```js
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const loader = new GLTFLoader();
loader.setMeshoptDecoder(MeshoptDecoder);   // nötig für queen_lod1.glb (EXT_meshopt_compression)

async function loadQueen(url) {
  const gltf = await loader.loadAsync(url);
  const root = gltf.scene;                  // vorne = +Z, oben = +Y, Meter
  root.scale.setScalar(1 / 0.120);         // App: 1 Einheit = 120 mm
  root.traverse(o => { if (o.isMesh) { o.castShadow = true; o.frustumCulled = false; } });
  const mixer = new THREE.AnimationMixer(root);
  const actions = Object.fromEntries(gltf.animations.map(c => [c.name, mixer.clipAction(c)]));
  return { root, mixer, actions };          // actions.idle, .walk, .groom, .lay
}

const lod1 = await loadQueen('assets/queen/queen_lod1.glb');   // sofort, klein
scene.add(lod1.root);
lod1.actions.idle.play();
// in der Render-Schleife: lod1.mixer.update(dt);
```

Umschalten auf die Nahansicht (Vorschlag): LOD0 erst bei Bedarf nachladen, z. B. wenn die Königin auf dem
Bildschirm größer als etwa 150 px ist. Beide Stufen bekommen denselben Zustand (Clip-Name, `time`,
`timeScale`) und dieselbe Transformation. Es ist immer nur eine sichtbar, nur deren Mixer läuft.
`THREE.LOD` geht auch, braucht aber dann zwei Mixer.

```js
function syncLod(from, to, clipName) {
  const a = from.actions[clipName], b = to.actions[clipName];
  b.reset().play(); b.time = a.time; b.timeScale = a.timeScale;
  to.root.position.copy(from.root.position); to.root.quaternion.copy(from.root.quaternion);
  from.root.visible = false; to.root.visible = true;
}
```

### LOD-Stufen neu erzeugen

```sh
cd assets/queen
blender -b queen.blend --factory-startup -P scripts/build_lod0.py   # WebP 1024² + queen_lod0.glb (ändert queen.blend nicht)
blender -b queen.blend --factory-startup -P scripts/build_lod1.py   # LOD1-Mesh/Rig, Backen, Retarget,
#   queen_lod1.blend, rohes glb in $QUEEN_TMP, dann scripts/optimize_lod1.sh (prune + meshopt) -> queen_lod1.glb
#   Option: LOD1_UV_ANGLE (Standard 78, Winkel für Smart-UV-Project)
blender -b queen_lod1.blend --factory-startup -P scripts/render_views.py -- prefix=lod1_ views=front,side,top,q34
sh scripts/render_anims.sh queen_lod1.blend lod1_                   # Kontaktbögen lod1_anim_<clip>.png
blender -b queen_lod1.blend --factory-startup -P scripts/check_model.py -- anim joints
node scripts/check_glb.mjs queen_lod1.glb <node_modules> 409600      # Größengrenze in Byte
node scripts/check_glb.mjs queen_lod0.glb <node_modules>
```

`anatomy.set_lod1()` schaltet die vereinfachte Anatomie ein (`qlib.LOD_ON`, Unterteilung pro Teil über
`lod=(nv, Ringe)`). Ohne diesen Aufruf entsteht unverändert das Hochpoly-Modell.

### Prüfergebnisse LOD

- LOD1, Mesh: 0 Fehler, 0 Warnungen. 46 geschlossene, manifold Teile, keine Löcher, keine umgedrehten
  Normalen. Der Kontaktgraph ist zusammenhängend (47 Kontaktpaare), es schwebt nichts. Der Schwerpunkt
  liegt im Stützpolygon.
- LOD1, Animationen: In allen Clips keine Durchdringungen, Schleifennaht 0 mm, tiefster Punkt +0,009 mm.
  Gelenke sinken höchstens 0,024 mm ein (groom, Tibia/Tarsus L1). Der gewollte Kontakt Fühler/Vorderbein
  in `groom` ist höchstens 0,027 mm tief.
- glb (beide): Khronos-Validator 0 Fehler, 1 Warnung (`NODE_SKINNED_MESH_NON_ROOT`, wie bei der Quelle).
  Beide laden in three.js r169 mit GLTFLoader + MeshoptDecoder, in Node und in Chromium. Es gibt alle 4 Clips,
  alle Maps und Tangenten, vorne ist +Z. Die tiefsten Punkte liegen bei LOD0 auf −0,003 mm, bei LOD1 auf +0,008 mm.
- `renders/lod_compare.png`: LOD0 und LOD1 nebeneinander, groß und in ca. 60 px Größe (1:1 und 4× vergrößert).
  Bei 60 px sind beide praktisch gleich.

### Schwächen LOD1

- In der Nahansicht sind die Umrisse von Gaster und Beinen leicht facettiert. Dafür ist LOD0 gedacht.
- Die Füße schweben 0,009 mm über dem Boden, weil die Klauen fehlen. Das ist weniger als ein Pixel.
- Der Fühler ist ein gerades Rohr. Der Kontakt beim Putzen ist deshalb mit bis zu 0,027 mm etwas tiefer
  als in der Quelle (0,012 mm).
- Die Textur nutzt nur ca. 41 % der UV-Fläche (viele kleine Teile, großzügige Ränder gegen Mip-Bluten).
- Ein Tarsus ist ein starres Rohr. In `walk` und `groom` ist die Fußhaltung deshalb eine Näherung
  (Abweichung am Fußende ≤ 0,015 mm).

## Aufbau neu erzeugen

Voraussetzungen: Blender 4.5 (headless reicht), Python 3 mit Pillow für die Übersichtsblätter, Node/npx
(lädt `@gltf-transform/cli@4` aus dem Netz).

```sh
cd assets/queen
blender -b --factory-startup -P scripts/build.py          # Mesh, Rig, Texturen backen, Animationen, queen.blend + queen.glb
#   Optionen nach "--": --notex (ohne Backen), --noanim, --noexport
#   Rohes glb landet in $QUEEN_TMP (Standard: Temp-Ordner), danach scripts/optimize_glb.sh (prune + quantize)
blender -b queen.blend --factory-startup -P scripts/render_views.py -- views=front,side,top,q34,head res=1000   # Workbench, Sekunden
#   engine=EEVEE oder engine=CYCLES samples=48 für Schaubilder; wb=tex zeigt in Workbench die Textur
sh scripts/render_anims.sh                                 # je Clip ein Kontaktbogen (Einzelbilder nur temporär)
blender -b queen.blend --factory-startup -P scripts/check_model.py              # Mesh-Prüfung
blender -b queen.blend --factory-startup -P scripts/check_model.py -- anim joints  # + Animationen
node scripts/check_glb.mjs queen.glb <node_modules mit three@0.169 und gltf-validator>
```

Die Skripte im Einzelnen:
- `qlib.py`: Geometriehilfen (Lofts, Ellipsoide, Borsten).
- `anatomy.py`: alle Körperteile und Knochen in mm.
- `texture.py`: prozedurales Material, Unwrap, Backen, glTF-Material.
- `anim.py`: Posen und Clips. Temporäre IK-Steuerknochen werden nach dem Backen entfernt.
- `build.py`: Gesamtablauf.
- `render_views.py`, `render_anims.sh`, `sheet.py`: Prüfbilder und Kontaktbögen.
- `check_model.py`, `check_glb.mjs`: Prüfungen.

## Prüfergebnisse (siehe `checks/`)

- Mesh: 0 Fehler. Alle 224 Teile sind geschlossen und manifold, Normalen zeigen nach außen, es gibt
  keine degenerierten Flächen und keine losen oder schwebenden Teile (der Kontaktgraph ist zusammenhängend).
  Alle Vertex-Gewichte summieren sich zu 1.
- Proportionen liegen im Sollbereich (siehe oben). Der Schwerpunkt liegt innerhalb des Stützpolygons der 6 Füße.
- Animationen:
  - Keine Durchdringungen zwischen Körperteilen. Ausnahme ist der gewollte Kontakt Fühlerspitze/Strigilis
    in `groom` mit höchstens 0,012 mm.
  - Gelenke sinken höchstens 0,04 mm ein.
  - Boden: tiefster Punkt −0,003 mm. Schleifennaht 0 mm.
- glb: Khronos-Validator 0 Fehler, 1 Warnung (`NODE_SKINNED_MESH_NON_ROOT`, harmlos: das Mesh hängt
  wie üblich unter dem Rig-Knoten). Lädt in three.js (Node und Chromium), alle 4 Clips sind vorhanden.

## Bekannte Schwächen

- Kopfoberfläche eher glatt, Clypeus nur angedeutet. Die Stirnleisten sind kurze Wülste.
- Die Facetten der Komplexaugen sind bei 1024² nur Rauschen in Normal- und Farbtextur.
- Die Gastersegmente und hellen Häute sind sehr regelmäßig. Das Scutellum wirkt im Profil etwas beulig.
- Beinglieder haben zur Gelenkseite hin facettierte, spitz zulaufende Enden. Das sieht man nur in extremer
  Nahsicht (`renders/strigil.png`).
- Borsten sind dünne Kegel aus 4 Dreiecken. Auf dem Handy sind sie kleiner als ein Pixel und flimmern
  höchstens leicht.
- Die Unterseite des Mesosomas ist eine glatte Wölbung ohne Sternalnähte.
- Bei Eevee-Renderings in Blender erscheinen auf den Beinen feine dunkle Schattenrisse (Schatten-Bias bei
  Millimetergröße). In Cycles und in three.js tritt das nicht auf. Es ist kein Fehler im Asset.
- `walk` ist ein Gang auf der Stelle ohne Kurvenlauf. Drehungen muss die App über die Objektrotation machen.
