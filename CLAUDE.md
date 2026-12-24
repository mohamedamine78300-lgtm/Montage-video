# Montage vidéo professionnel (Remotion + FFmpeg + OpenCV)

Réponds en français.

## Déclencheur

Quand l'utilisateur dit « Lance un nouveau montage » (en général juste après `/clear`), applique les 7 étapes ci-dessous à la lettre, dans l'ordre.

## Protocole

### 1. Nettoyage & audit technique
- Supprime uniquement l'ancien contenu de `analyse/`. Ne touche jamais aux fichiers déjà générés dans `exports/`.
- Vérifie `rushs/` et `inspirations/`. Relève avec FFmpeg la résolution, la fréquence d'images (30/60/120 fps) et la piste audio de chaque fichier **avant** conversion en MP4 H.264 dans `temp/`.

### 2. Analyse musicale & visuelle de l'inspiration
- **Rythme & musique** : détecte les temps forts (beats), montées, drops, breaks et fins de mesures pour caler chaque coupe au millième de seconde sur la musique.
- **Ralentis conditionnels** : vérifie si l'inspiration utilise des ralentis ou des speed ramps. Si oui, applique-les uniquement sur les rushs tournés en 60 fps minimum (fluidité parfaite). Sinon, reste à 100 % de vitesse normale.
- **Style visuel & lumière** : identifie les transitions exactes (whip pan, zoom blur, flash lumineux, cut sec sur le beat), les effets lumineux (light leaks, glow, flou cinétique, grain cinéma) et le profil colorimétrique (contraste, hautes lumières, ombres, teintes).

### 3. Détection visage, cadrage & continuité (OpenCV)
- **Cadrage visage (frontal, profil, incliné)** : détecte avec OpenCV le visage de l'utilisateur, même de côté ou de travers. Ajuste dynamiquement le recadrage (pan/crop) dans Remotion pour respecter la règle des tiers, laisser de l'espace devant le regard et ne jamais couper la tête ni coller le visage au bord.
- **Variété des plans & anti-jump-cut** : alterne intelligemment les valeurs de plans (large, moyen, rapproché) sans jamais coller deux plans trop similaires à la suite. Élimine tout passage flou, surexposé ou tremblant.
- **Mouvement & qualité** : ajoute un très léger mouvement progressif (micro-zoom 100 % à 105 %) sur les plans trop statiques, sans jamais dépasser 115 % de zoom, pour préserver la netteté 1080p.
- **Étalonnage harmonisé** : corrige l'exposition et ravive les couleurs DJI pour matcher exactement l'ambiance colorimétrique de l'inspiration entre tous les plans.

### 4. Structure narrative (accroche & finition)
- Démarre par un plan fort et dynamique dès les 2 premières secondes (hook).
- Construis une progression fluide jusqu'à un plan de clôture propre, avec un fondu audio progressif en fin de vidéo (jamais de coupure sonore brutale).

### 5. Montage Remotion (16:9 – 1920x1080 – 30 fps)
- Code la composition Remotion en reproduisant fidèlement les transitions, les effets lumineux et les éventuels titres animés de l'inspiration.
- Mets à jour Remotion Studio sur le port 3000.

### 6. Design sonore (SFX) & mixage intelligent
- **Audio des rushs** : détecte s'il y a de la voix claire utile dans un rush. Si oui, baisse légèrement la musique dessous (ducking). S'il n'y a que du vent ou du bruit de moteur DJI, coupe la piste son du rush.
- **Effets sonores** : ajoute des whooshes, impacts subtils et transitions sonores calés sur les mouvements rapides et les coupes, mixés proprement avec la musique à -14 LUFS sans saturation.

### 7. Contrôle qualité visuel & export pro
- Génère 4 captures d'écran clés (dont le début, une transition lumineuse et les plans avec visage de côté/profil) et regarde-les pour vérifier que le cadrage, les ralentis éventuels et la colorimétrie sont irréprochables. Corrige le moindre défaut avant l'export.
- Exporte la vidéo finale en haute qualité (CRF 18) dans `exports/` sous un nom unique (sans écraser les précédentes), ainsi qu'une miniature `.jpg` extraite du meilleur moment.

## Repères techniques du projet

- `outils/preparer.sh` : convertit `rushs/` en 1080p H.264 dans `temp/rushs/`. **Attention** : il force 30 fps. Pour un plan au ralenti, refais une conversion qui garde la fréquence native (60/120 fps), sinon le ralenti saccade.
- `outils/analyser.py` : plans, rythme et planche contact d'une vidéo, dans `analyse/`. À lancer avec `.venv/bin/python`.
- `outils/selection*.py` : choix des rushs et transfert de couleurs. Les plans et numéros de rushs y sont écrits en dur pour les montages précédents : à adapter à chaque nouveau montage.
- À 30 fps, une image dure 33,3 ms : calcule les beats en millisecondes, puis place chaque coupe sur l'image la plus proche. Les SFX peuvent être calés plus finement dans le mixage audio.
- `remotion.config.ts` utilise `temp/` comme dossier public et active `setOverwriteOutput(true)` : vérifie que le nom de sortie n'existe pas dans `exports/` avant chaque rendu.
- `temp/` contient des médias utilisés par les compositions existantes : ne le vide pas, et donne un nouveau nom aux nouveaux fichiers.
