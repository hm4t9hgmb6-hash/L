# dealmarket — boucle de motion design

Boucle de 16 s (8 mesures à 120 BPM) qui montre le deal des deux côtés : le commerçant
publie une offre, elle apparaît sur la carte, le client l'ouvre en aperçu puis la réserve,
le commerçant est prévenu. Une seule forme traverse toute la boucle sans jamais être coupée : elle change
de taille, d'arrondi et de couleur à chaque état, et le curseur déclenche chaque
changement par un vrai clic ou un vrai glissement.

Formats livrés : carré 1440 × 1440 et vertical 1080 × 1920, à 60 images/s.

## Principe

`index.html` contient toute l'animation. `seek(t)` calcule chaque style à partir du temps,
sans transition CSS, sans minuteur et sans état conservé d'une image à l'autre.

- **Ressorts** : chaque valeur est une somme de réponses indicielles de ressorts en forme
  close, une par changement de cible. Les clés de la boucle précédente sont incluses, donc
  `seek(t)` est exactement périodique et la dernière image raccorde avec la première
  (positions et vitesses comprises).
- **Couleurs** : interpolées en OKLab. Les bascules noir ↔ blanc ou noir ↔ orange
  passent par un ressort plus rapide que la géométrie, pour éviter les demi-teintes boueuses.
- **Indicateur d'onglet et bouton de l'interrupteur** : leurs deux bords suivent deux
  ressorts différents, si bien que le bord avant s'étire.
- **Curseur « Remise »** : manipulation directe. La main file à vitesse constante, un cran
  de 5 % toutes les doubles-croches, donc les crans tombent sur la grille de la musique.
  Au-delà de −60 %, la forme s'étire comme un élastique, puis revient au lâcher depuis la
  position où elle était.
- **Bulle d'aperçu** : sur la carte, le repère survolé se soulève ; au clic, il s'ouvre en
  bulle (boutique, distance, offre, prix, pastille −60 %) au-dessus d'un point qui marque
  l'adresse, et les autres repères s'effacent. Au second clic, la bulle devient la fiche :
  son en-tête reste accroché au bord haut de la forme, et le titre et le prix glissent de
  leur place dans la bulle à leur place dans la fiche ; le prix part un instant après le
  titre, pour ne jamais le croiser.
- **Caméra** : elle cadre chaque état. Le zoom est calculé sur un ressort en échelle
  logarithmique.
- **Sac qui court** (la mascotte, `assets/sac-qui-court.gif`) : il apparaît sur le ticket
  de retrait, puis dans l'Île dynamique. Il y est d'abord une pastille de l'île compacte,
  qui grandit avec l'île jusqu'à devenir sa grande vignette, comme une pochette d'album.
  Ses 10 images sont rangées dans des planches (`tools/sprite.py`), et `seek(t)` choisit
  l'image à afficher. Le cycle est recalé à 0,5 s, un pas par croche, avec le pied au sol
  sur la grille, et chaque changement d'image tombe entre deux images vidéo. Il est
  toujours posé sur le crème de son GIF (#FFF1E0), sans détourage.

## Aperçu

Ouvrir `index.html` dans un navigateur :

- Espace : lecture ou pause ;
- ← / → : temps précédent ou suivant ;
- le son (`export/dealmarket-audio.m4a`, à générer, voir plus bas) se lance au premier clic.

## Fabrication

```sh
cd tools
# 0. planches d'images du sac qui court (pleine taille, petite et moyenne)
python3 -I sprite.py ../assets/sac-qui-court.gif ../assets/sac-course.png ../assets/sac-course-s.png ../assets/sac-course-m.png
# 1. musique : boucle de 16 s (8 mesures) coupée sur un premier temps (mesure 21 du morceau)
python3 -I cut_loop.py winter-breeze.mp3 41.9952 16.0 ../export/musique-boucle.wav 40
# 2. sons d'interface calés sur leur crête, mixage et mastering (−14 LUFS, −1 dBTP)
node render.js mode=events out=../export/events.json
python3 sfx.py ../export/events.json ../export/musique-boucle.wav ../export/dealmarket-audio.wav
# 3. images : 16 sous-images par image (obturateur 0,75), puis assemblage 60 i/s
node render.js mode=frames out=/tmp/carre fps=60 sub=16 workers=4 w=1440 h=1440
./encode.sh /tmp/carre ../export/dealmarket-audio.wav ../export/dealmarket-motion-1440.mp4
node render.js mode=frames out=/tmp/vertical fps=60 sub=16 workers=4 w=1080 h=1920
./encode.sh /tmp/vertical ../export/dealmarket-audio.wav ../export/dealmarket-motion-9x16.mp4
```

Pour vérifier un temps précis : `node render.js mode=stills times=0.3,0.8 out=/tmp/images`,
puis `python3 sheet.py /tmp/images planche.png`.

## Grille

Le tempo vaut 120,000 BPM, et le premier temps de la boucle tombe à 41,9952 s dans le
morceau (mesure 21). Les deux changements de phrase de la musique (mesures 24 et 28 du
morceau) tombent sur le passage côté client (6 s) et sur le retour côté commerçant (14 s).
Chaque temps (0,5 s) porte un événement :

| Mesure | Temps 1 | Temps 2 | Temps 3 | Temps 4 |
|---|---|---|---|---|
| 1 | clic « Nouvelle offre » | saisie du curseur | glissement −20 → −60 % | butée et étirement |
| 2 | lâcher, retour élastique | interrupteur « Prévenir le quartier » | il passe à l'orange | le bouton devient l'indicateur des onglets |
| 3 | clic « 30 min » | « Publier l'offre » | clic, le bouton devient le repère « −60 % » | chute sur la carte, onde de 500 m |
| 4 | côté client : on recule, les repères voisins apparaissent | survol, le repère se soulève | clic, il s'ouvre en bulle d'aperçu | la pastille « −60 % » arrive |
| 5 | survol de la bulle | clic, la bulle devient la fiche | le détail de l'offre et « Réserver » | « + », quantité 2, total 8,00 € |
| 6 | « Réserver », la fiche se replie | chargement | « C'est réservé » | ticket : le sac court, code 7K4P |
| 7 | consigne au comptoir | île compacte 29:58, le sac en pastille | l'île s'ouvre, le sac devient sa vignette | 29:56, le trajet avance |
| 8 | notification commerçant | graphique du jour | survol « 16 h · +8,00 € » | retour au bouton « Nouvelle offre » |

## Crédits

- **Musique** : « Winter Breeze », Arulo, [Mixkit](https://mixkit.co). Licence Mixkit :
  utilisation dans une vidéo autorisée ; la musique seule n'est ni redistribuée ni
  enregistrée sur un système d'identification de contenu (Content ID). C'est pourquoi
  `export/` n'est pas versionné.
- **Police** : Geist (SIL Open Font License, voir `fonts/Geist-OFL.txt`).
- **Icônes** : [Lucide](https://lucide.dev) (licence ISC), épaisseur de trait identique
  pour toutes.
- **Sons d'interface** : synthétisés dans `tools/sfx.py`, sans échantillon externe.
- **Sac qui court** : animation de la marque dealmarket, fournie par son propriétaire.
