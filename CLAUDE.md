# Ameisenfarm Terrarium

Interaktives 3D-Ameisenterrarium in einer einzigen Datei: `index.html` (three.js 0.169 per Import-Map von jsDelivr, kein Build-Schritt).

## Ausführen
`python -m http.server 5178` im Projektordner, dann http://localhost:5178 öffnen (Netzwerk für das CDN nötig).
Veröffentlicht als Claude-Artifact: https://claude.ai/artifact/A6rSipgCtcR7cA3B1VZsFo (Slug `49b36ffa-079c-451d-8132-cecf9916d9a2`).

## Aufbau von index.html
- Szene: ein durchgehender Acrylbehälter (12 cm breit, ca. 18 cm hoch, 1,5 cm Innentiefe), weißer Deckel, Luftpflanze, Lavastein. 1 Einheit = 120 mm.
- Sand startet als glatte, feste Füllung ohne Kammern oder Tunnel und ohne lose Körner (nichts rieselt beim Start). Die Kolonie gräbt ihr Nest selbst.
- Sand: ein 3D-Voxelgitter vom Boden bis zur Oberfläche der oberen Kammer, darüber Luft. Voxelcode: 0 leer, 1–127 fest (+Farbton), 128–255 lose (+Farbton).
- Rendering: Box mit `MeshStandardMaterial` + `onBeforeCompile`; der Fragment-Shader raymarcht (DDA) durch das Gitter, berechnet Normalen, AO, Sonnenschatten und schreibt die echte Tiefe (`gl_FragDepth`).
- Simulation GPU (vorerst deaktiviert, Code bleibt erhalten; kennt weder Tragfähigkeit noch Körper): Gitter als 2D-Atlas (z-Schichten gekachelt) in zwei Ping-Pong-Rendertargets. Block-Automat 2×2×2 (Margolus, wechselnder Versatz); Körner setzen sich in Schwerkraftrichtung, seitliches Abrutschen mit Wahrscheinlichkeit (Haftreibung). Aktivitätsmaske pro 8³-Bereich überspringt ruhende Bereiche (`discard`, `renderer.autoClear = false` ist dafür nötig). Pinsel-Änderungen werden in zwei aufeinanderfolgenden Schritten angewendet, damit beide Puffer synchron bleiben. Abfragen (Zielen, Sandhöhe unter Stein/Pflanze) laufen über einen kleinen Query-Pass mit asynchronem Readback.
- Simulation CPU (Standard): JS-Granulat-Simulation mit Geschwindigkeiten (Int8), nur aktive 8³-Chunks.
- Tragfähigkeit (Kohäsion): `sup[]` = Abstand jedes festen Voxels zu tragendem Halt (kürzeste Wege, Dial). Aufliegen nach unten kostet 0, schräg aufliegen 1 (Bogenwirkung), seitlich/hängend 3, entlang der Scheibe 2; die Scheibe allein trägt nicht. Fester Sand jenseits `SPAN` bricht ab (Entwicklermenü-Regler „Feuchte“ = Wassersättigung S 0–100 %, Standard 35 %, Speicher `ameisenfarm-moisture`; daraus `sandProps(S)`: Zugfestigkeit σt = σt,max·27/4·S(1−S)² mit σt,max ≈ 1,7 kPa nach Rumpf/Kapillarbrücken (d 0,2 mm, ε 0,4); freie Spannweite L = √(2σt·t/γ), t 5 mm, γ 16 kN/m³, mind. 3 mm (≈ 33 mm bei 35 %); Schüttwinkel tan θ = tan 33° + 0,15·σt/(γ·20 mm), max. 60° → `FRICT`; `digMoist()` senkt die Grabrate bei trockenem/nassem Sand, Monaenkova 2015); unter einem Körper gilt die kürzere Spannweite `SPAN_L`. Einzelne Voxel ohne seitlichen Nachbarn kosten zusätzlich `PILLAR` (keine Ein-Korn-Türme); ruhende lose Körner mit festem Grund und ≥4 festen Nachbarn verdichten sich mit der Zeit (`consolidate`, `CONS_N` Chunks pro Durchgang, skaliert mit der Auflösung). Neu berechnet nur in Bereichen, in denen gegraben wurde, ein Körper sich bewegt hat oder etwas eingestürzt ist (Nachprüfung nach 30/90 Schritten für Folgeeinstürze); nach dem Kippen einmal das ganze Gitter.
- Starre Körper, allgemeines Modell (`addBody({mesh, material, collider?})`, Materialien in `MATERIALS`): Form wird einmal voxelisiert (geschlossenes Mesh, Paritäts-Strahlen) → Volumen, Masse, Schwerpunkt, Trägheitstensor in SI. Gewicht = eigene Masse + Sand darauf + aufliegende Körper. Tragfähigkeit: Wände/Boden/Körper voll, fester Sand `SAND.qPacked` je Kontaktfläche, loser Sand nach Terzaghi ρ·g·(d·Nq + ½·B·Nγ) (wächst mit Einbindetiefe d und Breite B). Kein Kontakt → freier Fall; zu wenig Tragkraft → einsinken (Sand wird verdrängt/zerdrückt, Masse bleibt); Schwerpunkt außerhalb der Auflage → Kippen um die Kante mit τ/I (rollt dadurch); Neigung > Reibungswinkel (`mu`) → Rutschen. Ameisen können später denselben Weg nutzen.
- Start: Das neu befüllte Terrarium wird vor dem ersten Bild bis zur Ruhe vorsimuliert (`presettle`), damit sich am Anfang nichts bewegt.
- Entwicklermenü (oben rechts): Voxelgröße 1,4–0,35 mm, Live-Statistik, „Pheromone anzeigen“ (Aus/Alle/Bau/Spur/Futter/Alarm/Wegwissen): Punktwolke je ~1-mm-Zelle (`pherViewUpdate`, 4×/s), Farbe = Art, Deckkraft = Stärke, durch den Sand sichtbar. Auswahl in `localStorage` und im Hash (`#vox45-cpu`).
- Debug-/Erweiterungs-Hook: `window.terrarium` (Gitter, `sup`, `obj`, Körper, Solver, Schwerkraft).

- Ameisenkolonie (Punktmodell, Lasius niger bei ~24 °C; `ants`, `brood`, `food`, `COL`, Parameter `ANT`/`BIO`):
  - Start auf der Oberfläche an der Startstelle `entrance` (ein Drittel von links, nahe der Frontscheibe): Königin, 8 Arbeiterinnen, Brutpaket, Honigtropfen, totes Insekt.
  - Gründung in zwei Stufen (`COL.stage` 0/1/2): Die Arbeiterinnen graben gemeinsam einen Schacht an `COL.site`, die Königin wartet bei der Brut.
    - Stufe 1 (`foundNest`, alle 10 min, `queenField(8, 40)`): Sobald eine erreichbare Stelle ≥ 8 mm tief mit ≥ 40 mm³ bedecktem Hohlraum existiert, wird die Brut dort versteckt (Unterschlupf).
    - Die erste Kammer entsteht erst, wenn eine Gräberin tiefer als 15 mm ist (Mitte ~14 mm, Boden ~17 mm).
    - Stufe 2 (`moveNest`): Ist eine Kammer mit Boden ≥ 15 mm zu > 60 % ausgegraben, zieht die Kolonie um (`setNestGoal`, neue Route `routeFrom`). Die Ammen tragen die Brut um. Die Königin folgt, wenn ≥ 30 % der Brut dort liegen oder nach 2 h. Findet sie nach 8 h keinen Weg, wird die Brut zu ihr gebracht.
    - Aushub wird 6–18 mm vom Loch als festes Kügelchen abgelegt (Kraterwall), lieber dort, wo kurz zuvor andere abgelegt haben (Zementpheromon `pherS`, τ 1000 s, Khuong 2016). Nie näher als 8 mm an Schachtmündung oder eigenem Eingang, nie näher als 6 mm an der Brut.
    - Im Nest wird Aushub nur nach > 300 s Tragen abgelegt (früher, wo frischer Aushub liegt), nur in engen Stellen (Sackgassen) oder nach 900 s, nie in Kammern oder < 6 mm von der Brut.
  - Unter der Erde = Sand darüber oder tiefer als 4 mm unter der Oberfläche (`outside`).
  - Nestform (Tschinkel 2004/2015, Gravish 2013, Khuong 2016):
    - Gänge, Grabmodell „Körperreichweite“ (Gravish 2013, Buhl 2004):
      - `freeCentre` sucht die Mitte des freien Raums um die Ameise. `freeShape` bestimmt den Anteil freier Zellen im 4,2-mm-Umkreis und die Gangachse (Hauptachse der freien Zellen im 6-mm-Umkreis).
      - Gegraben werden nur Körner ≤ `TUN_W`/2 = 2,1 mm von der Achse, ≤ 3,6 mm entlang der Achse und ≤ `ANT.reach` (2,5 mm) von der Ameise, nächste zuerst. So hat der Gang von selbst Körperbreite und wächst nur an der Spitze.
      - Nur wenn die Ameise eingeengt ist: `hemmed(f)` = 1 an der Spitze oder in zu engen Gängen, 0 im fertigen Gang (`TUN_FRAC`) und in jedem weiteren Raum, also keine Gruben. Eine Stelle ohne Grabarbeit wird 60 s nicht erneut abgetastet.
      - Knospen für neue Äste: p = 0,005 + 0,1·max(0, Nestgenossinnen im 5-mm-Umkreis − 2) + 0,15·tanh(D·0,05), in die Wand voraus, bevorzugt wo D hoch ist (Grabmarke, Modellannahme). Die Einbuchtung wächst, bis die Gangregel übernimmt (Toffin 2009, Aguilar 2018).
      - Grabspezialistinnen: 30 % der Arbeiterinnen haben die halbe Grabschwelle (`a.dk`), der Rest die doppelte (Aguilar 2018: 30 % leisten 70 % der Arbeit).
      - Unfertige Kammern ziehen Gräberinnen an.
    - Kammern: `COL.chambers`, flach (Breite je nach Tiefe 9–14 mm, Höhe 5,8 mm, über die ganze Boxtiefe). Die erste ist die Brutkammer. Weitere entstehen als Nische neben dem Gang, wenn Platz fehlt, alle bisherigen ausgegraben sind und der Abstand ≥ 12 mm + 0,25·Tiefe ist.
    - Nestgröße: Ziel `nestTarget` = 1500 mm³ + 130·(Arbeiterinnen + Brut gewichtet)^0,8 (Toffin 2009/2010). `nestVolumeStep` zählt pro Aufruf eine z-Scheibe, nur Hohlraum mit Sand darüber. Der Grabreiz fällt bei erreichtem Ziel auf 0,03.
    - `digMoist()`: Bei trockenem oder nassem Sand wird kaum gegraben.
    - Grabtempo ≈ 2–3 mm³ pro Ameise und Stunde bei jeder Auflösung (Toffin 2010, Monaenkova 2015). Ein Gang trägt ein Voxel hinaus. Danach ruht die Gräberin `DIG_REST` (= Voxelvolumen / 0,45-mm-Voxel) mal 30–60 s.
    - Aushub nie näher als 8 mm an der Schachtmündung (sonst rollt er zurück).
    - Test-Hooks: `window.__digHook(a, cell, kind, f)`, `window.__placeHook(a, p)`, `window.__dropHook(a)`, `window.__evalHook(a, kind, f, confine)` (kind: surface/tunnel/bud/chamber/newChamber); `terrarium.crumN` zählt eingestürzte Voxel.
  - Kolonie-Monitor (`MON`, Entwicklermenü):
    - Alle 30 min Koloniezeit ein Messpunkt (`monSample`, höchstens 960, danach halbe Dichte): Arbeiterinnen, Brut, Nest gegen Ziel, Grabrate, Futtereintrag, Protein im Nest, Reserven, Eiablage, Todesfälle nach Ursache.
    - Alle 2 min Diagnose (`monDiagnose`): Probleme mit Gründen, z. B. Nestbau stockt (keine Gräberinnen / Sand zu trocken oder nass / Eingang verschüttet per Breitensuche / keine Grabstelle), Kolonie schrumpft, keine Eier (Königin unterernährt), Larven hungern (kein Protein), Arbeiterinnen hungern, Sammlerinnen erfolglos, Einstürze, Zeitraffer zu langsam.
    - Anzeige: Kacheln mit Wert und Verlaufslinie (Zeigen zeigt den Wert zu dieser Zeit). Das wichtigste Problem steht als Warnzeile (`#warn`) unter dem Hinweis.
  - Werkzeug „Futter“: Honigwasser (8 mg Zucker, Tropfen 20 mg, flach aufliegend), Fruchtfliege 1,2 mg, Grillenstück 30 mg, Apfelstück, Wassertropfen 20 mg (versickert, τ 40 min, Modellkompromiss). Wird immer auf die Oberfläche gelegt. Honig und Grille werden mit gleichartigem Futter in der Nähe zusammengelegt, jede Fliege bleibt ein eigener Körper (`whole`). Zucker versickert/trocknet (τ 9 h), Beute verdirbt draußen nach 36 h. Sammeldistanz wird bis zum Rand des Futters gemessen (`foodR`), verschimmeltes Futter wird nicht gesammelt. Durstige Sammlerinnen bevorzugen Flüssiges. Wasserträgerinnen bringen den Wasserkropf heim und geben ihn per Trophallaxis ab. `COL.inSug` zählt nur an der Quelle Getrunkenes (`a.tripSug`).
  - Apfelstück: Keil (≈ 6 mm Radius, 4 mm dick, Schale rot über Shader-Attribut `sec`) als starrer Körper (`addBodyLive`, Material `apple` ρ 850, μ 0,6; liegt im Sand, Ameisen laufen herum). Enthält 10 mg Zucker und 85 mg Saft; Ameisen trinken Saft (≈ 0,03 mg Zucker pro Ladung × Saftrest/85, 10–12 % Zucker). Wird über 1,5–3 Tage braun, ist dann einen Tag überreif (weiter genutzt), danach schimmelig (gemieden) und 3 Tage später entfernt (`removeBody` gibt die Zellen frei).
  - Beute: Ganze Insekten ≤ 2 mg trägt eine Sammlerin am Stück ein (`grab`, Last `prey` mit `ref`), größere werden in 0,2-mg-Stücke zerlegt (`cut`). Sammlerinnen legen Beute bei den Larven ab (`COL.zones.larva`). Protein im Nest schimmelt nach 36–48 h (`mouldy`), auch eine leergefressene Fliegenhülle (< 25 % der Masse). Schimmel wird nicht verfüttert, nicht mit frischem Futter zusammengelegt und von Ameisen im Innendienst (Ammen nur mit p 0,1) zum Abfallplatz getragen (Last `refuse`, danach `refuse` draußen).
  - Brut nach Stadium (`broodZones`, `zoneOf`): Eier am Platz der Königin (junge Larven mit `fed` < 0,1 bleiben im Eihaufen), Larven ~5,5 mm daneben, Puppen in der nächsten ausgegrabenen (oberen) Kammer, sonst ~6 mm daneben. Die Zonen wachsen mit der Brutmenge (`zoneTol`: Eier 1,5 + 0,4·√n, sonst 2 + 0,8·√n mm). Ammen tragen Brut, die außerhalb ihrer Zone liegt, dorthin und legen sie neben gleichartige Brut (`broodSpot`). Im ersten Unterschlupf keine Sortierung. Ansprüche auf ein Brutstück (`claimed`) verfallen nach 15 min, bei Aufgabenwechsel oder Tod.
  - Larvenfütterung: Protein lässt wachsen, ohne Protein hält Zucker aus dem Kropf die Larve am Leben (kein Wachstum). `lastFed` nur, wenn wirklich gefüttert wurde, `lastProt` nur bei Protein. Liegt Protein nicht neben der hungrigen Larve, holt die Amme ein Stück (bis 2 Portionen) vom Vorrat im 15-mm-Umkreis (`takeProt`). Ohne Protein über 16 Tage wird die Larve gefressen (Brutkannibalismus, Hölldobler & Wilson 1990).
  - Gefolge der Königin: bis min(5, 2 + Arbeiterinnen/15) Ammen bleiben 10–30 min im 4-mm-Umkreis bei ihr und pflegen sie (`groomQ`).
  - Hintergrund: Der Browser hält die Seite auf dem Handy im Hintergrund an. Beim Zurückkehren (`visibilitychange`) wird die verpasste Zeit × Zeitraffer im Schnelldurchlauf nachgeholt (`catchUp`, höchstens 2 Tage Koloniezeit, größeres Zeitbudget pro Bild, Anzeige mit Fortschritt und „Überspringen“). Nicht Nachgeholtes rückt die Uhr vor, damit sie die echte Zeit zeigt. Wird der Tab ganz geschlossen, ist der Zustand verloren (kein Speichern).
  - Zeitbudget: Das Ziel pro Frame (`advCap`) passt sich an das an, was zuletzt geschafft wurde, damit keine Ameise verhungert und die Kolonieuhr nicht stehen bleibt. Die Dauer von `colonyTick` wird vom Budget des nächsten Frames abgezogen.
  - Eingemauerte Ameise schiebt sich durch den Sand nach oben (Korn und Ameise tauschen den Platz, Masse bleibt).
  - Werkzeug „+ Ameise“: Tippen setzt eine Arbeiterin ab, in einen Tunnel vor der Scheibe oder auf die Oberfläche über der getippten Stelle (`dropAnt`).
  - Jede Ameise läuft auf eigener Uhr (`a.t`). Die Kolonieuhr folgt der langsamsten. Die Arbeit pro Frame ist zeitbegrenzt (5 ms Desktop / 3 ms Handy). `effScale` zeigt die erreichte Raffung.
  - Bewegung nur durch freie Zellen (`passable`, kein Diagonal-Durchschlüpfen). Abgebissen werden nur freiliegende Körner (`pickDigCell`).
  - Felder auf ~1-mm-Raster:
    - Grabpheromon D (τ 1000 s), Spur T (Halbwertszeit 47 min, τ 4070 s, Beckers 1993)
  - Spur und Rekrutierung (Lasius niger):
    - Am Futter merkt sich die Sammlerin den Ort (`a.mem`, 1 Tag, zählt Besuche `n`) und legt auf dem Heimweg Spur pro mm: eigene Neigung `a.lay` (lognormal) × Koloniehunger × Restmenge × Kropffüllung (`foundFood`, `a.layQ`; Beckers 1993, Mailleux 2000). Gelegt wird nur draußen und bis 10 mm hinter dem Eingang; erfahrene Sammlerinnen legen draußen auch auf dem Hinweg 30 %. Auf starker Spur weniger (Ersatz für den Gedränge-Effekt, Czaczkes 2013). Eine weggetragene Fliege bekommt keine Spur. Heimweg mit Futter fast gerade (Pfadintegration).
    - Im Nest regt sie bei Kontakten Nestgenossinnen an (`recruit`, bis 5 min nach dem Abladen, höchstens 2 pro Ausflug): > 40 Tage p 0,2, > 25 Tage 0,08, sonst 0,01, mal Koloniehunger; Ammen an der Brut nicht (Modellannahme). Rekrutierte ohne Fund kehren nach 3–5 min draußen heim.
    - Folgen: Anziehung T²/(T²+9) (Deneubourg 1990), Richtung über das Futterwegfeld `pherF`, gültig solange die Spur lebt (`fGet`/`tGet`). Pro cm verliert sie die Spur mit ~15 % kurz (Erkunden). Spur verloren → 30 s Schleife zurück zur letzten Spurstelle. Erfahrung (Besuche) verschiebt das Gewicht von der Spur zum Ortsgedächtnis (Grüter 2011).
    - Leere Quelle (Gedächtnisort oder Spurende ohne Futter): 1–3 min suchen, dann heim, Innendienst, 30 min die Spur ignorieren (`ignoreT`).
    - Revier (Heimrevier, kein Territorium): Jede Arbeiterin draußen markiert den Boden schwach (Fußspuren-Kohlenwasserstoffe, `pherM`, 0,05 pro mm, τ 5 Tage; Devigne & Detrain 2002, Lenoir 2009). Auf wenig markiertem Boden wird weniger Spur gelegt (× 0,5 + 0,5·M/(M+5), geschätzt) und Kundschafterinnen kehren öfter um (p 0,02/mm/(1+M)), so wächst das bekannte Gebiet schrittweise (Devigne et al. 2004). Ansicht „Revier“ (gelb).
    - Nach jedem Ausflug kurze Pause im Nest, 30–300 s × (1,5 − Hunger) (`tripDone`).
    - Sättigung: Trophallaxis und Königinfütterung zählen den Kropfinhalt mit, satte Tiere lehnen ab. Ist die Kolonie satt, bleibt Futter liegen und volle Sammlerinnen warten im Nest.
    - Ansicht zeigt nur frische oder verstärkte Signale (Werte unter 30 % der Sättigung ausgeblendet)
    - Routen: zum Ausgang (`pherH`), zur Brut (`pherB`), zum Futter (`pherF`)
    - Alarm A
  - Aufgaben über altersabhängige Antwortschwellen (`chooseTask`, Reize in `colonyStimuli`): Brutpflege (jung), Bauen (mittel), Futtersuche (alt), Innendienst, Bestattung.
  - Verhalten:
    - Graben mit Abtransport und Krater
    - Brut eintragen/sammeln, Larven mit Protein füttern, Königin füttern, Schlüpfhilfe
    - Futter: Honig trinken (Kropf), Beute zerlegen und als Vorrat an die Brut bringen, Rekrutierungsspur
    - Trophallaxis, Antennenkontakt
    - Tote nach 1 h zum festen Abfallplatz
    - Alarm beim Verschütten: Die Verschüttete gibt alle 60 s eine Duftwolke ab (`alarmPuff`, Radius 5 mm, τ 35 s, durch Sand auf 25 % gedämpft; Bossert & Wilson 1963). „Aggressiver Alarm“ (Wilson & Regnier 1971): wenig lockt an, viel erregt (Kreisen am Herd), keine Flucht. Andere beißen den Sand neben einer Verschütteten im 3-mm-Umkreis weg, solange sie wirklich festsitzt (`trapped`, `COL.rescues`; Modellannahme nach Lasius grandis, Hollis & Nowbahari 2013). Liegt der Herd ≤ 10 mm vom Brutstapel, tragen Ammen Brut weg und tiefer (Hölldobler & Wilson 1990). Alarm hält 60–180 s an, die Königin reagiert nicht.
    - Nach einem Einsturz werden die gelernten Wege (`pherH`, `pherB`, `pherF`) sowie Spur und Grabmarke dort mit 2 mm Rand vergessen und neu gelernt (`routeForget` über `onCrumble`).
    - leichter Tag-/Nachtrhythmus
  - Physiologie (`colonyTick`): Reserve in Tagen, Verdauung aus dem Kropf, Tod durch Hunger/Alter/Durst/Krankheit (`COL.deaths`). Ei 14 / Larve 21 / Puppe 16 Tage, Larven brauchen 1,0 mg Protein (`larvaProtein`).
    - Lebensdauer Arbeiterin: Weibull (k 1,5, λ 400 Tage), bedingt auf das Startalter (`wLife`).
    - Eiablage: `eggRate(w)` = min(30, 1 + 0,05·w) pro Tag (w = Arbeiterinnen), braucht Reserve (`eggEnergy` 0,3) und Protein der Königin (`prot`, Start und max. 0,4 mg ≈ 40 Eier, 0,01 mg pro Ei; das Gefolge füllt aus dem Proteinvorrat nach, 0,02 pro Pflege). Ohne Protein legt sie aus dem Fettkörper noch ~0,5 Eier pro Tag (`lowEgg`); die Diagnose meldet erst nach 2 Tagen ohne Proteineintrag (`COL.lastProtIn`). Brut höchstens max(20, 2·w).
    - Wasser: `a.wat` in Tagen (max. 3). Verlust draußen höher, im trockenen Sand höher (`watLoss`). Unter der Erde trinken sie aus feuchtem Sand (Feuchte ≥ 12 %, sichtbare Wasserfilme); Honigwasser, Apfelsaft und der Wassertropfen füllen nur den Wasserkropf (`wcrop`), der in `wat` übergeht. Durst der Kolonie (`COL.thirst`) erhöht den Sammelreiz. Eier und Larven trocknen erst bei Feuchte < 4 % aus (darüber ist die Porenluft fast gesättigt; Puppen langsamer).
    - Pilz (Metarhizium/Beauveria, Modellannahmen): Sporenlast `a.spo` (τ 24 h, max. 2). Sporen keimen erst nach 12 h (`BIO.germ`, `a.spoAt`), dann Eindringen mit Rate 0,03·spo pro h; tödlich mit p = min(1, spo), sonst immun (`a.imm`, Eindringen × 0,3; Konrad 2012). Tod nach 2–4 Tagen (`infAt`/`dieAt`); Todkranke verlassen am letzten Tag das Nest und legen Brut sofort ab (Temnothorax/Formica, für Lasius übertragen). Quellen: Schimmelfutter mit Insektenpathogen (`f.patho`, 2 %, meist Saprophyten), Kontakt (1 % Austausch; Stroeymeyt 2018), Pilzleichen sporen nach 4–6 Tagen nur bei Feuchte ≥ 20 % (`sporing`, je Begegnung 0,5, Sperre 10 min, Abstand 1,5 mm). Sozialimmunität: Nestgenossinnen putzen sporenbelastete Tiere (spo > 0,2, entfernt 35 %, Putzerin nimmt 3 % auf; Ugelvig & Cremer 2007); Selbstputzen × 0,7 und viel häufiger ab spo > 0,1 (Tragust 2013).
    - Monitor: Kachel Wasser, Todesfälle nach Hunger/Alter/Durst/Pilz, Diagnosen Durst, Brut trocknet aus, Pilz im Nest, Königin ohne Protein.
  - UI:
    - Zeitraffer 1–10000× (nur Ameisen)
    - Uhr oben links
    - „Ameise“ verfolgt reihum alle lebenden Tiere inkl. Königin, Zustand im Hinweis
    - Statistik mit Kolonie-Zusammenfassung
- Darstellung maßstabsgetreu (Lasius niger): Arbeiterin 4 × 1,1 mm, Königin 8,5 mm, Ei 0,5 mm, Larve bis 3 mm, Kokon 4,5 mm; Körper in Laufrichtung ausgerichtet, Last zwischen den Mandibeln. Sichtbares Sandkorn ≈ 0,4 mm.
- Kamera: links drehen, mittlere/rechte Maustaste verschieben (auf den Terrarienbereich begrenzt, auch bei aktivem Werkzeug), Mausrad/zwei Finger zoomen. Button „Zentrieren“ gleitet in 0,45 s zurück zur Startansicht (beendet das Verfolgen).
- Durchsicht (Button): Sand halbtransparent. Ein zweiter Shader-Marsch hinter der Oberfläche (`uXray`, auf die Boxtiefe begrenzt) färbt von Sand umschlossene Hohlräume dunkel, damit Tunnel und Kammern sichtbar werden. Ameisen, Brut und Futter werden darüber gezeichnet.

## Nächster Schritt
Ameise als Modell mit Körper (Dreifußgang-Animation). Offene Punkte der Experten:
- Biologie: Umlagern nach Feuchte, Rekrutierung im Nest, Eiablage an Protein koppeln.
- Performance: InstancedMesh für Kolonie-Objekte, Zwischenspeicher in `antMove`, Raster statt O(n)-Suchen, `supSolveDirty` ins Zeitbudget, `queenField` speicherschonender.

## Hinweise
- Performance-Abwägungen (spürbare Mehrkosten gegen Realismus/Optik) mit dem Nutzer absprechen, bevor sie festgelegt werden: Messwert und Alternativen nennen.
- Jede Änderung am Ameisenverhalten vom Projekt-Agenten `ameisen-experte` (`.claude/agents/ameisen-experte.md`) biologisch gegenprüfen lassen, bevor sie veröffentlicht wird.
- Verhaltensregeln und Pheromone zusätzlich vom `ameisen-verhaltensexperte` (`.claude/agents/ameisen-verhaltensexperte.md`) prüfen lassen, Lebenszyklus, Ernährung, Physiologie und Umwelt vom `biologe` (`.claude/agents/biologe.md`).
- Vor jeder Veröffentlichung im Browser prüfen: Sandmenge bleibt erhalten, beide Puffer identisch, keine schwebenden Körner.
- Ziel: läuft flüssig auf Handys (adaptive Pixeldichte, kleinere Voxel nur auf Desktop).
