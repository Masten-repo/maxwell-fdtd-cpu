# Équations de Maxwell dans une cavité résonante

**Masten OUNNAS** · ENS Paris-Saclay · M2 Modélisation et Simulation avec le Calcul Haute Performance

[Lire le rapport scientifique (PDF)](rapport/fiche.pdf) · [Guide du solveur](src/) · [Noyau C++17/OpenMP](src/yee_cpu.hpp) · [Données et reproduction](resultats/README.md)

Quelles fréquences une cavité métallique peut-elle entretenir, et quel est le coût d’un pas de simulation en trois dimensions ? Ce projet utilise les fréquences connues d’une cavité rectangulaire pour valider un solveur de Maxwell par différences finies dans le domaine temporel (FDTD). Il étudie ensuite l’effet du parcours des champs et du placement des threads sur un processeur multicœur.

## Résultat principal

Sur quatre cœurs du Ryzen 7 7735HS, le parcours par lignes augmente le débit de **26,1 %** et réduit le trafic mémoire global par cellule de **22,1 %** en médiane sur six paires d’essais.

![Roofline du mode TM₁₁₁ en double précision. Le parcours par lignes atteint 7,40 GFLOP/s contre 5,87 pour les six parcours et réalise davantage d’opérations par octet transféré.](rapport/roofline.png)

*À gauche, les plafonds de calcul et de bande passante mesurés sur les quatre cœurs. À droite, chaque point représente un essai du solveur. La droite en pointillés utilise la bande passante mesurée avec trois lectures pour une écriture.*

| TM₁₁₁ sur 144 × 72 × 192 cellules | Six parcours | Parcours par lignes |
| --- | ---: | ---: |
| Performance utile (GFLOP/s) | 5,87 (5,71–5,98) | 7,40 (7,13–7,50) |
| Intensité (FLOP/octet Data Fabric) | 0,139 (0,134–0,141) | 0,179 (0,173–0,181) |

Les deux variantes conservent six tableaux de champs en double précision. Au lieu de parcourir tout le volume pour chaque composante, le noyau regroupe les trois composantes magnétiques d’une même ligne. Après synchronisation, il fait de même pour les composantes électriques.

Sur l’ASUS, les deux variantes utilisent les CPU logiques 0, 2, 4 et 6. Chaque essai comprend cinq pas de chauffe et 296 pas chronométrés. Les valeurs sont les médianes et les étendues de six blocs appariés. Le gain de débit varie de 21,5 à 29,0 % et la baisse du trafic de 19,8 à 24,8 %. Le compteur Data Fabric inclut le trafic de fond. [Mesures individuelles](resultats/ryzen7735hs-roofline.csv) · [Journaux bruts](resultats/ryzen7735hs-bilan-cpu.zip)

## Compiler et vérifier sous Linux

Le projet utilise GCC avec OpenMP, GNU Make, util-linux et Python 3 avec venv. Depuis la racine du dépôt, exécuter les commandes suivantes.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
make test-cpu
```

La commande compile les exécutables, lance les [tests unitaires des diagnostics mémoire](tests/) et vérifie les [modes TE₁₀₁ et TM₁₁₁](outils/validation_cpu.py) sur trois maillages à un puis jusqu’à quatre cœurs physiques. Elle vérifie les sondes, l’ordre de convergence, les parois conductrices, les divergences et l’énergie discrète. Ces contrôles fonctionnent sans accès aux compteurs AMD.

Pour obtenir un signal ou chronométrer une série locale après compilation, utiliser par exemple les commandes suivantes.

```bash
OMP_NUM_THREADS=1 ./build/maxwell3d TM111 24 > build/sonde.csv
make bench-cpu MESURES="--nx 144 --threads 1 2 4 --pas 296 --repetitions 6"
```

Le chronomètre C++ couvre uniquement la boucle de Yee. Python fournit une référence indépendante en 2D pour TE₁₀₁, orchestre les essais et produit les figures. Le [benchmark local](outils/bench_cpu.py) mesure la version courante et enregistre chaque essai dans `build/bench-cpu-*.csv`. Le [protocole des campagnes appariées](resultats/README.md) explique comment vérifier la comparaison historique.

## Lire et reconstruire le rapport

La pagination commence à la table des matières. Les pages 2 à 3 présentent la physique et la validation numérique. Les pages 4 à 9 détaillent le protocole, les optimisations, le modèle Roofline et les profils de cycles. Les pages 10 à 20 rassemblent les études complémentaires sur le noyau initial. Les perspectives GPU figurent en page 21 et la bibliographie en page 22.

`make figures` régénère les figures du rapport et le Roofline de cette page à partir des données du dépôt. `make rapport` génère les figures puis compile [le source Typst](rapport/fiche.typ) avec sa [bibliographie](rapport/references.bib).

`make clean` retire les exécutables, les figures intermédiaires et les caches Python. Les mesures locales dans `build/`, les données de référence dans `resultats/` et le PDF sont conservés.
