# Règles Permanentes de Montage Vidéo (Remotion + FFmpeg)

À chaque demande de montage, appliquer STRICTEMENT ces règles sans que j'aie besoin de les rappeler :

## 1. Stack & Format (Anti-Bug / Anti-Déformation)
- **Moteur unique** : Remotion (React) + FFmpeg + script Python d'analyse (`.venv/bin/python`).
- **Format obligatoire** : Paysage **16:9** (`1920x1080`), **60 fps**.
- **Anti-déformation** : Toujours utiliser `objectFit: "cover"` dans Remotion (et `scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1` côté FFmpeg) pour remplir l'écran sans jamais écraser ou étirer les vidéos.
- **ZÉRO Texte** : Interdiction absolue d'ajouter des sous-titres, paroles ou mots à l'écran.

## 2. Gestion des Rushs (100 % Utilisés + En Vrac)
- **Aucun tri ni renommage requis** : Scanner tous les fichiers vidéo (`.mp4`, `.mov`, `.mkv`, `.avi`) présents dans `public/input/` (ou `input/`).
- **100 % des vidéos utilisées** : Chaque fichier du dossier doit apparaître dans le montage final (aucun oubli).
- **Mélange aléatoire** : Mélanger l'ordre des clips à chaque génération, **SAUF** les fichiers contenant `debout` et `assis` dans leur nom qui doivent toujours être placés à la toute fin dans l'ordre `debout` puis `assis`.

## 3. Rythme "Rafale" (`PySceneDetect` + `aubio`)
- Si `reference.mp4` est présent, l'analyser avec `scenedetect -i reference.mp4 detect-adaptive --threshold 2.0 list-scenes` pour copier son découpage exact (rafales ultra-rapides de 4 à 5 plans/seconde de `0.20s` à `0.30s` alternées avec des plans plus posés de `0.60s` à `0.80s`).
- Utiliser `aubio` sur la piste audio (`audio.mp3` ou l'audio de `reference.mp4`) pour caler chaque coupe sur un temps fort réel et adapter la durée totale afin que **100 % des vidéos** du dossier rentrent dans le montage.

## 4. Effets Visuels & Transitions dans Remotion (Haute Dynamique)
- **Punch Zoom** : Micro-zoom fluide (`scale: 1.0 -> 1.08`) sur les plans d'action.
- **Speed Ramp** : Accélération légère (`playbackRate` dynamique) en entrée de plan.
- **Transitions rapides (0.10s à 0.15s)** : Alterner flashs blancs rapides, glissements latéraux rapides et zoom-in entre les plans standards.
- **Étalonnage cinéma** : Contraste et saturation légèrement renforcés (`filter: "contrast(1.15) saturate(1.12)"`) avec léger vignettage.
- **Séquence Finale (`debout` -> `assis`)** : **Coupe sèche (`hard cut`)** sans fondu ni transition entre `debout` et `assis` pour préserver l'illusion sur trépied fixe, avec un **camera shake** (secousse de 3px sur `0.15s`) + impact sonore grave au moment du passage assis, suivi d'un fondu au noir final (`0.6s`).


## 5. Règles Permanentes et Obligatoires
Ces règles s'appliquent AUTOMATIQUEMENT à CHAQUE demande de montage vidéo, sans exception et sans que l'utilisateur ait besoin de les rappeler.

**PRIORITÉ ABSOLUE**
- Toujours lire ce fichier CLAUDE.md avant de commencer un montage.
- Ne jamais ignorer une règle pour gagner du temps.
- Ne jamais remplacer un effet demandé par un effet simplifié sans autorisation.
- Ne jamais supprimer, déplacer ou renommer les rushs originaux.
- Ne jamais commencer le rendu avant d'avoir préparé et vérifié la timeline.
- En cas de conflit entre deux règles, respecter les exceptions explicitement définies.
- Si une règle est techniquement impossible à appliquer, expliquer précisément pourquoi plutôt que de prétendre l'avoir exécutée.

## 6. Contrôle Avant Chaque Export
Avant chaque export, vérifier obligatoirement :
1. Tous les fichiers vidéo du dossier source sont présents dans la timeline.
2. Aucun rush n'a été oublié.
3. Les fichiers `debout` et `assis` sont correctement positionnés.
4. Le format est bien 1920x1080.
5. La fréquence est de 60 FPS.
6. Aucune déformation d'image n'est présente.
7. Aucun texte ou sous-titre n'a été ajouté.
8. Les transitions et effets sont correctement exécutés.
9. La musique et les effets sonores sont synchronisés.
10. La séquence finale respecte exactement les règles spéciales.
11. Le rendu final est lisible et ne présente aucune erreur technique.

## 7. Analyse et Fidélité à la Référence
La vidéo d'inspiration est le modèle de référence du montage.

Ne jamais confondre ces quatre étapes, obligatoires et distinctes :
- Analyse de la vidéo.
- Reconstruction de sa timeline.
- Reproduction de ses effets.
- Vérification du résultat.

Si une référence est fournie, ne pas inventer un nouveau style de montage. Reproduire au maximum sa structure, son rythme, ses transitions, ses effets, son ambiance sonore et sa colorimétrie avec les rushs disponibles.

**Priorité entre la référence et la section 4**
- **Avec une référence** : suivre son style (effets, transitions, colorimétrie) ; la section 4 ne sert qu'à compléter ce que la référence ne montre pas.
- **Sans référence** : appliquer la section 4 telle quelle.
- **Dans tous les cas** : 1920x1080 à 60 FPS, aucun texte, 100 % des rushs utilisés et séquence finale `debout` puis `assis` selon ses règles spéciales.

## 8. Interdiction de Livraison Incomplète
Un montage n'est considéré comme terminé que lorsque :
- Le rendu a été généré intégralement.
- Le fichier exporté a été contrôlé.
- Les erreurs détectées ont été corrigées.
- Les règles de ce CLAUDE.md ont été vérifiées.

À chaque nouveau montage, appliquer automatiquement l'intégralité de ces règles permanentes.
