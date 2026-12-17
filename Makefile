CXX ?= g++
CXXFLAGS ?= -O3 -std=c++17 -Wall -Wextra -Wpedantic
OPENMP ?= -fopenmp
PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
TYPST ?= typst

# La cible par défaut compile uniquement le solveur C++17/OpenMP.
build/maxwell3d: src/maxwell3d.cpp src/yee_cpu.hpp src/cavite.hpp src/profil_linux.hpp
	mkdir -p build
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $(OPENMP) $< -o $@ $(LDFLAGS) $(LDLIBS)

.PHONY: verifier-3d
verifier-3d: build/maxwell3d
	OMP_NUM_THREADS=$${OMP_NUM_THREADS:-2} $(PYTHON) outils/verifier_3d.py

# test-cpu fonctionne sans compteurs matériels. valider-cpu lance aussi
# les mesures de placement et le diagnostic mémoire de la machine.
.PHONY: test-cpu
test-cpu: build/maxwell3d build/verifier-invariants
	PYTHONPATH=outils $(PYTHON) -B -m unittest discover -s tests
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) outils/validation_cpu.py --physique-seule

.PHONY: bench-cpu
bench-cpu: build/maxwell3d
	$(PYTHON) outils/bench_cpu.py $(MESURES)

.PHONY: profil-cpu
profil-cpu: build/maxwell3d
	$(PYTHON) outils/profil_cpu.py $(MESURES)

.PHONY: profil-cache
profil-cache: build/maxwell3d
	$(PYTHON) outils/profil_cpu.py --remplissages

build/triade: src/triade.cpp src/profil_linux.hpp
	mkdir -p build
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $(OPENMP) $< -o $@ $(LDFLAGS) $(LDLIBS)

.PHONY: diagnostic-dram
diagnostic-dram: build/triade build/maxwell3d
	$(PYTHON) outils/diagnostic_dram.py

.PHONY: concurrence-df
concurrence-df: build/triade build/maxwell3d
	$(PYTHON) outils/concurrence_df.py $(MESURES)

build/verifier-invariants: src/verifier_invariants.cpp src/yee_cpu.hpp src/cavite.hpp
	mkdir -p build
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $(OPENMP) $< -o $@ $(LDFLAGS) $(LDLIBS)

.PHONY: valider-cpu
valider-cpu: build/maxwell3d build/verifier-invariants build/triade
	$(PYTHON) outils/validation_cpu.py

.PHONY: profil-mbm
profil-mbm: build/maxwell3d build/triade
	$(PYTHON) outils/profil_mbm.py

build/veille-mbm: src/veille_mbm.cpp
	mkdir -p build
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $< -o $@ $(LDFLAGS)

.PHONY: profil-mbm-temoin
profil-mbm-temoin: build/maxwell3d build/triade build/veille-mbm
	$(PYTHON) outils/profil_mbm.py --temoin

.PHONY: sonder-mbm
sonder-mbm: build/triade
	$(PYTHON) outils/profil_mbm.py --sonder

# Les archives et les mesures locales partagent build/ avec les exécutables.
.PHONY: clean
clean:
	$(RM) rapport/cavite.svg rapport/sonde.svg rapport/tm111.svg
	$(RM) rapport/debit-ryzen.svg rapport/remplissages-ryzen.svg rapport/ibs-ryzen.svg
	$(RM) rapport/placement-ryzen.svg rapport/placement-lignes-ryzen.svg rapport/roofline-ryzen.svg rapport/hotspots-ryzen.svg
	$(RM) build/maxwell3d build/verifier-invariants build/triade build/veille-mbm
	$(RM) outils/__pycache__/*.pyc tests/__pycache__/*.pyc rapport/__pycache__/*.pyc
	@for d in outils/__pycache__ tests/__pycache__ rapport/__pycache__; do \
		if test -d "$$d"; then rmdir --ignore-fail-on-non-empty "$$d"; fi; \
	done

# Les figures utilisent les données archivées dans resultats/.
# Seule la construction du PDF requiert Typst.
.PHONY: figures rapport
figures:
	$(PYTHON) rapport/schema.py

rapport: figures
	$(TYPST) compile rapport/fiche.typ rapport/fiche.pdf
