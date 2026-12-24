# Studio de post-production cinéma, vlog & travel (Remotion + WebGL + FFmpeg + OpenCV)

Réponds en français.

## Déclencheur

Quand l'utilisateur dit « Lance un nouveau montage » (en général juste après `/clear`), applique les 7 étapes ci-dessous à la lettre, dans l'ordre.

## Standard image par défaut (tous les montages)

Couleurs vives, image ultra-nette, export 1080p (la 4K uniquement si l'utilisateur la demande). S'applique sauf demande contraire explicite, et passe avant le look terne ou sombre d'une inspiration : on reprend son ambiance (teintes, lumière), jamais sa désaturation ni sa mollesse.

1. **Couleur** : LUT `Vif_Cinema_HD` (`outils/luts.py`). Noirs propres, hautes lumières douces et non brûlées, saturation sélective des couleurs franches (rouge, jaune, orange, bleu : vêtements, néons, feux), peau naturelle. Une autre LUT seulement si l'utilisateur la demande.
2. **Exposition** : règle `--gamma` plan par plan (0,88 à 1,25) avant la LUT. Baisse-le si des blancs brûlent.
3. **Netteté** : `outils/etalonner.py` débruite légèrement, étalonne en 16 bits, puis accentue (`cas` 0,45 + `unsharp` 0,45 sur la luminance). Contrôle à 100 % : ni halo clair autour des contours, ni bruit accentué dans les ciels. Sinon, baisse `--nettete`.
4. **Source** : extrais toujours les plans du montage depuis les originaux de `rushs/` avec `outils/etalonner.py`, dans `temp/<montage>_plans/`, un seul plan à la fois (mémoire). Il les ramène à 1440 px de petit côté, ce qui laisse la marge du recadrage en 1080p ; ajoute `--hauteur 0` (définition native) pour un export 4K ou pour recadrer un rush horizontal en vertical. Les copies 1080p de `temp/rushs/` ne servent qu'à l'analyse. La LUT est déjà dans le plan : ne remets pas `lutCinema` dans Remotion.
5. **Halo léger** : `opticalHalation` à 0,25 / 0,08 au plus en continu (seuil 0,9) ; au-delà, il voile l'image et mange le piqué.
6. **Export** : `outils/exporter.sh` sort en 1080p (1920x1080, ou 1080x1920 pour une composition verticale), CRF 16, preset `slow`. Seulement si l'utilisateur demande la 4K : `UHD=1` devant la commande, la même composition est alors rendue à l'échelle 2.

## Protocole

### 1. Nettoyage & audit technique
- Supprime uniquement l'ancien contenu de `analyse/`. Ne touche jamais aux fichiers déjà générés dans `exports/`.
- Vérifie `rushs/` et `inspirations/`. Relève avec FFmpeg la résolution, la fréquence d'images (30/60/120 fps) et la piste audio de chaque fichier **avant** conversion en MP4 H.264 dans `temp/`.

### 2. Analyse musicale & visuelle de l'inspiration
- **Rythme & musique** : détecte les temps forts (beats), montées, drops, breaks et fins de mesures pour caler chaque coupe au millième de seconde sur la musique.
- **Impacts pour les titres** : si un mot ou un titre doit apparaître en gros en rythme avec la musique, détecte les impacts précis (« boom », kicks, drops) de la piste audio avec Python/Librosa. Ils servent à la typographie cinétique de l'étape 5.
- **Ralentis conditionnels** : vérifie si l'inspiration utilise des ralentis ou des speed ramps. Si oui, applique-les uniquement sur les rushs tournés en 60 fps minimum (fluidité parfaite). Sinon, reste à 100 % de vitesse normale.
- **LUT et genre (automatique)** : lance `.venv/bin/python outils/analyser_style.py inspirations/<fichier>`. Il écrit `analyse/style.json` : le genre (`vlog`, `travel`, `epique`, `rythme`), la LUT la plus proche parmi celles du pack, ou une LUT sur mesure si aucune ne convient, et les doses d'effets. Le genre et les doses servent, mais la LUT du montage reste `Vif_Cinema_HD` (voir le standard image). Regarde `analyse/style.jpg` (rush / rush étalonné / inspiration) avant de valider ; corrige avec `--genre` ou une autre LUT si l'œil n'est pas d'accord avec la mesure.
- **Style visuel & lumière** : identifie les transitions exactes (whip pan, zoom blur, flash lumineux, cut sec sur le beat), les effets lumineux (light leaks, glow, flou cinétique, grain cinéma) et le profil colorimétrique (contraste, hautes lumières, ombres, teintes).

### 3. Détection visage, cadrage & continuité (OpenCV)
- **Découpe intensive des longs rushs — multi-cutting (règle stricte)** : les vidéos de `rushs/` sont longues (souvent plusieurs minutes). Ne jamais hésiter à les découper en nombreux segments courts et variés :
  1. Analyse l'intégralité de chaque longue vidéo, du début à la fin, avec OpenCV.
  2. Découpe chaque vidéo longue en 10 à 20 micro-plans distincts (de 1,5 à 4 secondes chacun), en capturant chaque changement d'angle, de mouvement caméra, de décor ou d'expression de visage.
  3. Interdiction absolue de ne prendre qu'un seul extrait par fichier : exploite 100 % de la longueur de tous les fichiers pour avoir assez de matière et tenir facilement toute la durée demandée (30 s, 45 s, 1 min ou plus), sans temps mort ni répétition.
  4. Rush trop court pour 10 micro-plans (moins de 15 s environ) : tires-en autant de segments distincts que sa durée le permet, sans jamais réutiliser les mêmes images.
- **Cadrage visage (frontal, profil, incliné)** : détecte avec OpenCV le visage de l'utilisateur, même de côté ou de travers. Ajuste dynamiquement le recadrage (pan/crop) dans Remotion pour respecter la règle des tiers, laisser de l'espace devant le regard et ne jamais couper la tête ni coller le visage au bord.
- **Outil de cadrage** : `outils/cadrage.py` (YuNet : face, profil, tête inclinée jusqu'à 90°) produit une trajectoire lissée sans à-coups pour `<CadrageVisage>` et la position des visages pour `<CinematicTypography>`. Regarde toujours l'aperçu `.jpg` : si l'utilisateur est de dos, l'outil peut suivre un passant. Dans ce cas, utilise `--zone`, ou pas de suivi du tout.
- **Variété des plans & anti-jump-cut** : alterne intelligemment les valeurs de plans (large, moyen, rapproché) sans jamais coller deux plans trop similaires à la suite. Élimine tout passage flou, surexposé ou tremblant.
- **Mouvement & qualité** : ajoute un très léger mouvement progressif (micro-zoom 100 % à 105 %) sur les plans trop statiques, sans jamais dépasser 115 % de zoom, pour préserver la netteté.
- **Ralentis** : uniquement si l'inspiration ou l'émotion du plan le justifie, et uniquement sur un rush à 60 i/s ou plus, avec `outils/ralenti.py` (il refuse les autres). Il garde les vraies images tant qu'elles suffisent (60 i/s à 50 %) et n'emploie le flux optique `minterpolate` qu'en dessous. Regarde le résultat : le flux optique peut déformer les mains, les roues et les feux d'artifice.
- **Étalonnage harmonisé** : corrige d'abord l'exposition de chaque plan, puis applique la même LUT à tous avec `outils/etalonner.py` (standard image ci-dessus). Les plans doivent être raccord entre eux et vifs.

### 4. Structure narrative (accroche & finition)
- Démarre par un plan fort et dynamique dès les 2 premières secondes (hook).
- Construis une progression fluide jusqu'à un plan de clôture propre, avec un fondu audio progressif en fin de vidéo (jamais de coupure sonore brutale).

### 5. Montage Remotion (16:9 – composition et export 1920x1080 – 30 fps)
- Code la composition Remotion en reproduisant fidèlement les transitions, les effets lumineux et les éventuels titres animés de l'inspiration.
- **Effets (`src/effects/`)** : dose-les avec `analyse/style.json`. `src/MontageFeux.tsx` est le modèle à suivre : `prismSpeedBlur` → `anamorphicLensFlare` → `opticalHalation`, à passer à `<CinemaVideo effects>`, sur des plans déjà étalonnés. Le standard image prime sur les colonnes LUT et Halation / Glow du tableau.

  | Genre | LUT force | Halation / Glow | Flare | Prisme | Caméra portée |
  |---|---|---|---|---|---|
  | Vlog dynamique | 0.7 | 0.15 / 0.12 | 0 | 0.5 | 0.6 |
  | Travel | 0.8 | 0.35 / 0.22 | 0.15 | 0.6 | 0.7 |
  | Cinématique épique | 0.9 | 0.55 / 0.3 | 0.35 | 0.7 | 0.5 |
  | Montage rythmé | 0.85 | 0.4 / 0.2 | 0.2 | 1 | 0.9 |

  Le prisme ne sert que sur les accélérations et les impacts de basse. La caméra portée ne s'ajoute pas à un rush déjà tenu à la main. Le zoom total (cadrage × micro-zoom × caméra portée) reste sous 115 %.
- **Texte uniquement au début (règle prioritaire)** : les vidéos sont cinématiques. Le seul texte autorisé est le grand mot d'ouverture (ex. « SYDNEY »). Ensuite, aucun mot jusqu'à la fin : pas de titre sur les plans, de compte à rebours, de vœux ni de mot de clôture, même si l'inspiration en contient, sauf demande explicite.
- **Typographie cinétique & découpage syllabique sur le beat (règle stricte)** : lorsqu'un mot ou un titre (ex. « SYDNEY », « PARIS », « DUBAÏ », ou tout mot indiqué dans le prompt ou présent dans l'inspiration) doit apparaître en gros à l'écran en rythme avec la musique :
  1. Pars des impacts rythmiques (« boom », kicks, drops) détectés avec Librosa à l'étape 2.
  2. Découpe le mot en syllabes ou en blocs percutants (ex. « SYD » sur le 1er boom, puis « NEY » ou « SYDNEY » complet sur le 2e) et affiche chaque étape sur l'image exacte de chaque impact.
  3. Anime proprement dans Remotion : apparition instantanée ou léger zoom-punch de 115 % à 100 % avec une courbe spring rapide, typographie épaisse, ombre portée ou contour net pour rester ultra-lisible.
  4. Garde le texte parfaitement centré ou aligné selon la composition, sans jamais masquer le visage détecté par OpenCV.
- Mets à jour Remotion Studio sur le port 3000.

### 6. Design sonore (SFX) & mixage intelligent
- **Moteur sonore** : `outils/sound_engine.py mixer mix.json temp/<nom>.wav` (format du JSON en tête du fichier) fabrique whooshes, risers, sub-bass drops, impacts et ambiances, détecte la voix (Silero VAD), baisse la musique de 10 dB dessous, coupe les rushs sans voix et sort à -14 LUFS. `outils/sound_engine.py voix rushs/*` liste les passages parlés. Une voix détectée peut être celle d'une chanson ou d'un passant : vérifie avant de la garder.
- **Audio des rushs** : détecte s'il y a de la voix claire utile dans un rush. Si oui, baisse légèrement la musique dessous (ducking). S'il n'y a que du vent ou du bruit de moteur DJI, coupe la piste son du rush.
- **Effets sonores** : ajoute des whooshes, impacts subtils et transitions sonores calés sur les mouvements rapides et les coupes, mixés proprement avec la musique à -14 LUFS sans saturation.
- **Adaptation de durée & remix audio intelligent** :
  1. Si la durée demandée (ex. 30 s) dépasse celle de l'inspiration (ex. 15 s), prolonge la musique de l'inspiration en coupant et en bouclant précisément sur les mesures (beats) avec Python/Librosa et FFmpeg, pour un raccord totalement invisible.
  2. Applique des effets audio dynamiques selon le rythme de la vidéo : filtre étouffé (low-pass) juste avant un drop, montée de tension (riser), whooshes sur les transitions rapides, impacts de basse sur les gros titres rythmés et fondu progressif en fin de vidéo.
  3. Si un fichier audio est déposé dans `musiques/`, utilise-le comme piste principale à la place du son de l'inspiration.

### 7. Contrôle qualité visuel & export pro
- Génère 4 captures d'écran clés (dont le début, une transition lumineuse et les plans avec visage de côté/profil) et regarde-les pour vérifier que le cadrage, les ralentis éventuels et la colorimétrie sont irréprochables. Corrige le moindre défaut avant l'export.
- Exporte en qualité Master (1080p, H.264, CRF 16, preset slow, profil couleur bt709) avec `bash outils/exporter.sh <Composition> <nom> <seconde_miniature>`. Le script choisit un nom unique sans rien écraser, extrait la miniature `.jpg` au meilleur moment et vérifie la conformité du fichier. Il rend par tronçons de 60 images quasi sans perte, puis encode en `slow` une fois Chrome fermé (les deux ensemble saturent 8 Go en 4K). Un tronçon qui échoue est recommencé ; après trois échecs, relance avec `REPRISE=<dossier affiché>` pour garder ce qui est fait. Mesuré en 4K sur 2 cœurs : environ 4,5 s par image pour le rendu et 1,5 s pour l'encodage, soit 1 h pour 20 s de vidéo ; le 1080p est plus rapide, mesure-le avant d'annoncer une durée. Ferme Remotion Studio pendant l'export.

## Repères techniques du projet

- `outils/preparer.sh` : convertit `rushs/` en 1080p H.264 dans `temp/rushs/`. **Attention** : il force 30 fps. Pour un plan au ralenti, refais une conversion qui garde la fréquence native (60/120 fps), sinon le ralenti saccade.
- `outils/analyser.py` : plans, rythme et planche contact d'une vidéo, dans `analyse/`. À lancer avec `.venv/bin/python`.
- `assets/luts/` : 6 LUTs `.cube` 33x33x33 (`Vif_Cinema_HD` par défaut, `Kodak_2383_Cinema`, `Teal_Orange_Blockbuster`, `Clean_Vlog_Natural`, `Moody_Dark_Travel`, `Golden_Hour_Warm`), générées par `outils/luts.py`, qui les copie aussi dans `temp/luts/` pour Remotion. `outils/luts.py --apercu video.mp4 2` les compare sur une image. Elles attendent du Rec.709 : un rush en D-Log M ou HLG doit d'abord être converti.
- `assets/modeles/` : détecteurs de visage (YuNet) et de voix (Silero VAD).
- Rendu : toujours `--gl=swangle` (les effets sont en WebGL2). Teste sur des images fixes ou à `--scale=0.5` avant l'export complet : avec tous les effets, il est long. Lance-le en arrière-plan et mesure le temps sur 10 à 20 images (`--frames`) avant de l'annoncer.
- `outils/selection*.py` : choix des rushs et transfert de couleurs. Les plans et numéros de rushs y sont écrits en dur pour les montages précédents : à adapter à chaque nouveau montage.
- À 30 fps, une image dure 33,3 ms : calcule les beats en millisecondes, puis place chaque coupe sur l'image la plus proche. Les SFX peuvent être calés plus finement dans le mixage audio.
- `remotion.config.ts` utilise `temp/` comme dossier public et active `setOverwriteOutput(true)` : vérifie que le nom de sortie n'existe pas dans `exports/` avant chaque rendu.
- `temp/` contient des médias utilisés par les compositions existantes : ne le vide pas, et donne un nouveau nom aux nouveaux fichiers.
