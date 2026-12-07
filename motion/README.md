# dealmarket — boucle de motion design

Boucle de 14 s (7 mesures à 120 BPM) qui montre le deal des deux côtés : le commerçant
publie une offre, elle apparaît sur la carte, le client la réserve, le commerçant est
prévenu. Une seule forme traverse toute la boucle sans jamais être coupée : elle change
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
- **Caméra** : elle cadre chaque état. Le zoom est calculé sur un ressort en échelle
  logarithmique.

## Aperçu

Ouvrir `index.html` dans un navigateur :

- Espace : lecture ou pause ;
- ← / → : temps précédent ou suivant ;
- le son (`export/dealmarket-audio.m4a`, à générer, voir plus bas) se lance au premier clic.

## Fabrication

```sh
cd tools
# 1. musique : boucle de 14 s coupée sur un premier temps (mesure 22 du morceau)
python3 -I cut_loop.py winter-breeze.mp3 43.9952 14.0 ../export/musique-boucle.wav 40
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

Le tempo vaut 120,000 BPM, et le premier temps de la boucle tombe à 43,9952 s dans le
morceau. Chaque temps (0,5 s) porte un événement :

| Mesure | Temps 1 | Temps 2 | Temps 3 | Temps 4 |
|---|---|---|---|---|
| 1 | clic « Nouvelle offre » | saisie du curseur | glissement −20 → −60 % | butée et étirement |
| 2 | lâcher, retour élastique | interrupteur « Prévenir le quartier » | il passe à l'orange | le bouton devient l'indicateur des onglets |
| 3 | clic « 30 min » | « Publier l'offre » | clic, le bouton devient le repère « −60 % » | chute sur la carte, rayon de 500 m |
| 4 | les repères voisins apparaissent | clic sur le repère, la fiche s'ouvre | détail de l'offre et pastille | « + », quantité 2, total 8,00 € |
| 5 | « Réserver », la fiche se replie | chargement | « C'est réservé » | code de retrait 7K4P |
| 6 | consigne au comptoir | île compacte 29:58 | île ouverte | 29:56, l'itinéraire avance |
| 7 | notification commerçant | graphique du jour | survol « 16 h · +8,00 € » | retour au bouton « Nouvelle offre » |

## Crédits

- **Musique** : « Winter Breeze », Arulo, [Mixkit](https://mixkit.co). Licence Mixkit :
  utilisation dans une vidéo autorisée ; la musique seule n'est ni redistribuée ni
  enregistrée sur un système d'identification de contenu (Content ID). C'est pourquoi
  `export/` n'est pas versionné.
- **Police** : Geist (SIL Open Font License, voir `fonts/Geist-OFL.txt`).
- **Icônes** : [Lucide](https://lucide.dev) (licence ISC), épaisseur de trait identique
  pour toutes.
- **Sons d'interface** : synthétisés dans `tools/sfx.py`, sans échantillon externe.
