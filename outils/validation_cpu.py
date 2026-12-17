"""Contrôler la physique, le placement de Yee et les métriques DRAM sur la machine locale."""
import argparse
import csv
from datetime import datetime
from io import StringIO
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np

from diagnostic_dram import coeurs_physiques, detecter_pcm, essai, mesurer_charges, placement
from profil_cpu import BUILD, RACINE, commande, instantane, relever_machine


def verifier_physique(dossier, cpus):
    """Vérifier les traces et les invariants sur un cœur puis sur quatre au maximum.

    Avec --physique-seule, dossier vaut None et les contrôles restent
    indépendants de la collecte des compteurs matériels.
    """
    for n in sorted({1, min(4, len(cpus))}):
        env, affinite = placement(cpus[:n])
        for nom, args in (("convergence", [sys.executable, str(RACINE / "outils/verifier_3d.py")]),
                          ("invariants", [str(BUILD / "verifier-invariants")])):
            proc = commande([*affinite, *args], env)
            if dossier is None:
                print(f"{nom} · {n} thread(s) · CPU {cpus[:n]}", flush=True)
                print(proc.stdout + proc.stderr, end="", flush=True)
            else:
                (dossier / f"{nom}-t{n}.txt").write_text(proc.stdout + proc.stderr)
            if proc.returncode:
                raise RuntimeError(f"Échec du contrôle {nom} à {n} thread(s). Voir la trace.")
            if nom == "invariants":
                lignes = list(csv.DictReader(StringIO(proc.stdout)))
                if len(lignes) != 6 or any(int(r["threads"]) != n for r in lignes):
                    raise ValueError(f"Nombre de cas ou taille de l’équipe incorrecte dans {nom}-t{n}.txt.")


def mesurer_placement(dossier, cpus, lignes):
    # Rotations d'une ligne de Williams : pour 8 cœurs, chaque équipe occupe
    # chaque position une fois et chaque transition ordonnée apparaît une fois.
    n = len(cpus)
    decalages = [0] + [(j+1)//2 if j % 2 else -j//2 for j in range(1, n)]
    for bloc in range(n):
        for position, decalage in enumerate(decalages, start=1):
            taille = 1 + (bloc + decalage) % n
            r = essai("yee", cpus[:taille], 148, dossier, f"placement-b{bloc+1}-t{taille}",
                      verifier_placement=True)
            lignes.append(dict(bloc=bloc+1, position=position, **r))
        print(f"Placement OpenMP : bloc {bloc+1}/{n} terminé.", flush=True)
    medianes = {t: median(r["debit_app"] for r in lignes if r["threads"] == t) for t in range(1, n+1)}
    meilleur = max(medianes, key=medianes.get)
    victoires = sum(all(r["debit_app"] < propre["debit_app"] for r in lignes
                        if r["bloc"] == propre["bloc"] and r["threads"] != meilleur)
                    for propre in lignes if propre["threads"] == meilleur)
    return (f"Plus grand débit médian observé : {medianes[meilleur]:.4f} Gcellules/s à {meilleur} cœur(s), "
            f"strictement en tête dans {victoires}/{n} blocs. Débits individuels dans placement.csv.")


def ecrire_csv(chemin, lignes):
    if lignes:
        with chemin.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=lignes[0])
            w.writeheader()
            w.writerows(lignes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--physique-seule", action="store_true",
                        help="vérifier les modes et invariants sans benchmark ni collecte matérielle")
    args = parser.parse_args()
    cpus = coeurs_physiques()
    if args.physique_seule:
        verifier_physique(None, cpus)
        return 0
    BUILD.mkdir(exist_ok=True)
    archive = BUILD / f"validation-cpu-{datetime.now():%Y%m%d-%H%M%S-%f}.zip"
    bilan, echelle, df = [], [], []
    with TemporaryDirectory(dir=BUILD) as tmp:
        dossier = Path(tmp)
        relever_machine(dossier)
        with (dossier / "versions.txt").open("w") as f:
            print("Python", sys.version, "NumPy", np.__version__, file=f)
            for args in (["git", "-C", str(RACINE), "status", "--short"],
                         ["sha256sum", *(str(BUILD / b) for b in ("maxwell3d", "triade", "verifier-invariants"))]):
                proc = commande(args)
                print(args, proc.returncode, proc.stdout, proc.stderr, sep="\n", file=f)
        instantane(dossier, "avant")
        modinfo = commande(["modinfo", "-F", "filename", "amd_uncore"])
        (dossier / "uncore.txt").write_text(
            f"modinfo amd_uncore : code={modinfo.returncode}\n{modinfo.stdout}{modinfo.stderr}\n"
            f"module présent dans sysfs : {Path('/sys/module/amd_uncore').exists()}\n"
            f"PMU amd_df visible : {Path('/sys/bus/event_source/devices/amd_df/type').is_file()}\n")
        succes = False
        try:
            verifier_physique(dossier, cpus)
            bilan.append("Traces modales, ordre, parois, divergences et énergie : contrôles CPU réussis.")
            print(bilan[-1], flush=True)
            bilan.append(mesurer_placement(dossier, cpus, echelle))
            pcm, repos = detecter_pcm(dossier, perf_linux=True)
            if pcm:
                equipes = sorted({max(1, len(cpus)//2), len(cpus)})
                resultats, _, repos_apres = mesurer_charges(dossier, cpus, equipes, pcm, repos, df)
                bilan.extend(resultats)
                succes = (len(equipes) == 2 and len(df) == 6 * len(equipes)
                          and all(r["fenetre_valide"] for r in df)
                          and repos_apres is not None)
            else:
                journal = dossier / "repos-avant.log"
                if journal.exists() and "Unknown metric: 'memory'" in journal.read_text():
                    bilan.append("uProf refuse le groupe memory pour cette plateforme. Voir repos-avant.log.")
                else:
                    bilan.append("Mesure DF indisponible : voir uncore.txt, uprof.txt et repos-avant.log s’il existe.")
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            bilan.append(f"Collecte partielle : {exc}")
        ecrire_csv(dossier / "placement.csv", echelle)
        ecrire_csv(dossier / "df.csv", df)
        instantane(dossier, "apres")
        (dossier / "bilan.txt").write_text("\n".join(bilan) + "\n")
        with ZipFile(archive, "x", ZIP_DEFLATED) as z:
            for p in sorted(dossier.iterdir()):
                z.write(p, p.name)
    print("\n".join(bilan))
    print("Archive :", archive.relative_to(RACINE), flush=True)
    return 0 if succes else 1


if __name__ == "__main__":
    sys.exit(main())
