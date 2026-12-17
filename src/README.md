# Solveur de Yee 3D en C++17 et OpenMP

[`maxwell3d.cpp`](maxwell3d.cpp) initialise le mode TE₁₀₁ ou TM₁₁₁ dans une cavité à parois parfaitement conductrices. Le programme écrit la trace de la sonde à chaque pas ou, avec `--bench`, chronomètre la boucle de Yee après cinq pas de chauffe.

## Du maillage au pas de temps

1. [`cavite.hpp`](cavite.hpp) stocke les trois composantes électriques sur les arêtes et les trois composantes magnétiques sur les faces. Chaque composante occupe un tableau distinct, contigu selon *z*. Le champ magnétique est normalisé par l’impédance du vide et stocké sous la forme Z₀H.
2. À partir de H(0) = 0, `simuler` recule le champ magnétique d’un demi-pas. Les deux champs sont alors décalés dans le temps.
3. Dans [`yee_cpu.hpp`](yee_cpu.hpp), `avancer_un_pas` calcule H au temps *(n + ½) Δt*, puis E au temps *(n + 1) Δt*. OpenMP répartit les lignes entre les threads. La synchronisation entre les deux parcours garantit que les lignes voisines de H sont à jour avant le calcul de E.

## Contrôles et mesures

[`verifier_invariants.cpp`](verifier_invariants.cpp) contrôle les parois, les divergences et l’énergie discrète. Les [tests de convergence](../outils/verifier_3d.py) comparent les sondes aux solutions de référence.

[`profil_linux.hpp`](profil_linux.hpp) relie le chronométrage au profilage Linux. La [triade FP64](triade.cpp) et le [témoin MBM](veille_mbm.cpp) servent aux expériences mémoire décrites dans les [protocoles](../resultats/README.md).
