# Équations de Maxwell dans une cavité résonante

**Masten OUNNAS** · ENS Paris-Saclay · M2 Modélisation et Simulation avec le Calcul Haute Performance

[Lire le rapport scientifique (PDF)](rapport/fiche.pdf) · [Noyau C++17/OpenMP](src/yee_cpu.hpp) · [Données et reproduction](resultats/README.md)

Quelles fréquences une cavité métallique peut-elle entretenir, et quel est le coût d’un pas de simulation en trois dimensions ? Ce projet utilise les fréquences connues d’une cavité rectangulaire pour valider un solveur de Maxwell par différences finies dans le domaine temporel (FDTD). Il étudie ensuite l’effet du parcours des champs et du placement des threads sur un processeur multicœur.

## Résultat principal

À quatre cœurs physiques, le regroupement des calculs par ligne augmente le débit médian de **26,1 %** et réduit le trafic global par cellule de **22,1 %**. Le calcul conserve six tableaux de champs en double précision. Le noyau traite les trois composantes magnétiques d’une ligne avant de passer à la suivante. Il procède de même pour les composantes électriques après synchronisation.

| TM₁₁₁ sur 144 × 72 × 192 cellules | Six parcours | Parcours par lignes |
| --- | ---: | ---: |
| Performance utile (GFLOP/s) | 5,87 (5,71–5,98) | 7,40 (7,13–7,50) |
| Intensité (FLOP/octet Data Fabric) | 0,139 (0,134–0,141) | 0,179 (0,173–0,181) |

Sur l’ASUS Ryzen 7 7735HS, les deux variantes utilisent les CPU logiques 0, 2, 4 et 6. Chaque essai comprend cinq pas de chauffe et 296 pas chronométrés. Les valeurs sont les médianes et les étendues de six blocs appariés. Le gain de débit varie de 21,5 à 29,0 % et la baisse du trafic de 19,8 à 24,8 %. Le compteur Data Fabric inclut le trafic de fond. [Mesures individuelles](resultats/ryzen7735hs-roofline.csv) · [Journaux bruts](resultats/ryzen7735hs-bilan-cpu.zip)

## Compiler et vérifier sous Linux

Le projet utilise GCC avec OpenMP, GNU Make, util-linux et Python 3 avec venv. Depuis la racine du dépôt, exécuter les commandes suivantes.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
make test-cpu
```

La commande compile les exécutables, lance les tests unitaires et contrôle TE₁₀₁ et TM₁₁₁ sur trois maillages à un puis jusqu’à quatre cœurs physiques. Elle vérifie les sondes, l’ordre de convergence, les parois conductrices, les divergences et l’énergie discrète. Ces contrôles fonctionnent sans accès aux compteurs AMD.

Pour obtenir un signal ou chronométrer une série locale après compilation, utiliser par exemple les commandes suivantes.

```bash
OMP_NUM_THREADS=1 ./build/maxwell3d TM111 24 > build/sonde.csv
make bench-cpu MESURES="--nx 144 --threads 1 2 4 --pas 296 --repetitions 6"
```

Le chronomètre C++ couvre uniquement la boucle de Yee. Python fournit une référence indépendante en 2D pour TE₁₀₁, orchestre les essais et produit les figures. Le benchmark local mesure la version courante. Le [protocole des campagnes appariées](resultats/README.md) explique comment vérifier la comparaison historique.

## Lire et reconstruire le rapport

Les pages 3 à 4 présentent le modèle et sa validation. Les pages 5 à 10 exposent la plateforme, les optimisations, le Roofline et le profil de cycles. Les annexes des pages 11 à 21 documentent les expériences antérieures. La page 22 précise les contrôles prévus sur GPU. Cette édition du dépôt couvre la version CPU.

`make rapport` génère les figures depuis les données et compile [le source Typst](rapport/fiche.typ). La mise en page a été vérifiée avec Typst 0.15.1, Noto Sans, Noto Sans Display et DejaVu Sans. Libertinus Serif est fournie avec Typst. Le [logo institutionnel](https://ens-paris-saclay.fr/sites/default/files/ENSPS_UPSAY_logo_couleur_2.png) provient de l’[ENS Paris-Saclay](https://ens-paris-saclay.fr/). La surface en couverture est calculée à partir du mode TE₁₀₁.

`make clean` retire les exécutables, les figures intermédiaires et les caches Python. Les mesures locales dans `build/`, les données de référence dans `resultats/` et le PDF sont conservés.
