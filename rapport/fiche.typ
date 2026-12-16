#set document(
  title: "Simulation numérique d’une cavité électromagnétique par la méthode FDTD",
  author: "Masten OUNNAS",
  description: "Validation du schéma de Yee en trois dimensions et optimisation sur CPU avec OpenMP.",
  keywords: ("Maxwell", "FDTD", "Yee", "OpenMP"),
)
#set page(paper: "a4", margin: (x: 20mm, top: 19mm, bottom: 21mm))
#set text(font: ("New Computer Modern", "Libertinus Serif"), size: 11pt, lang: "fr")
#show math.equation: set text(font: "New Computer Modern Math")
#show raw: set text(size: 0.88em)
#set par(justify: true, leading: 0.53em, spacing: 0.72em)
#set heading(numbering: "1.1")
#show heading.where(level: 1): set text(size: 15pt)
#show heading.where(level: 2): set text(size: 13pt)
#show heading.where(level: 3): set text(size: 11.5pt)
#show heading: set block(above: 13pt, below: 7pt)
#show heading: set par(justify: false)
#let section(body) = heading(level: 3, outlined: false, numbering: none, body)
#set table(inset: (x: 5pt, y: 3.2pt), stroke: none, align: (left, right, right, right))
#show table: set text(size: 10pt)
#show table: set par(justify: false, leading: 0.42em)
#show figure.caption: set text(size: 9.7pt)
#show figure.caption: set par(leading: 0.43em)
#set figure(gap: 5pt)
#show figure: set block(above: 9pt, below: 9pt)
#let tableau(t, legende) = figure(t, kind: table, supplement: [Tableau], caption: legende)
#let folio(i) = context {
  let cible = query(heading.where(level: 2)).at(i - 1).location()
  link(cible, str(counter(page).at(cible).first()))
}

#align(center)[
  #v(17mm)
  #link("https://ens-paris-saclay.fr/", image("ens-paris-saclay.png", width: 79mm))
  #v(31mm)
  #block[
    #set par(leading: 0.48em)
    #text(size: 19pt, weight: "bold")[Simulation numérique d’une cavité #linebreak() électromagnétique par la méthode FDTD]
  ]
  #v(4mm)
  #text(size: 14pt)[Validation du schéma de Yee en trois dimensions #linebreak() et optimisation sur CPU avec OpenMP]
  #v(30mm)
  #text(size: 14pt, weight: "bold")[Masten OUNNAS]
  #v(20mm)
  #text(size: 12pt)[École normale supérieure Paris-Saclay #linebreak()
  Université Paris-Saclay #linebreak()
  M2 Modélisation et Simulation avec le Calcul Haute Performance]
  #v(1fr)
  #text(size: 12pt)[Décembre 2026]
  #v(6mm)
]
#pagebreak()
#set page(numbering: "1", number-align: center + bottom)
#counter(page).update(1)
#{
  set text(size: 11.5pt)
  set par(leading: 0.47em)
  show outline.entry.where(level: 1): it => {
    v(0.85em)
    strong(link(it.element.location(), [#it.prefix() #h(4pt) #it.body() #h(1fr) #it.page()]))
  }
  show outline.entry: set block(above: 0.59em, below: 0.59em)
  outline(title: [Table des matières], depth: 2, indent: 1.5em)
}
#pagebreak()
#heading(level: 1)[Modélisation et validation numérique]
#heading(level: 2)[Cavité conductrice et mode TE₁₀₁]
Nous testons le schéma des différences finies dans le domaine temporel (FDTD) sur deux modes de fréquence connue avant de mesurer ses performances sur CPU.
#section[Modèle physique]
La cavité rectangulaire, de dimensions $(a,b,d)=(30,15,40) "mm"$ selon $(x,y,z)$, contient du vide, sans charge ni courant. On suppose les six parois parfaitement conductrices. Dans le vide, les champs évoluent selon les équations de Maxwell @cavite.
#align(center)[$partial_t bold(H) = -1/mu_0 nabla times bold(E), quad partial_t bold(E) = 1/epsilon_0 nabla times bold(H), quad bold(n) times bold(E) = bold(0) " sur les parois."$]
#figure(image("cavite.svg", width: 118mm), caption: [Cavité et coupe du profil analytique initial à $y=b/2$. Le point repère la sonde. Les teintes vont du champ nul (clair) à son maximum (foncé).])
#section[Excitation et fréquence de référence]
À $t=0$, on initialise $bold(H)=bold(0)$ et seule la composante $E_y$ est excitée. Avec $E_0=1 "V/m"$, on choisit le profil ci-dessous. Il s’annule sur les parois où $E_y$ est tangent et reste indépendant de $y$. La sonde, au centre $(15, 7.5, 20) "mm"$, se trouve au maximum du profil.
#block(inset: (x: 8pt, y: 6pt), width: 100%)[#align(center)[$ E_y (x,z,0) = E_0 sin(pi x/a) sin(pi z/d), quad
f_(101)=c/2 sqrt(1/a^2 + 1/d^2) approx 6.245676 "GHz". $]]
#section[Premier essai CPU]
La symétrie permet de faire évoluer $E_y$, $H_x$ et $H_z$ dans le plan $x z$ par le schéma décalé de Yee @yee @schneider. On utilise une maille carrée de pas $h$ et $Delta t = 0.9 h /(c sqrt(3))$, compatible avec la grille cubique 3D. Sur 4 ns, on interpole les passages croissants de $E_y$ par zéro. L’inverse de leur intervalle moyen donne la fréquence mesurée.
#figure(image("sonde.svg", width: 123mm), caption: [Signal de la sonde issu de la simulation Python 2D, au centre de la cavité. Les 500 premières picosecondes sont représentées pour $h=0.625 "mm"$.])
#tableau(table(columns: (1fr, 1fr, 1.45fr, 1.2fr),
  table.header(
    [*Cellules $x times z$*], [*Pas (mm)*], [*Fréquence (GHz)*], [*Erreur relative*],
  ),
  [12 × 16], [2,500], [6,238155], [0,12042 %],
  [24 × 32], [1,250], [6,243800], [0,03004 %],
  [48 × 64], [0,625], [6,245207], [0,00751 %],
))[Convergence de la fréquence du mode TE₁₀₁ sur le maillage bidimensionnel.]
À chaque raffinement, l’erreur de fréquence est divisée par quatre. L’ordre observé est proche de deux.

#pagebreak()
#heading(level: 2)[Discrétisation tridimensionnelle et mode TM₁₁₁]
Le solveur C++/OpenMP stocke les trois composantes électriques sur les arêtes de chaque maille et les trois composantes magnétiques au centre des faces. On avance $bold(H)$ puis $bold(E)$, décalés en temps d’un demi-pas. Les valeurs tangentielles de $bold(E)$ restent nulles sur les parois.
#section[Retrouver le signal de référence]
Pour TE₁₀₁, tous les plans $x z$ donnent le même signal. Sur les trois maillages, la trace de $E_y$ sur 4 ns coïncide avec la référence NumPy @numpy à une tolérance absolue de $3 times 10^(-10) "V/m"$ sur chaque échantillon. Comme le champ est uniforme selon $y$, ses dérivées selon cet axe s’annulent.
#section[Mesurer un mode qui varie dans les trois directions]
Pour TM₁₁₁, on excite un profil $E_z$ proportionnel à $sin(pi x/a) sin(pi y/b) cos(pi z/d)$. Sa composante magnétique $H_z$ est nulle. La solution continue donne la fréquence attendue ci-dessous.
#block(inset: (x: 8pt, y: 6pt), width: 100%)[#align(center)[$f_(111) = c/2 sqrt(1/a^2+1/b^2+1/d^2) approx 11.784318 "GHz".$]]
#figure(image("tm111.svg", width: 125mm), caption: [Coupe du profil analytique initial à $x=a/2$. La ligne pointillée passe par un nœud de $E_z$. À $z=d/4$, la sonde reçoit un signal de forte amplitude.])
#section[Convergence vers la fréquence de la cavité]
Le centre géométrique est un nœud de $E_z$ pour TM₁₁₁. Pour obtenir un signal exploitable, la sonde est placée en $(a/2,b/2,d/4)$. On y interpole $E_z$ par la moyenne des deux arêtes voisines. Chaque ligne utilise 4 ns de calcul en double précision et la même méthode de mesure que pour TE₁₀₁.
#tableau(table(columns: (1.2fr, 1.15fr, 1.2fr, 0.8fr),
  table.header([*Cellules $x times y times z$*], [*TM₁₁₁ (GHz)*], [*Erreur relative*], [*Ordre*]),
  [12 × 6 × 16], [11,729769], [0,46290 %], [—],
  [24 × 12 × 32], [11,770741], [0,11522 %], [2,0063],
  [48 × 24 × 64], [11,780927], [0,02877 %], [2,0015],
))[Fréquence du mode TM₁₁₁ et ordre de convergence sous raffinement.]
#section[Erreur de discrétisation et contrôle du calcul]
Pour une maille cubique de côté $h$, la fréquence discrète $f_h$ est donnée par la relation de dispersion @schneider
$ sin^2(pi f_h Delta t) = (c Delta t/h)^2 sum_(j=1)^3 sin^2(k_j h/2), quad (k_1,k_2,k_3) = pi (m/a,n/b,p/d). $
Les indices $(m,n,p)$ valent $(1,0,1)$ pour TE₁₀₁ et $(1,1,1)$ pour TM₁₁₁. La fréquence mesurée est comparée à la fréquence continue $f$ par l’erreur relative $epsilon_h = abs(f_"mes" / f - 1)$. Entre deux maillages successifs, l’ordre observé vaut $log_2 (epsilon_h / epsilon_(h/2))$.

Les deux modes donnent un ordre proche de deux pour la fréquence. Le test confronte aussi chaque trace à la relation de dispersion du schéma de Yee. Cette seconde comparaison distingue une erreur de programmation de l’écart de fréquence attendu sur une maille de taille finie.

#pagebreak()
#heading(level: 1)[Optimisation du solveur sur CPU]
#heading(level: 2)[Environnement expérimental et protocole de mesure]
L’expérience évalue le coût d’un pas complet de Yee après validation des deux modes de cavité. Le mode TM₁₁₁ varie dans les trois directions. Sur la grande grille, les six champs en double précision occupent 92,31 Mio, soit 5,77 fois la capacité du dernier niveau de cache.
#section[Configuration de référence]
#tableau(table(columns: (0.95fr, 2.45fr), align: left,
 [*Machine*], [ASUS TUF Gaming A16 FA617NT, AMD Ryzen 7 7735HS @ryzen, architecture Zen 3+. Un socket, un domaine NUMA, 8 cœurs, 16 threads matériels.],
 [*Caches*], [Par cœur, 32 Kio de L1 données et 512 Kio de L2. Les huit cœurs partagent 16 Mio de L3.],
 [*Mémoire*], [16 Gio DDR5, deux modules de 8 Gio à 4 800 MT/s. Le débit théorique cumulé est 76,8 Go/s. Les plafonds soutenus à quatre cœurs sont mesurés page #folio(6).],
 [*Environnement*], [Linux Mint 22.2, noyau 6.14.0-29-generic, GCC 13.3 @gcc, `perf` 6.8.12. `C++17`, `-O3 -fopenmp`, FP64. Les essais ont lieu sur secteur, avec le profil de puissance « performance ».],
 [*Placement*], [Un thread OpenMP par cœur physique, avec affinité fixe @omp vérifiée au lancement. Pour le noyau retenu, CPU logiques 0, 2, 4 et 6, sans cohabitation SMT.],
))[Configuration expérimentale du solveur CPU.]
#section[Travail mesuré et répétitions]
Une mise à jour de cellule correspond à un pas magnétique puis électrique. Le chronomètre C++ encadre les pas de Yee après cinq pas de chauffe. Python lance les exécutables avec le module `subprocess` @python et vérifie les résultats hors de cette fenêtre. Le débit applicatif vaut $n_x n_y n_z N_"pas" / t$. Les allocations, l’initialisation et les sorties sont hors fenêtre. La sonde finale est comparée à la solution modale discrète.

La grille principale contient 144 × 72 × 192 cellules. La comparaison des trois étapes utilise six blocs de 148 pas par version. Le placement est choisi sur huit blocs. Le Roofline utilise six blocs de 296 pas. Le profil des cycles et le chronométrage par demi-pas emploient six blocs de 592 pas. À l’intérieur d’une série, le travail est fixé, les ordres de passage sont équilibrés et les données de chaque essai sont conservées. Les intervalles indiquent le minimum et le maximum observés. Les figures sont produites avec Matplotlib @mpl. Pour chaque bloc, on calcule le gain de débit $100 (t_"réf" / t_"var" - 1)$ en pourcentage, puis on prend la médiane des gains.
#section[Passage à quatre cœurs à taille de problème fixée]
Sur le noyau par lignes, le rapport $T_1 / T_4$ est de 1,59 (1,50–1,68) sur les huit paires de la grande grille. L’efficacité parallèle correspondante, $T_1 /(4T_4)$, vaut 39,8 % en médiane. Le passage d’un à quatre cœurs accélère le calcul sans quadrupler le débit. Deux mécanismes peuvent limiter ce gain, la concurrence entre les cœurs pour les données et le coût de synchronisation entre les deux demi-pas.

#pagebreak()
#heading(level: 2)[Placement des threads et parcours par lignes]
Pour distinguer l’effet du placement de celui du parcours, on recompile les deux révisions historiques et le nouveau noyau avec GCC 13.3 (`-O3 -fopenmp`, C++17). Chaque essai calcule le même mode TM₁₁₁ en FP64 sur 144 × 72 × 192 cellules. Après cinq pas de chauffe, on chronomètre 148 pas complets. Un thread occupe un cœur physique. L’ASUS est sur secteur en profil performance.
#section[Comparaison à travail identique]
#tableau(table(columns: (2.05fr, 0.6fr, 1.15fr, 1.15fr), align: (left, right, right, right),
 table.header([*Version du solveur*], [*Cœurs*], [*Temps (s)*], [*Gcellules/s*]),
 [Version initiale], [4], [1,475 #linebreak() 1,445–1,584], [0,1998 #linebreak() 0,1861–0,2038],
 [Placement optimisé], [3], [1,422 #linebreak() 1,410–1,444], [0,2072 #linebreak() 0,2040–0,2090],
 [Parcours par lignes], [4], [1,140 #linebreak() 1,123–1,231], [0,2585 #linebreak() 0,2394–0,2624],
))[Effets successifs du placement et du parcours des champs. Médiane et étendue de six essais par ligne, un bloc pour chacun des six ordres possibles. Le chronométrage couvre seulement les pas de Yee. La sonde finale est contrôlée à chaque essai.]
Le débit augmente dans les six blocs à chaque étape. Les gains médians calculés *bloc par bloc* sont de 3,9 % du premier au deuxième réglage (1,2–11,6 %), de 24,3 % du deuxième au dernier (15,7–27,9 %) et de *30,9 %* du premier au dernier (18,9–37,1 %). Dans une série distincte à trois cœurs fixes, le seul changement de parcours gagne 25,4 % (19,4–31,3 %, six paires, page #folio(5)).

Un autre rejeu donne un point de départ à un seul cœur. Le premier solveur y atteint 0,1506 Gcellules/s (0,1472–0,1524). Le nouveau à trois cœurs atteint 0,2587 (0,2424–0,2645), soit un facteur 1,73 en médiane sur huit paires (1,63–1,75), placement et parcours combinés.
#section[Combien de cœurs employer après l’optimisation ?]
#figure(image("placement-lignes-ryzen.svg", width: 137mm), caption: [Nouveau noyau, huit blocs de huit essais, 148 pas par essai. Chaque équipe occupe chacune des huit positions une fois. Le segment indique la médiane des huit points.])
Quatre cœurs donnent 0,2592 Gcellules/s (0,2420–0,2631) et gagnent six blocs. Trois cœurs donnent 0,2542 (0,2421–0,2604) et gagnent un bloc, cinq gagnent l’autre. On retient les CPU 0, 2, 4 et 6 pour cette grille. À trois cœurs sur la petite grille 48 × 24 × 64, le parcours par lignes apporte 4,9 % (1,7–6,7 %, six paires de 500 pas).

#pagebreak()
#heading(level: 2)[Organisation des champs en mémoire]
Le solveur initial stocke chaque composante dans son propre tableau compact de doubles (*SoA*, structure of arrays). Deux valeurs consécutives en $z$ y sont distantes de 8 octets. L’ancien noyau parcourait tout le volume pour chaque composante. Le nouveau parcourt chaque ligne $(i,j)$ en $z$ successivement pour $H_x$, $H_y$, puis $H_z$. Il fait de même pour $E$ après la barrière entre demi-pas. Deux parcours OpenMP remplacent les six. Cette organisation rapproche les réutilisations des champs lus et réduit aussi le nombre de régions parallèles.
#tableau(table(columns: (1.14fr, 2.86fr), align: left, inset: 4pt,
 [*SoA · tableau de* $E_x$], [$E_x(k)$ #h(4pt) $E_x(k+1)$ #h(4pt) $E_x(k+2)$ #h(4pt) …],
 [*AoS · tableau unique*], [$E_x(k)$ #h(4pt) $E_y(k)$ #h(4pt) $E_z(k)$ #h(4pt) $H_x(k)$ #h(4pt) $H_y(k)$ #h(4pt) $H_z(k)$ #h(4pt) $E_x(k+1)$ #h(4pt) …],
))[Organisation des composantes en mémoire. Ordre des doubles en mémoire, à $(i,j)$ fixé à l’intérieur du domaine. Les composantes occupent les positions décalées du schéma de Yee dans les deux cas.]
#section[Le trafic par cellule baisse à travail et placement fixés]
#tableau(table(columns: (1.95fr, 1.15fr, 1.15fr), align: (left, right, right),
 table.header([*Stockage et parcours*], [*Débit (Gcellules/s)*], [*DRAM (octets/cellule)*]),
 [SoA · par volume de composante], [0,2048 (0,1893–0,2073)], [211 (206–228)],
 [*SoA · par ligne*], [*0,2549* (0,2426–0,2599)], [*163* (159–171)],
 [SoA · par ligne alignée à 64 octets], [0,2536 (0,2497–0,2556)], [163 (162–166)],
 [AoS · par volume de composante], [0,0627 (0,0617–0,0633)], [659 (654–670)],
 [AoS · par ligne], [0,1539 (0,1503–0,1555)], [230 (225–241)],
))[Influence du stockage et du parcours à trois cœurs. Médiane (minimum–maximum) de six essais par variante, TM₁₁₁ FP64, grande grille, trois cœurs fixes, 148 pas. Octets des quatre canaux Data Fabric pendant les pas, divisés par le nombre de cellules mises à jour. Le fond global est inclus, avec 3,27–7,10 Go/s sur sept fenêtres.]
La SoA par ligne réduit les octets par cellule de 22,7 % sur les médianes. Le débit global passe de 43,18 à 41,52 Go/s en médiane. Yee avance donc plus vite en transférant moins de données par mise à jour. Les compteurs couvrent toute la machine. Distinguer les parts de temps gagnées dans les caches, en DRAM et dans les régions OpenMP demanderait des contrôles complémentaires.
#section[Pourquoi conserver six tableaux compacts ?]
L’*AoS* (array of structures) entrelace six doubles par triplet d’indices. Les champs gardent leurs positions physiques décalées, mais deux valeurs successives d’une même composante en $z$ sont à 48 octets. On teste aussi trois écritures successives au *même* indice $z$. Dans les six permutations de ce contrôle, l’AoS atteint 0,1745 Gcellules/s (0,1725–0,1752), la SoA 0,2544 (0,2514–0,2592) et la SoA par ligne 0,2594 (0,2540–0,2600). L’alignement des débuts de ligne à 64 octets gagne trois des six paires de la première série. On conserve les tableaux compacts et les trois boucles en $z$ par ligne. GCC indique une vectorisation de 16 octets dans les six boucles internes.
#section[Équivalence numérique des variantes]
Sur deux grilles, à 1, 3 et 4 threads, les sept implémentations donnent les mêmes six champs bit pour bit après chacun de quatre demi-pas, faces comprises. Le noyau retenu passe aussi les traces modales TE₁₀₁ et TM₁₁₁ et les contrôles de parois, de divergence et d’énergie sur trois maillages à ces trois placements. Au dernier raffinement, les ordres observés sont 2,0001 et 2,0015.

#pagebreak()
#heading(level: 1)[Analyse des performances]
#heading(level: 2)[Modèle Roofline et trafic mémoire]
Le modèle Roofline @roofline relie la performance $P=W/t$ à l’intensité $I=W/Q$ par l’enveloppe $min(P_"calcul", B_"DRAM" I)$. Ici, $W$ compte les opérations FP64 utiles et $Q$ les octets globaux aux quatre canaux DRAM. Chaque mise à jour d’une composante effectue trois soustractions, une multiplication et une addition. Les bornes de Yee donnent 6 023 808 composantes H et 5 868 696 composantes E effectivement mises à jour par pas. Sur 296 pas, les deux noyaux réalisent exactement 17 600 905 920 FLOP.
#figure(image("roofline-ryzen.svg", width: 168mm), caption: [À gauche, modèle empirique aux quatre cœurs de Yee. À droite, les six essais individuels de chaque parcours et le repère à trois lectures pour une écriture non temporelle. Un point utilise le travail, le trafic et le temps du même essai.])
#section[Où se trouve le point de fonctionnement ?]
#tableau(table(columns: (1.32fr, 1fr, 1fr, 1fr), align: (left, right, right, right),
 table.header([*Parcours*], [*FLOP/octet*], [*GFLOP/s*], [*octets/cellule*]),
 [Six parcours], [0,139 #linebreak() 0,134–0,141], [5,87 #linebreak() 5,71–5,98], [215 #linebreak() 212–224],
 [Par lignes], [0,179 #linebreak() 0,173–0,181], [7,40 #linebreak() 7,13–7,50], [167 #linebreak() 165–173],
))[Intensité, débit de calcul et trafic par cellule sur six blocs de 296 pas. Les étendues figurent sous les médianes.]
Le plafond de calcul atteint 274,4 GFLOP/s (272,9–275,3) sur douze chaînes indépendantes de FMA vectorielles en registres, quatre doubles par vecteur et deux FLOP par FMA. Pour la mémoire, les compteurs Data Fabric (DF) lus par `perf stat` donnent en médiane 48,43 Go/s en lecture (48,28–48,48), 54,26 en écriture non temporelle et 43,30 pour le mélange trois lectures/une écriture (43,01–43,64). L’enveloppe utilise la plus élevée des trois médianes, 54,26 Go/s (54,14–54,51). Le coude se situe à 5,06 FLOP/octet.

À 0,179 FLOP/octet, le toit mémoire donne environ 9,7 GFLOP/s. Yee atteint 76,2 % (75,2–76,6 %) de la référence d’écriture et 95,6 % (94,4–96,5 %) de la référence mixte, sur six paires. Les événements Data Fabric mesurés avec `perf stat` @df @perfstat incluent le fond machine (3,66–5,58 Go/s sur sept fenêtres).
*À quatre cœurs et à travail égal*, le parcours par lignes gagne 26,1 % de débit (21,5–29,0 %) et réduit les octets par cellule de 22,1 % (19,8–24,8 %) sur les six paires. Les deux parcours se situent sur la branche mémoire du modèle. La proximité avec le débit du flux mixte dépend de la composition des accès et du trafic de fond.

#pagebreak()
#heading(level: 2)[Profil de cycles et répartition du temps de calcul]
Sur la grande grille, six blocs de 592 pas comparent le noyau par lignes seul, avec chronométrage des demi-pas ou avec échantillonnage par `perf record` @perfrecord. Chaque bloc utilise un ordre différent. Le chronométrage de H et E inclut les synchronisations OpenMP.
#tableau(table(columns: (1.45fr, 1fr, 1.15fr, 1fr), align: (left, right, right, right),
 table.header([*Étape*], [*Temps médian*], [*Étendue*], [*Part du temps*]),
 [Mise à jour de H], [2,401 s], [2,361–2,415 s], [50,73 %],
 [Mise à jour de E], [2,326 s], [2,297–2,343 s], [49,27 %],
))[Temps des demi-pas, synchronisations comprises, sur six blocs de 592 pas.]
La référence dure 4,713 s (4,689–4,751). Sur six paires, la durée varie de −0,28 % en médiane avec le chronométrage (−0,82 à +1,38 %) et de +1,48 % avec `perf record` (−0,57 à +4,10 %). La part de H varie de 50,68 à 50,82 % et celle de E de 49,17 à 49,32 %.
#section[Instructions les plus souvent échantillonnées]
#figure(image("hotspots-ryzen.svg", width: 146mm), caption: [Six profils pendant les pas mesurés, 481 499 échantillons de `cycles:u`, période fixe de 1 000 003 cycles. Barre et segment indiquent la médiane et l’étendue des six parts. Le dénominateur inclut l’ensemble du processus et de ses threads.])
On contrôle les effectifs avec `perf report` @perfreport et on exporte les adresses avec `perf script` @perfscript. Pour les relier aux lignes C++, on vérifie que l’ajout des symboles conserve le code machine et les adresses des fonctions. La boucle de $E_x$ arrive en tête avec 19,26 % (19,12–19,44 %), devant $H_z$ à 18,06 % (17,93–18,31 %). À l’échelle des fonctions, 48,18 % des cycles sont attribués à H, 46,93 % à E et 4,82 % à la bibliothèque d’exécution OpenMP de GCC @gomp. Ces parts décrivent les cycles cumulés des quatre threads. Les durées du tableau mesurent le temps écoulé, synchronisations comprises.
*Conséquence pour l’optimisation.* Aucune composante ne regroupe à elle seule un cinquième des échantillons. Les deux demi-pas occupent des durées proches. Ces observations motivent un travail sur les accès communs aux six boucles, comme la réutilisation des données par ligne. La part de $E_x$ ne prédit pas le gain de temps qu’apporterait sa seule optimisation.
#section[Validation de la référence CPU]
La version par lignes passe à 1 et 4 threads les traces TE₁₀₁ et TM₁₁₁ sur trois maillages (tolérance absolue $3 times 10^(-10)$ V/m). Les ordres de convergence au dernier raffinement sont 2,0001 et 2,0015. Sur ces douze cas, le champ électrique tangentiel est nul aux parois, les deux divergences multipliées par le pas spatial restent sous $2,39 times 10^(-15)$ V/m et la dérive relative d’énergie sous $1,66 times 10^(-16)$. Sur deux maillages initialisés avec des champs pseudo-aléatoires, les six tableaux sont identiques bit pour bit à ceux du noyau à six parcours après chacun des quatre demi-pas de contrôle.

#pagebreak()
#heading(level: 2)[Vectorisation et stabilité des gains]
Les essais prolongés reprennent TM₁₁₁ en FP64 sur 144 × 72 × 192 cellules. Après une préchauffe commune, chaque exécution effectue cinq pas de mise en régime, puis 592 pas chronométrés. Les CPU 0, 2, 4 et 6 accueillent un thread OpenMP chacun. Les quatre versions passent deux fois à chacune des quatre positions dans huit blocs. Le gain est calculé dans chaque bloc avant de prendre la médiane.

Le premier solveur prend 5,793 s en médiane (5,751–6,047) et le parcours par lignes 4,566 s (4,510–4,736). À travail identique, le gain de débit médian sur ces huit blocs vaut *+26,6 %* (+22,4 à +32,4 %). Les six paires de 148 pas de la page #folio(4) donnaient +30,9 %. La même optimisation gagne dans chaque bloc des deux campagnes.
#section[Deux modifications évaluées sur le noyau par lignes]
GCC 13.3 vectorise les six boucles internes sur 128 bits. Dans chacun des six profils, on retrouve des adresses d’instructions arithmétiques SIMD dans chaque boucle. Avec AVX2 @simd, on teste des largeurs préférées de 128 et 256 bits à options identiques, contraction flottante désactivée. Une seconde série appariée conserve une seule équipe OpenMP pour tous les pas. Chaque pas conserve les barrières nécessaires entre les mises à jour de H et E. Pour retenir une modification sur la grande grille, on exige au moins 5 % de gain médian et sept victoires sur huit.
#tableau(table(columns: (2.1fr, 1fr, 1.15fr, 0.8fr), align: (left, right, right, right),
 table.header([*Variante et grille*], [*Gain médian*], [*Min–max*], [*Victoires*]),
 [AVX2, 128 bits · grande], [+0,06 %], [−0,95 à +1,33 %], [4/8],
 [AVX2, 256 bits · grande], [−0,32 %], [−1,42 à +4,00 %], [3/8],
 [Équipe persistante · grande], [+0,11 %], [−0,38 à +2,11 %], [4/8],
 [Équipe persistante · petite], [+0,16 %], [−4,60 à +4,06 %], [4/8],
))[Gain de débit par rapport au noyau par lignes de référence. Le noyau par lignes compilé avec les options génériques sert de référence dans chaque paire. Grande grille, 592 pas. Petite grille, 48 × 24 × 64 cellules et 4 000 pas. Chaque paire utilise la même équipe et la même quantité de travail.]
Le seul passage de 128 à 256 bits en AVX2 donne +0,22 % (−1,57 à +2,63 %, cinq paires gagnées sur huit). Les deux compilations passent les contrôles modaux et d’invariants. L’équipe persistante retrouve bit pour bit les six champs après sept pas sur deux grilles à 1, 3 et 4 threads.
#section[Conclusion de l’étude CPU]
Pour TM₁₁₁ sur 144 × 72 × 192 cellules, la référence retenue emploie quatre cœurs physiques et six tableaux FP64 compacts. Le regroupement des composantes par ligne réduit les transferts par cellule. L’avantage se reproduit dans les séries de 148, 296 et 592 pas. Les essais de vectorisation élargie et d’équipe persistante restent sous le seuil de gain fixé pour cette grille.

La portée de cette conclusion dépend de la taille du problème. Sur la petite grille, dont les champs tiennent en capacité dans le cache L3, le changement de parcours à trois cœurs ne gagne que 4,9 % en médiane (1,7–6,7 %, six paires de 500 pas). Sur la grande grille au même placement, il gagne 25,4 % (19,4–31,3 %, six paires de 148 pas). La section suivante rassemble les contrôles réalisés sur la version initiale à six parcours.

#pagebreak()
#heading(level: 1)[Études complémentaires sur le noyau initial]
#heading(level: 2)[Accélération OpenMP selon le maillage]
Sur un AMD Ryzen 7 7735HS sous Linux Mint, les deux grilles atteignent environ 0,130 Gcellule/s à un thread. À quatre threads, le débit atteint 0,4833 Gcellule/s sur la petite grille et 0,2223 Gcellule/s sur la grande.
#section[Protocole]
On initialise le mode TM₁₁₁ en double précision. Après cinq pas d’échauffement, on chronomètre 50 pas de Yee, synchronisations OpenMP comprises. Chaque pas met à jour les six composantes du champ. L’initialisation et les écritures de fichiers sont exclues. Le benchmark contrôle la sonde finale à chaque essai. Le débit se calcule à partir du nombre de cellules et du temps médian de trois exécutions.
#figure(image("debit-ryzen.svg", width: 158mm), caption: [Une cellule compte une fois par mise à jour complète de $bold(H)$ et de $bold(E)$. Chaque valeur est issue de la médiane d’une série de trois essais sur le même maillage.])
#section[Temps pour 50 pas de Yee]
#tableau(table(columns: (1.3fr, 1fr, 1fr, 1fr),
 table.header([*Cellules $x times y times z$*], [*1 thread*], [*2 threads*], [*4 threads*]),
 [48 × 24 × 64], [28,30 ms], [10,40 ms], [7,63 ms],
 [144 × 72 × 192], [767,16 ms], [568,51 ms], [447,65 ms],
))[Temps médians pour 50 pas sur les deux maillages.]
À quatre threads, le rapport $T_1 / T_4$ vaut 3,71 sur la petite grille et 1,71 sur la grande. L’efficacité parallèle $T_1 / (4 T_4)$ atteint respectivement 93 % et 43 %.
#section[Contrôle à deux threads sur 500 pas]
Sur la grille 48 × 24 × 64, on porte la fenêtre à 500 pas et on alterne les configurations sur huit répétitions chacune. La sonde finale satisfait le même critère numérique.
#tableau(table(columns: (1fr, 1fr, 1.4fr, 1fr),
 table.header([*Threads*], [*Médiane*], [*Min–max*], [*Débit (Gcell/s)*]),
 [1], [242,42 ms], [218,06–285,97 ms], [0,1521],
 [2], [171,51 ms], [150,11–175,96 ms], [0,2149],
))[Temps et débits à un et deux threads sur la petite grille.]
Le rapport des médianes vaut 1,41. Le gain initial de 2,72 ne se reproduit pas dans ce contrôle. Durée, nombre de répétitions et ordre de passage ont changé ensemble. L’écart entre campagnes ne permet pas d’isoler la cause. Les gains à quatre threads proviennent uniquement de la première campagne.
#section[Empreinte des champs]
Le décompte des six tableaux de doubles donne 3,51 Mio sur la petite grille et 92,31 Mio sur la grande. Le L3 commun aux huit cœurs offre 16 Mio. La petite grille peut donc y tenir en capacité. Les six champs de la grande grille dépassent cette capacité. Les compteurs de la page suivante caractérisent le coût des mises à jour.

#pagebreak()
#heading(level: 2)[Hiérarchie mémoire et coût par cellule]
Le relevé Linux du portable identifie un socket, un nœud NUMA et huit cœurs physiques, chacun exposant deux CPU logiques par SMT. Les capacités ci-dessous sont corroborées par `lscpu --caches` et les groupes de partage publiés par le noyau dans sysfs.
#section[Capacité et partage]
#tableau(table(columns: (1fr, 1fr, 1fr, 1.2fr),
 table.header([*Cache*], [*Par instance*], [*Instances*], [*Total*]),
 [L1 données], [32 Kio], [8], [256 Kio],
 [L1 instructions], [32 Kio], [8], [256 Kio],
 [L2 unifié], [512 Kio], [8], [4 Mio],
 [L3 unifié], [16 Mio], [1], [16 Mio],
))[Capacité des caches du Ryzen 7 7735HS.]
Les deux CPU logiques d’un cœur partagent ses L1 et son L2. Tous les cœurs partagent le L3. Les lignes font 64 octets à tous les niveaux. L’associativité est de huit voies en L1 et L2 et de seize voies en L3.
#section[Placement observé]
Pour l’équipe de quatre threads, Linux autorise respectivement les CPU 0–1, 2–3, 4–5 et 6–7. Ces paires correspondent aux cœurs physiques 0 à 3. Dans les 18 essais instrumentés, le CPU échantillonné avant l’échauffement appartient au masque prévu. Chaque thread dispose ainsi du L2 de son cœur et partage le L3 avec les autres.
#section[Coût mesuré d’un pas]
Les événements `cycles:u` et `instructions:u` sont mesurés ensemble pendant les pas chronométrés. Ils présentent tous deux 100 % de temps actif affiché par perf dans les 18 essais. Chaque ligne donne la médiane de trois ratios calculés essai par essai. Les compteurs sont cumulés sur les threads. Après cinq pas de chauffe, chaque essai couvre 500 pas sur la petite grille et 100 sur la grande.
#tableau(table(columns: (1.25fr, 0.75fr, 1.1fr, 1.25fr, 0.7fr), align: (left, right, right, right, right),
 table.header([*Maillage*], [*Threads*], [*Cycles / cellule*], [*Instr. / cellule*], [*IPC*]),
 [48 × 24 × 64], [1], [12,48], [50,16], [4,02],
 [48 × 24 × 64], [2], [15,54], [50,46], [3,25],
 [48 × 24 × 64], [4], [14,07], [50,32], [3,58],
 [144 × 72 × 192], [1], [27,44], [44,70], [1,63],
 [144 × 72 × 192], [2], [42,39], [44,72], [1,05],
 [144 × 72 × 192], [4], [77,25], [44,82], [0,58],
))[Cycles, instructions et IPC par configuration OpenMP.]
À quatre threads, le grand maillage demande davantage de cycles cumulés par mise à jour malgré un nombre d’instructions par cellule plus faible. L’IPC, rapport entre instructions et cycles, passe de 3,58 à 0,58. La page suivante examine l’origine des remplissages à la demande sur ces mêmes grilles. La bande passante DRAM soutenue exige une mesure distincte.

#pagebreak()
#heading(level: 2)[Origine des remplissages de cache]
À quatre threads, la source « DRAM ou E/S locales » fournit 0,0011 remplissage à la demande pour 1 000 mises à jour de cellule sur la petite grille, contre 10,42 sur la grande. Sur les trois répétitions, les étendues respectives sont de 0,00027 à 0,00420 et de 10,10 à 11,54.
#section[Comparaison à travail égal]
Les événements de remplissage du cache de données sont définis par le catalogue Zen 3 de Linux @cache (événement `0x43`, masques `0x01`, `0x02` et `0x08`).

Les équipes exécutent TM₁₁₁ en double précision après cinq pas d’échauffement. Le nombre de mises à jour vaut $N=n_x n_y n_z N_"pas"$, soit 36 864 000 pour la petite grille (500 pas) et 199 065 600 pour la grande (100 pas). Pour chaque compteur, on calcule $1000 C/N$ pour chacun des trois essais puis on prend la médiane. Les 18 sondes finales satisfont le critère de validation. Les 54 relevés de compteurs affichent 100 % de temps actif.
#tableau(table(columns: (1.3fr, 0.65fr, 0.85fr, 1.30fr, 1.35fr), align: (left, right, right, right, right),
 table.header([*Maillage*], [*Threads*], [*L2 local*], [*L3 ou autre L2 du CCX*], [*DRAM ou E/S locales*]),
 [48 × 24 × 64], [1], [75,46], [6,09], [0,00293],
 [48 × 24 × 64], [2], [78,08], [7,74], [0,00127],
 [48 × 24 × 64], [4], [70,45], [13,09], [0,00109],
 [144 × 72 × 192], [1], [23,57], [1,28], [6,07],
 [144 × 72 × 192], [2], [25,53], [1,61], [8,81],
 [144 × 72 × 192], [4], [26,19], [1,69], [10,42],
))[Origine des données demandées par le cœur. Remplissages à la demande pour 1 000 mises à jour. CCX désigne le complexe de cœurs.]
#section[Source DRAM ou E/S locales]
#figure(image("remplissages-ryzen.svg", width: 148mm), caption: [Échelle verticale logarithmique. Le point marque la médiane et les barres couvrent les trois répétitions du minimum au maximum.])
#section[Portée du diagnostic]
À nombre de threads fixé, la grande grille sollicite davantage la source DRAM/E/S pour les demandes observées. Cette différence est cohérente avec l’empreinte des six champs (92,31 Mio) face au L3 partagé (16 Mio). Les événements sélectionnés couvrent des remplissages à la demande. Les préchargements et le trafic d’écriture échappent à ce décompte. Le diagnostic de débit soutenu compare Yee à une triade de 192 Mio à placement identique. La page suivante présente le résultat de cette campagne.
#text(weight: "bold")[Équipes de un, deux et quatre threads.] Sur la grande grille, quatre threads sont les plus rapides des trois équipes testées (1, 2, 4) dans chacune des campagnes. Les gains sur un thread valent 1,71 en chronométrage seul, 1,34 avec les compteurs d’instructions et de cycles, et 1,30 avec les compteurs de remplissages. Chaque gain compare les médianes de sa propre campagne.

#pagebreak()
#heading(level: 2)[Effet d’une charge concurrente]
Sur le Ryzen 7 7735HS, le solveur TM₁₁₁ atteint un débit médian de 0,2058 Gcellule/s à quatre cœurs physiques sur la grille 144 × 72 × 192. En lui affectant huit cœurs, on mesure 0,1915 Gcellule/s, soit 7,0 % de moins. En gardant quatre cœurs pour Yee et en chargeant les quatre autres avec une triade, le temps de Yee est multiplié par 2,21 en médiane.
#section[Débit des charges exécutées seules]
Chaque configuration est répétée trois fois. Le nombre de pas de Yee est calibré par configuration (99 à quatre cœurs, 92 à huit). On divise le nombre de mises à jour complètes de cellules par le temps de chaque essai avant de prendre la médiane.
#tableau(table(columns: (1.45fr, 1fr, 1.3fr), align: (left, right, right),
 table.header([*Charge, cœurs*], [*Médiane*], [*Min–max*]),
 [Yee, 4 (Gcellules/s)], [0,2058], [0,1920–0,2124],
 [Yee, 8 (Gcellules/s)], [0,1915], [0,1900–0,2011],
 [Triade, 4 (Go utiles/s)], [30,22], [28,18–30,84],
 [Triade, 8 (Go utiles/s)], [29,49], [28,68–29,66],
))[Performances isolées du solveur et de la triade.]
Les étendues des débits de Yee se chevauchent. Dans cette comparaison, quatre cœurs donnent la meilleure médiane. La page suivante compare les huit tailles d’équipe à nombre de pas identique.
#section[Quatre paires à travail identique]
Yee effectue 148 pas dans les deux conditions sur les CPU logiques 0, 2, 4 et 6. La triade utilise 8, 10, 12 et 14. Chaque CPU désigne ici un cœur physique distinct. On alterne l’ordre des deux conditions entre les paires.
#tableau(table(columns: (0.55fr, 1fr, 1fr, 0.95fr, 1.2fr), align: (left, right, right, right, right),
 table.header([*Paire*], [*Yee seul (s)*], [*Avec triade (s)*], [*Rapport des temps*], [*Débit triade conservé*]),
 [1], [1,398], [3,128], [2,24], [49,8 %],
 [2], [1,373], [3,139], [2,29], [52,0 %],
 [3], [1,567], [3,057], [1,95], [43,6 %],
 [4], [1,530], [3,336], [2,18], [47,6 %],
))[Effet d’une triade concurrente sur le temps du solveur.]
Les traversées complètes retenues pour calculer le débit concurrent couvrent 92,0 à 92,5 % du temps de Yee dans chaque paire (minimum fixé à 80 %). Le temps de Yee augmente d’au moins 95 % dans chaque paire, au-delà du critère de sensibilité fixé à 10 % avant la campagne.
#section[Ce que mesure la triade]
La triade parcourt trois tableaux FP64 de 64 Mio chacun. Son débit utile compte 24 octets par élément. Les quatre paires établissent que les charges interfèrent. Les mesures de trafic aux contrôleurs DRAM (pages #folio(16)–#folio(17)) situent Yee par rapport à des charges de référence. Le contrôle avec un voisin en cache et un voisin en mémoire est présenté page #folio(18).

#pagebreak()
#heading(level: 2)[Choix du nombre de cœurs et contrôles physiques]
Sur 144 × 72 × 192 cellules, l’équipe de trois cœurs atteint 0,1997 Gcellules/s en médiane, contre 0,1955 à quatre cœurs. Le rapport des médianes donne un avantage de 2,15 %. L’équipe de quatre cœurs arrive première dans le troisième bloc. Les étendues des mesures à trois et quatre cœurs se chevauchent.
#section[64 essais à travail identique]
Dans chaque bloc, les huit équipes effectuent chacune 148 pas de Yee après cinq pas d’échauffement. Chaque taille d’équipe occupe chacune des huit positions une fois. Le placement observé correspond aux masques prévus dans les 64 essais. La sonde finale de TM₁₁₁ vaut −0,41189709 V/m à la précision affichée pour chaque essai.
#figure(image("placement-ryzen.svg", width: 153mm), caption: [Chaque point représente un essai. Les huit points de chaque équipe sont décalés de gauche à droite selon le numéro de bloc. Le trait donne la médiane des débits individuels.])
#section[Validation numérique sur le portable]
Les deux modes sont testés à un et quatre threads sur trois maillages. Sur le dernier raffinement, l’ordre sur la fréquence vaut 2,0001 pour TE₁₀₁ et 2,0015 pour TM₁₁₁. Un second contrôle parcourt les champs en 17 instants du pas 0 au pas 256.
#tableau(table(columns: (2fr, 1fr), align: (left, right),
 table.header([*Grandeur*], [*Maximum observé*]),
 [Champ électrique tangentiel aux parois], [0 V/m],
 [Valeur absolue de $h "div"_h bold(E)$ aux sommets intérieurs], [$2,38 times 10^(-15)$ V/m],
 [Valeur absolue de $h "div"_h (Z_0 bold(H))$ dans les cellules], [$2,26 times 10^(-15)$ V/m],
 [Dérive relative de l’énergie discrète], [$1,65 times 10^(-16)$],
))[Résidus et dérive maximale d’énergie pour les deux modes.]
#section[Portée du diagnostic mémoire]
Sur ce processeur, AMD uProf 6.0 @uprof rejette le groupe `memory`. Le mécanisme de surveillance de la bande passante mémoire (Memory Bandwidth Monitoring, MBM) fournit une autre mesure. Deux essais de triade sur trois cœurs donnent 29,49 et 29,40 Go/s sur le compteur MBM total du groupe racine (28,09 et 27,72 Go/s utiles). Les deux campagnes Yee/triade s’arrêtent avant calibration sur `Unavailable`. Au repos, la lecture finale manque dans cinq fenêtres de deux secondes sur cinq, puis dans cinq sur cinq avec le lecteur fixé sur le CPU 0. Après redémarrage et remontage de `resctrl` @resctrl, les cinq nouvelles lectures finales sont aussi indisponibles. La page suivante mesure le fond avec une boucle d’attente présente pendant toute la campagne. Les mesures indépendantes aux contrôleurs DRAM figurent aux pages #folio(16)–#folio(17).

#pagebreak()
#heading(level: 2)[Trafic de Yee et de la triade mesuré par MBM]
À trois cœurs, le compteur total du groupe racine donne 29,61 Go/s pendant la mise à jour des champs et 29,51 Go/s pendant la triade. Cette comparaison mesure le trafic compté sur le même placement, avec le même instrument et dans les deux boucles de calcul.
#section[Comment mesurer le trafic de fond ?]
Une boucle x86 `PAUSE` reste sur le CPU logique 0 à la priorité `SCHED_IDLE` pendant les mesures de fond et les essais. Sur cinq fenêtres de deux secondes avec cette boucle seule, le compteur donne cinq débits, de 0,160 à 0,230 Go/s. Une seule des quatre fenêtres qui encadrent ce contrôle sans la boucle donne un débit.

La première campagne dépasse le seuil de fond de 5 %. Pour la seconde, on fixe cinq secondes d’attente avant chaque mesure de fond. Les bornes supérieures du fond valent 0,940 Go/s après calibration et 0,877 Go/s après le dernier essai. Le minimum sous charge est borné inférieurement par 28,431 Go/s. Le rapport le plus défavorable vaut 3,30 %.
#section[Trafic du groupe racine et travail accompli]
#tableau(table(columns: (0.55fr, 1.45fr, 1.45fr, 1.55fr), align: (left, right, right, right),
 table.header([*Cœurs*], [*Yee MBM* #linebreak() (Go/s)], [*Triade MBM* #linebreak() (Go/s)], [*Yee* #linebreak() (Gcellules/s)]),
 [3], [29,61 #linebreak() 29,05–29,75], [29,51 #linebreak() 29,16–29,54], [0,201 #linebreak() 0,183–0,207],
 [4], [29,02 #linebreak() 28,89–29,84], [29,13 #linebreak() 28,92–29,21], [0,188 #linebreak() 0,175–0,203],
 [8], [28,48 #linebreak() 28,47–28,69], [28,57 #linebreak() 28,45–28,80], [0,180 #linebreak() 0,174–0,187],
))[Trafic MBM pendant le calcul de Yee et la triade. Médiane puis étendue de trois essais par charge et placement. ASUS sur secteur, g++ 13.3, `-O3 -fopenmp`, un thread par cœur physique. Les 18 fenêtres MBM de deux secondes se situent dans la boucle chaude.]
Yee effectue 438 pas de TM₁₁₁ en FP64 sur 144 × 72 × 192 cellules. La triade réalise 651 passages sur trois tableaux de 64 Mio chacun. Ses 24 octets utiles par élément donnent, sur la boucle entière, des médianes de 28,40, 27,17 et 27,35 Go utiles/s aux trois placements.
#section[Ce que les essais permettent de conclure]
Les écarts de débit MBM médian à placement égal restent inférieurs à 0,4 % et les étendues se chevauchent. Les trois cœurs atteignent déjà le niveau de trafic de la triade dans ces conditions. Le filtre MBM du matériel reste inconnu. Pour chiffrer une saturation physique, il faudrait mesurer lectures et écritures au contrôleur mémoire et les rapporter à un débit soutenu de référence.

#pagebreak()
#heading(level: 2)[Influence du type d’accès et du processus témoin]
Une deuxième campagne valide les 18 fenêtres de calcul. Le fond maximal représente 0,74 % du minimum en charge. Pour Yee et la triade, les médianes MBM sont respectivement de 31,21 et 30,85 Go/s à trois cœurs, 31,04 et 31,06 à quatre, 29,42 et 29,56 à huit. L’écart maximal entre les deux charges atteint 1,18 % dans cette campagne. La calibration fixe 548 pas de Yee et 677 passages de triade.
#section[Une autre charge peut-elle dépasser ce débit ?]
Trois noyaux parcourent des tableaux de 96 Mio sur les mêmes CPU 0, 2 et 4. Chaque tableau dépasse le cache L3 partagé de 16 Mio. En lecture, une somme vérifie le parcours. Les magasins non temporels écrivent des lignes entières et une barrière d’écriture précède la fin de chaque passage. La copie associe lecture et écriture. Le programme vérifie le contenu final.
#tableau(table(columns: (1.45fr, 1.2fr, 1.2fr, 0.9fr), align: (left, right, right, right),
 table.header([*Charge*], [*MBM* #linebreak() (Go/s)], [*Utile* #linebreak() (Go/s)], [*MBM / utile*]),
 [Lecture], [45,50 #linebreak() 45,29–45,74], [48,40 #linebreak() 47,60–48,91], [0,940],
 [Écriture non temporelle], [51,33 #linebreak() 51,26–51,53], [50,96 #linebreak() 50,96–51,34], [1,006],
 [Copie avec écriture non temporelle], [44,06 #linebreak() 43,98–44,18], [44,95 #linebreak() 44,95–45,01], [0,979],
))[Débit utile et trafic mesuré selon le flux mémoire. ASUS sur secteur, boucle témoin active, 768 passages par essai. Médiane puis étendue sur trois blocs à ordre tournant. Deux témoins de fond donnent 0,193 et 0,323 Go/s.]
Le compteur progresse en lecture et en écriture. À placement égal, chacun de ces trois flux dépasse le débit MBM de la triade ordinaire. Le rapprochement Yee–triade établit donc un résultat propre à leur type d’accès. Une conversion en pourcentage de saturation physique demanderait un compteur documenté au contrôleur mémoire et un mélange lecture/écriture de référence.
#section[Le processus témoin influence-t-il Yee ?]
Quatre paires d’essais comparent les mêmes 438 pas de Yee avec et sans témoin sur trois cœurs, en alternant l’ordre. Le débit médian vaut 0,20772 Gcellules/s avec et 0,20769 sans. La variation par paire va de −2,06 % à +0,30 %. Sur la fenêtre de 1,5 s dans la boucle chaude, la puissance médiane du boîtier CPU vaut respectivement 32,13 et 32,49 W. La variation par paire va de −4,21 % à +2,28 %. Le rapport APERF/MPERF du CPU 0 varie de −0,20 % à +0,17 % entre conditions appariées. Ces quatre paires ne permettent pas de conclure à un effet nul.

#pagebreak()
#heading(level: 2)[Débit aux contrôleurs mémoire]
Avec le module Linux `amd_uncore`, la PMU Data Fabric fournit une seconde mesure sur ce processeur (famille 19h, modèle 44h). Le catalogue Zen 3 de perf @df décrit les événements de canal comme des requêtes transportant 64 octets de données. Le test sur huit instances identifie quatre compteurs actifs. Leur somme, multipliée par 64 puis divisée par le temps actif, donne le débit total de données vers et depuis les contrôleurs.
#section[Quelle fraction du débit configuré ?]
Le firmware déclare deux modules DDR5 de 8 Gio, un par canal A et B, de largeur utile 64 bits chacun et configurés à 4 800 MT/s. Le débit théorique cumulé est $2 times 8 times 4,8 = 76,8$ Go/s. Ce plafond correspond au transfert continu de données à la vitesse configurée.
#tableau(table(columns: (0.65fr, 1.35fr, 1.35fr, 1fr), align: (left, right, right, right),
 table.header([*Cœurs*], [*Pendant Yee* #linebreak() (Go/s)], [*Pendant la triade* #linebreak() (Go/s)], [*Yee / pic configuré*]),
 [3], [42,33 #linebreak() 41,85–42,87], [41,84 #linebreak() 41,72–41,98], [55,1 %],
 [4], [41,80 #linebreak() 41,56–41,80], [42,39 #linebreak() 42,02–42,91], [54,4 %],
 [8], [40,23 #linebreak() 40,22–40,24], [40,60 #linebreak() 40,36–40,81], [52,4 %],
))[Débits aux contrôleurs mémoire et fraction du débit nominal. Médiane et étendue, trois essais par cas. ASUS sur secteur, sans boucle témoin. TM₁₁₁, 144 × 72 × 192 cellules, 548 pas par essai de Yee. La triade de 192 Mio réalise, 677 passages. Dix-huit fenêtres de deux secondes dans les boucles. Les quatre compteurs tournent simultanément pendant toute la fenêtre.]
#section[Références mesurées à trois cœurs]
Les noyaux à volume connu donnent 48,67 Go/s en lecture seule (48,38–48,95), 54,52 Go/s en écriture non temporelle (54,46–54,53) et 47,41 Go/s en copie (47,26–47,55). Chaque médiane porte sur trois essais de 768 passages par tableau de 96 Mio. Ces expériences établissent que le matériel soutient un débit supérieur aux 42,33 Go/s observés pendant Yee. Le rapport au meilleur débit médian testé vaut 77,7 %. L’écriture seule a une composition différente de la mise à jour des champs.
#section[Quelle part attribuer au solveur ?]
Quatre fenêtres sans benchmark donnent de 2,91 à 3,98 Go/s de trafic global. Les valeurs du tableau incluent les autres utilisateurs de la mémoire, notamment les périphériques si leurs requêtes passent par ces contrôleurs. La fraction de 55,1 % quantifie le débit de données global rapporté au débit nominal. Identifier un coût de latence ou un temps d’occupation du bus demanderait un événement dédié.

#pagebreak()
#heading(level: 2)[Comparaison avec un flux à trois lectures et une écriture]
Deux charges peuvent déplacer le même volume avec des proportions de lectures et d’écritures différentes. Pour obtenir une référence comparable à Yee, un noyau AVX2 lit trois tableaux de 96 Mio, les additionne et écrit un quatrième tableau par magasins non temporels. Il effectue cinq passages de chauffe puis 576 passages mesurés. Un contrôle vérifie chaque élément écrit. Les deux charges tournent sur les mêmes cœurs physiques (CPU 0, 2 et 4).
#section[Le compteur voit-il la même composition ?]
Les contrôles du 2 décembre donnent 94,51 % des requêtes dans le sous-masque `0x20` en lecture seule et 96,94 % dans `0x08` en écriture non temporelle seule (douze fenêtres par charge). Pour comparer les deux charges, on compte simultanément les trois sous-masques et le total `0x38` sur un canal à la fois. On accepte la référence si, pour chaque canal et chaque sous-masque, les parts médianes de Yee et de la référence diffèrent d’au plus deux points de pourcentage.
#tableau(table(columns: (0.9fr, 1fr, 1fr, 1fr), align: (left, right, right, right),
 table.header([*Canal DF*], [*`0x08`*], [*`0x10`*], [*`0x20`*]),
 [0], [+0,16], [+0,64], [−0,80],
 [1], [−0,17], [−0,05], [+0,09],
 [2], [−0,34], [+0,37], [+0,10],
 [3], [−0,05], [−0,22], [+0,27],
))[Écart de répartition du trafic par canal et par sous-masque. Part médiane de Yee moins celle de la référence, en points de pourcentage. Trois essais par canal et par charge. L’écart maximal vaut 0,80 point. Pour cette composante, la part de Yee varie de 68,15 à 72,23 %, celle de la référence de 70,10 à 72,23 %.]
#section[Combien de données passent par les quatre canaux ?]
#tableau(table(columns: (1.45fr, 1fr, 1.65fr), align: (left, right, right),
 table.header([*Charge*], [*DF total* #linebreak() (Go/s)], [*Débit applicatif* #linebreak() médiane et étendue]),
 [Yee TM₁₁₁], [42,30 #linebreak() 42,07–42,38], [0,2039 Gcellules/s #linebreak() 0,1996–0,2067],
 [Trois lectures, #linebreak() une écriture], [44,49 #linebreak() 44,32–44,79], [40,92 Go utiles/s #linebreak() 40,38–41,41],
))[Débits de Yee et du flux de référence à trois lectures. Quatre essais par charge en paires d’ordre alterné, sur secteur avec le profil `performance`. Yee exécute 548 pas sur 144 × 72 × 192 cellules en double précision. Le groupe DF compte pendant deux secondes dans la boucle, sans multiplexage. Le débit applicatif porte sur la boucle entière.]
Le rapport des débits médians vaut 95,1 %. Dans les quatre paires, Yee atteint entre 94,3 et 95,5 % du débit de la référence. Le trafic mesuré comprend le fond du système, qui vaut 2,54 à 5,36 Go/s sur cinq fenêtres. Les 55,1 % obtenus en divisant le débit de Yee par les 76,8 Go/s configurés répondent à une autre question. Le taux d’occupation du bus et le temps que gagnerait une optimisation demanderaient des mesures dédiées.

#pagebreak()
#heading(level: 2)[Influence de la taille des données concurrentes]
Yee exécute TM₁₁₁ en double précision sur 144 × 72 × 192 cellules. Ses quatre threads occupent les CPU 0, 2, 4 et 6. Sur les quatre autres cœurs physiques, une triade réalise la même opération avec deux tailles de tableaux. La petite utilise 96 Kio par cœur, pour 512 Kio de L2 privé. La grande utilise 48 Mio par cœur, pour 16 Mio de L3 partagé entre tous les cœurs.
#section[Que change la taille des tableaux du voisin ?]
#tableau(table(columns: (1.45fr, 1fr, 1.15fr), align: (left, right, right),
 table.header([*Charge*], [*Temps de Yee (s)*], [*Débit DRAM global (Go/s)*]),
 [Yee seul], [5,382 #linebreak() 5,300–5,664], [41,94 #linebreak() 41,77–42,20],
 [Yee + petite triade], [5,562 #linebreak() 5,328–5,592], [41,60 #linebreak() 41,04–41,94],
 [Yee + grande triade], [11,558 #linebreak() 11,325–11,910], [41,01 #linebreak() 40,78–41,06],
 [Petite triade seule], [—], [4,40 #linebreak() 4,10–5,17],
 [Grande triade seule], [—], [42,25 #linebreak() 42,05–42,56],
))[Effet de la taille de la triade sur le solveur. Médiane et étendue de cinq essais par condition, en cinq blocs d’ordre tournant sur secteur. Les temps couvrent la boucle entière. Pour le débit, les quatre canaux comptent simultanément pendant deux secondes. Le trafic global inclut le fond, qui varie de 2,54 à 5,54 Go/s sur six fenêtres.]
Dans chaque bloc, on soustrait au temps de Yee avec la grande triade son temps avec la petite. Les cinq différences valent 6,230, 6,355, 6,165, 5,764 et 5,844 s. Ce calcul donne un surcoût médian de *6,165 s* (5,764–6,355). Le rapport des temps grande/petite triade varie de 2,036 à 2,169. Pour le petit voisin comparé à Yee seul, l’écart va de −0,110 à +0,210 s.
#section[Qu’apportent les compteurs à l’interprétation ?]
Seule, la petite triade génère un trafic proche du fond. La grande atteint à elle seule 42,25 Go/s. Lorsqu’elle accompagne Yee, le débit global reste proche de 41 Go/s alors que le temps de Yee fait plus que doubler dans chaque bloc. Sur les quatre cœurs de Yee, le rapport APERF/MPERF en activité est de 1,60 à 2,11 % plus élevé avec la grande triade qu’avec la petite dans les fenêtres mesurées.

Le changement de taille du voisin met donc en évidence une concurrence sur le chemin mémoire. Les 6,165 s quantifient son effet sur le temps du solveur dans cette expérience. L’attribution d’une durée aux attentes dans le cache ou en DRAM demanderait aussi de tenir compte des accès qui se recouvrent.

#pagebreak()
#heading(level: 2)[Latence des lectures mesurée par AMD IBS]
Sur le noyau historique à six parcours, `perf record` utilise AMD Instruction-Based Sampling (IBS) @ibs pour relever l’instruction, la source des données et la latence des chargements de Yee et de ses threads. Après l’échauffement, le solveur active IBS au début de ses 548 pas et le désactive à la fin. Les trois conditions passent chacune une fois dans chacun des trois blocs, en faisant tourner l’ordre.
#section[Quelles instructions sont concernées ?]
On retient les échantillons de chargements que Linux identifie comme servis par la RAM dans les six fonctions OpenMP de mise à jour des champs. Pour ces accès, le poids IBS exprime en cycles l’attente entre la détection du défaut de L1 données et la livraison au cœur. Le symbole et le déplacement de l’instruction permettent de retrouver sa boucle dans le binaire mesuré.
#figure(image("ibs-ryzen.svg", width: 144mm), caption: [Un point représente la médiane des trois latences médianes par essai et par composante. Le segment relie leur minimum et leur maximum. Les six composantes sont mises à jour sur le même maillage et le placement de la page #folio(18).])
#section[De combien la latence augmente-t-elle ?]
#tableau(table(columns: (1.3fr, 1fr, 1fr, 1fr), align: (left, right, right, right),
 table.header([*Voisin de Yee*], [*Lectures RAM échantillonnées*], [*Médiane* #linebreak() (cycles)], [*90ᵉ percentile* #linebreak() (cycles)]),
 [Aucun], [19 644], [251 #linebreak() 249–271], [1 465 #linebreak() 1 389–1 505],
 [Petite triade], [18 413], [220,5 #linebreak() 217–231], [1 330 #linebreak() 1 292–1 345],
 [Grande triade], [28 865], [529 #linebreak() 505–532], [2 812 #linebreak() 2 728–2 830],
))[Latences des lectures échantillonnées par AMD IBS. Les effectifs cumulent trois essais par condition. Pour chaque percentile, on donne la médiane et l’étendue des trois valeurs par essai, toutes composantes réunies. Les neuf profils comptent 66 922 chargements RAM retenus.]
Dans chaque bloc, la grande triade augmente la latence médiane des lectures de Yee dans chacune des six mises à jour. Cette observation relie le surcoût chronométré à des attentes mémoire plus longues dans le solveur. Plusieurs lectures peuvent attendre simultanément sur un cœur ou sur des cœurs différents. Additionner leurs latences compterait plusieurs fois certains intervalles.

#pagebreak()
#heading(level: 1)[Conclusion et perspectives]
#section[Bilan de la validation CPU]
Les deux modes de la cavité retrouvent l’ordre deux attendu sur la fréquence. Le contrôle des parois, des divergences et de l’énergie complète la mesure ponctuelle des sondes. Cette combinaison permet de tester une nouvelle implémentation sans se limiter à une comparaison des temps de calcul.

Sur le Ryzen 7 7735HS, j’ai retenu six tableaux de champs en double précision et un parcours par lignes sur quatre cœurs physiques. Pour TM₁₁₁ sur 144 × 72 × 192 cellules, à placement identique, le trafic global par cellule diminue de 22,1 % (19,8–24,8 %) et le débit progresse de 26,1 % (21,5–29,0 %) sur six paires de 296 pas. Cette conclusion dépend de la taille du problème. Les compteurs globaux ne permettent pas d’isoler la part exacte du temps passée à attendre la DRAM.
#section[Étape suivante sur le GH200 de ROMEO]
Je prévois de valider la version CUDA @cuda en conservant la même géométrie, le même pas de temps et la même précision. Les champs resteront sur le GPU entre les demi-pas magnétique et électrique. L’ordre de lancement devra garantir que toutes les mises à jour de H sont terminées avant la lecture des nouveaux champs par E.
#tableau(table(columns: (1fr, 2.8fr), align: left, inset: (x: 6pt, y: 6pt),
 table.header([*Question*], [*Contrôle prévu*]),
 [Justesse numérique], [Comparer les traces CPU et GPU à la solution discrète pour les deux modes et les trois maillages. Exiger un écart absolu maximal de $3 times 10^(-10)$ V/m et un ordre compris entre 1,9 et 2,1. Vérifier ensuite les parois, les divergences et l’énergie.],
 [Temps de calcul], [Après préchauffage, répéter le même nombre de pas sur les deux plateformes. Chronométrer les noyaux par événements CUDA et mesurer séparément le temps de bout en bout, transferts et synchronisation compris. Publier médiane et étendue en secondes et en Gcellules/s.],
 [Limite de performance], [Avec Nsight Systems @nsys, localiser les transferts et les intervalles inactifs. Avec Nsight Compute @ncu, examiner les accès des noyaux dominants et mesurer les octets transférés en mémoire GPU. Construire un Roofline propre au GH200.],
))[Protocole prévu pour la validation sur GPU.]
#section[Comment interpréter la comparaison ?]
Je comparerai d’abord le cas commun aux deux machines, puis des grilles plus grandes pour étudier l’effet de la taille sur le débit GPU. Je distinguerai l’accélération de la boucle de calcul de celle de la simulation complète, qui inclut les transferts. Pour isoler l’effet de l’accélérateur sur ROMEO, il faudra aussi mesurer le solveur OpenMP sur le processeur du même nœud.

#pagebreak()
#heading(level: 1, numbering: none)[Références bibliographiques]
#set text(size: 10pt)
#set par(leading: 0.43em, justify: false)
#bibliography("references.bib", title: none, style: "ieee")
