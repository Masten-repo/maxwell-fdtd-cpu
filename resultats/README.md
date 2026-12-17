# Données expérimentales sur AMD Ryzen 7 7735HS

Les expériences de novembre et décembre 2026 ont été réalisées sur l’ASUS sous Linux Mint. Les ZIP conservent les sources de campagne et les journaux. Les CSV alimentent les figures et permettent d’inspecter les essais sans disposer du processeur.

| Pages | Expérience | Données |
| --- | --- | --- |
| 2–3 | Référence NumPy et contrôle du solveur 3D | [Convergence 2D](convergence.csv), [sonde](sonde_48.csv) et dossier `physique/` du [bilan](ryzen7735hs-bilan-cpu.zip) |
| 4–6 | Placement OpenMP, AoS, SoA, alignement, boucles et variantes historiques | [Topologie](ryzen7735hs-caches.csv), [essais](ryzen7735hs-localite.csv), [sources et journaux](ryzen7735hs-localite-brut.zip) |
| 7–8 | Roofline à quatre cœurs et échantillonnage des cycles | [Roofline](ryzen7735hs-roofline.csv), [profils](ryzen7735hs-hotspots.csv), [bilan brut](ryzen7735hs-bilan-cpu.zip) |
| 9 | Exécution prolongée et variantes SIMD et OpenMP | [Essais et rapports de compilation](ryzen7735hs-simd-chaud.zip) |
| 10–20 | Noyau initial, caches, mémoire, concurrence et AMD IBS | [Mesures et contrôles historiques](annexes/) |

## Vérifier le bilan sans relancer les mesures

Avec Python 3 et `unzip`, depuis la racine du dépôt, extraire le vérificateur de la campagne et comparer les fichiers publiés à leurs originaux.

```bash
mkdir -p build
archive=resultats/ryzen7735hs-bilan-cpu.zip
unzip -p "$archive" verifier_archive.py > build/verifier_archive.py
python3 build/verifier_archive.py "$archive"
unzip -p "$archive" toits.csv | cmp - resultats/ryzen7735hs-roofline.csv
unzip -p "$archive" composantes.csv | cmp - resultats/ryzen7735hs-hotspots.csv
```

Les fichiers [Roofline](ryzen7735hs-roofline.csv) et [profils de cycles](ryzen7735hs-hotspots.csv) proviennent de deux séries distinctes. Les numéros de bloc permettent d’apparier les essais au sein d’une série. Ils ne permettent pas de joindre les deux fichiers essai par essai.

Pour chaque bloc de `toits.csv`, associer les lignes `ancien` et `lignes`. Le gain de débit à travail constant vaut `100 × (t_ancien / t_lignes − 1)`. La baisse des octets par cellule vaut `100 × (1 − Q_lignes / Q_ancien)`, avec `Q = octets_DF`. Calculer ensuite la médiane, le minimum et le maximum des six résultats. Les quatre canaux Data Fabric couvrent la machine entière.

Pour les hotspots, `perf record` échantillonne les cycles utilisateur pendant 592 pas. Le tableau `composantes.csv` exprime la part des échantillons de chaque boucle. Les temps muraux des deux demi-pas, synchronisations comprises, se trouvent dans `chronos.csv`. Les charges échantillonnées par AMD IBS dans la section 4.11 concernent le noyau historique.

## Rejouer une campagne

Chaque ZIP principal contient un fichier `REPRODUIRE.md` qui décrit les conditions de collecte. Les mesures matérielles requièrent les compteurs correspondants, l’affinité indiquée, le secteur et le profil performance. Pour les scripts du bilan final, lancer `make` puis `export PYTHONPATH="$PWD/outils"` depuis la racine avant de suivre les instructions de l’archive. Extraire les scripts dans un dossier de travail vide pour préserver les mesures.

Les identifiants Git cités par les protocoles désignent les révisions du dépôt de recherche. Cette édition CPU possède son propre historique. Pour adapter les anciens scripts de localité et de SIMD, remplacer la lecture Git de `534c176:src/maxwell3d.cpp` par le membre `mesures/historique/maxwell3d.cpp` de [l’archive de localité](ryzen7735hs-localite-brut.zip). Les quatre fichiers du solveur de `22808e7` sont présents à l’identique dans [src/](../src/). La commande de validation des traces se trouve désormais dans `outils/verifier_3d.py`. Les scripts d’origine restent dans les archives pour assurer la traçabilité.
