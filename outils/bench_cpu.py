"""Mesurer le débit des mises à jour de Yee sur CPU à maillage fixé."""
import argparse
import csv
from datetime import datetime
from io import StringIO
import math
import os
from pathlib import Path
import platform
from statistics import median
import subprocess

from verifier_3d import references_modales


RACINE = Path(__file__).resolve().parents[1]
EXE = RACINE / "build" / "maxwell3d"


def nom_cpu():
    # lscpu est fourni par util-linux sur les nœuds Linux et sur Mint.
    try:
        info = subprocess.check_output(["lscpu"], env={**os.environ, "LC_ALL": "C"}, text=True)
    except (OSError, subprocess.CalledProcessError):
        return platform.machine()
    for ligne in info.splitlines():
        cle, _, valeur = ligne.partition(":")
        if cle.strip() == "Model name":
            return valeur.strip()
    return platform.machine()


def mesurer(nx, threads, pas):
    env = dict(os.environ, OMP_NUM_THREADS=str(threads), OMP_DYNAMIC="FALSE")
    env.setdefault("OMP_PLACES", "cores")
    env.setdefault("OMP_PROC_BIND", "close")
    sortie = subprocess.check_output([EXE, "TM111", str(nx), "--bench", str(pas)],
                                     env=env, text=True)
    ligne, = csv.DictReader(StringIO(sortie))
    if int(ligne["threads"]) != threads:
        raise RuntimeError(f"OpenMP a lancé {ligne['threads']} thread(s) sur {threads} demandé(s).")
    if int(ligne["pas"]) != pas:
        raise RuntimeError("Le solveur a chronométré un nombre de pas inattendu.")
    secondes = float(ligne["secondes"])
    if not math.isfinite(secondes) or secondes <= 0:
        raise RuntimeError("Durée invalide. Augmenter le nombre de pas.")
    _, _, phase, amplitude = references_modales("TM111", nx)
    # La sonde suit aussi les pas de chauffe, exclus du débit chronométré.
    pas_total = pas + int(ligne["echauffement"])
    attendu = amplitude * math.cos(phase * pas_total)
    if not math.isclose(float(ligne["sonde_finale"]), attendu, rel_tol=0, abs_tol=3e-10):
        raise RuntimeError("La sonde finale diffère de la solution de Yee.")
    return {**ligne, "omp_places": env["OMP_PLACES"], "omp_proc_bind": env["OMP_PROC_BIND"]}


def main():
    disponibles = len(os.sched_getaffinity(0))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nx", type=int, nargs="+", default=[48, 144])
    parser.add_argument("--threads", type=int, nargs="+",
                        default=[n for n in (1, 2, 4) if n <= disponibles])
    parser.add_argument("--pas", type=int, default=50)
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    if any(n <= 0 or n % 12 for n in args.nx):
        parser.error("Les résolutions nx doivent être des multiples positifs de 12.")
    if min(args.threads) < 1 or min(args.pas, args.repetitions) < 1:
        parser.error("Le nombre de threads, de pas et de répétitions doit être positif.")
    if not EXE.is_file():
        parser.error("Compiler d’abord le solveur avec make.")
    cpu = nom_cpu()
    lignes = []
    print(f"CPU : {cpu} | TM111 | double précision | {args.pas} pas × {args.repetitions} répétitions")
    print("Cellules x×y×z   Threads    Médiane (ms)     Min–max (ms)    Gcellules/s    Gain / 1 thread")
    equipes = sorted(set(args.threads))
    for nx in args.nx:
        ny, nz = nx // 2, 4 * nx // 3
        travail = nx * ny * nz * args.pas
        temps_par_equipe = {threads: [] for threads in equipes}
        for rep in range(1, args.repetitions + 1):
            # Chaque équipe passe en première position une fois par cycle complet.
            debut = (rep - 1) % len(equipes)
            for threads in equipes[debut:] + equipes[:debut]:
                mesure = mesurer(nx, threads, args.pas)
                secondes = float(mesure["secondes"])
                temps_par_equipe[threads].append(secondes)
                lignes.append(dict(cpu=cpu, mode="TM111", nx=nx, ny=ny, nz=nz, repetition=rep,
                                   **mesure, gcellules_s=travail / secondes / 1e9))
        temps_reference = median(temps_par_equipe[1]) if 1 in equipes else None
        for threads, temps in temps_par_equipe.items():
            duree = median(temps)
            gain = "—" if temps_reference is None else f"{temps_reference / duree:.2f}×"
            etendue = f"{1e3 * min(temps):.2f}–{1e3 * max(temps):.2f}"
            grille = f"{nx}×{ny}×{nz}"
            print(f"{grille:>15} {threads:8} {1e3*duree:15.2f} {etendue:>16} {travail/duree/1e9:14.4f} {gain:>17}", flush=True)

    date = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    chemin = EXE.parent / f"bench-cpu-{date}.csv"
    with chemin.open("x", newline="") as fichier:
        tableau = csv.DictWriter(fichier, fieldnames=lignes[0].keys())
        tableau.writeheader()
        tableau.writerows(lignes)
    print(f"Mesures individuelles : {chemin.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
