"""Rassembler la topologie Linux, le placement OpenMP et un premier profil perf."""
import argparse
import csv
from datetime import datetime
from io import StringIO
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from verifier_3d import references_modales

RACINE = Path(__file__).resolve().parents[1]
BUILD = RACINE / "build"
CPU = Path("/sys/devices/system/cpu")
COEURS = ("cycles", "instructions")
REMPLISSAGES = ("ls_dmnd_fills_from_sys.lcl_l2", "ls_dmnd_fills_from_sys.int_cache",
                "ls_dmnd_fills_from_sys.mem_io_local")
ENV = dict(os.environ, LC_ALL="C", PERF_PAGER="cat")


def lire(path):
    try:
        return path.read_text().strip()
    except OSError:
        return "indisponible"


def commande(args, env=ENV):
    try:
        return subprocess.run(args, env=env, text=True, capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(args, 1, "", str(exc))


def relever_machine(dossier):
    with (dossier / "machine.txt").open("w") as f:
        print("Noyau Linux", platform.release(), file=f)
        print("CPU autorisés au processus", sorted(os.sched_getaffinity(0)), file=f)
        print("OMP_PLACES =", ENV.get("OMP_PLACES", "cores"), file=f)
        print("OMP_PROC_BIND =", ENV.get("OMP_PROC_BIND", "close"), file=f)
        for args in (["lscpu"], ["lscpu", "--caches"], ["lscpu", "-e=CPU,CORE,SOCKET,NODE,CACHE,ONLINE"],
                     ["git", "-C", str(RACINE), "rev-parse", "HEAD"],
                     ["make", "-sBn", "-C", str(RACINE), "build/maxwell3d"],
                     ["sha256sum", str(BUILD / "maxwell3d")],
                     [os.environ.get("CXX", "g++"), "--version"]):
            proc = commande(args)
            print("$", *args, file=f)
            print(proc.stdout + proc.stderr, file=f)
        for chemin in (CPU / "smt/active", CPU / "cpufreq/boost", CPU / "amd_pstate/status",
                       Path("/proc/sys/kernel/perf_event_paranoid")):
            print(chemin, lire(chemin), file=f)
        pmu = Path("/sys/bus/event_source/devices")
        print("PMU visibles", ", ".join(sorted(p.name for p in pmu.glob("*"))), file=f)

    caches = set()
    for cpu in os.sched_getaffinity(0):
        for cache in (CPU / f"cpu{cpu}/cache").glob("index*"):
            caches.add(tuple(lire(cache / cle) for cle in
                             ("level", "type", "size", "shared_cpu_list",
                              "coherency_line_size", "ways_of_associativity")))
    with (dossier / "caches.csv").open("w", newline="") as f:
        table = csv.writer(f)
        table.writerow(["niveau", "type", "taille_instance_sysfs", "cpu_partageant_instance",
                        "octets_par_ligne", "associativite"])
        table.writerows(sorted(caches))


def instantane(dossier, suffixe):
    with (dossier / f"etat-{suffixe}.txt").open("w") as f:
        print(datetime.now().astimezone().isoformat(), file=f)
        for policy in sorted((CPU / "cpufreq").glob("policy*")):
            for cle in ("affected_cpus", "scaling_driver", "scaling_governor", "energy_performance_preference",
                        "scaling_min_freq", "scaling_max_freq", "scaling_cur_freq", "boost"):
                path = policy / cle
                if path.exists():
                    print(path, lire(path), file=f)
        for alim in Path("/sys/class/power_supply").glob("*"):
            for cle in ("type", "online", "status"):
                if (alim / cle).exists():
                    print(alim.name, cle, lire(alim / cle), file=f)
        for sonde in Path("/sys/class/hwmon").glob("hwmon*"):
            if lire(sonde / "name") in ("k10temp", "coretemp", "zenpower"):
                for capteur in sorted(sonde.glob("temp*_input")):
                    label = capteur.with_name(capteur.name.replace("input", "label"))
                    print(sonde.name, capteur.name, lire(label), lire(capteur), "millidegrés C", file=f)


def compteurs_valides(texte, attendus=COEURS):
    evenements = set()
    for ligne in csv.reader(texte.splitlines(), delimiter=";"):
        if len(ligne) < 5:
            continue
        for nom in attendus:
            if nom not in ligne[2]:
                continue
            try:
                valeur = float(ligne[0])
                taux_actif = float(ligne[4])
            except ValueError:
                continue
            if math.isfinite(valeur) and (valeur > 0 or (nom in REMPLISSAGES and valeur == 0)) and 0 < taux_actif <= 100:
                evenements.add(nom)
    return evenements == set(attendus)


def essai(dossier, nx, threads, pas, repetition, fifo=None, evenements=COEURS):
    prefixe = f"nx{nx}-t{threads}-r{repetition}"
    args = [str(BUILD / "maxwell3d"), "TM111", str(nx), "--bench", str(pas)]
    env = dict(ENV, OMP_NUM_THREADS=str(threads), OMP_DYNAMIC="FALSE", MAXWELL_PLACEMENT="1")
    env.setdefault("OMP_PLACES", "cores")
    env.setdefault("OMP_PROC_BIND", "close")
    env.pop("MAXWELL_PERF_DIR", None)
    compteurs = dossier / f"{prefixe}-perf.csv"
    if fifo:
        env["MAXWELL_PERF_DIR"] = str(fifo)
        groupe = "{" + ",".join(nom + ":u" for nom in evenements) + "}"
        args = ["perf", "stat", "--delay=-1", "--control", f"fifo:{fifo}/ctl,{fifo}/ack",
                "--no-big-num", "-x", ";", "-o", str(compteurs), "-e", groupe, "--", *args]
    proc = commande(args, env)
    (dossier / f"{prefixe}-placement.log").write_text(proc.stderr)
    (dossier / f"{prefixe}-solveur.csv").write_text(proc.stdout)
    if proc.returncode:
        raise RuntimeError(f"{prefixe} : {proc.stderr.strip()} (code {proc.returncode})")
    ligne, = csv.DictReader(StringIO(proc.stdout))
    _, _, phase, amplitude = references_modales("TM111", nx)
    attendu = amplitude * math.cos(phase * (pas + int(ligne["echauffement"])))
    if (int(ligne["threads"]) != threads or int(ligne["pas"]) != pas or
            not math.isclose(float(ligne["sonde_finale"]), attendu, abs_tol=3e-10, rel_tol=0)):
        raise RuntimeError(f"{prefixe} : contrôle du solveur ou de l’équipe OpenMP en échec.")
    if fifo and not compteurs_valides(lire(compteurs), evenements):
        raise RuntimeError(f"{prefixe} : compteurs absents ou non comptés (voir le CSV perf).")


def collecter(dossier, evenements=COEURS):
    relever_machine(dossier)
    equipes = [n for n in (1, 2, 4) if n <= len(os.sched_getaffinity(0))]
    instantane(dossier, "avant")
    for threads in equipes:
        essai(dossier, 48, threads, 10, 0)  # Placement disponible même sans accès au PMU.
    version = commande(["perf", "version"])
    (dossier / "perf-version.txt").write_text(version.stdout + version.stderr)
    if version.returncode:
        return "Topologie et placement collectés. perf indisponible, voir perf-version.txt."
    liste = commande(["perf", "list", "--raw-dump"])
    (dossier / "perf-list.txt").write_text(liste.stdout + liste.stderr)
    if evenements == REMPLISSAGES:
        details = commande(["perf", "list", "--details", "ls_dmnd_fills_from_sys*"])
        (dossier / "definitions-perf.txt").write_text(details.stdout + details.stderr)
        disponibles = set(liste.stdout.lower().split())
        absents = [nom for nom in evenements if nom not in disponibles and f"cpu/{nom}/" not in disponibles]
        if absents:
            return "Collecte partielle. Événements absents de perf list : " + ", ".join(absents)
    with TemporaryDirectory() as tmp:
        fifo = Path(tmp)
        for canal in ("ctl", "ack"):
            os.mkfifo(fifo / canal, 0o600)
        # Ordre d’équipe tournant. Les 3 répétitions sont conservées séparément.
        for nx, pas in ((48, 500), (144, 100)):
            for rep in range(3):
                i = rep % len(equipes)
                for threads in equipes[i:] + equipes[:i]:
                    essai(dossier, nx, threads, pas, rep + 1, fifo, evenements)
    return "Compteurs collectés pour chaque configuration : " + ", ".join(evenements)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remplissages", action="store_true", help="Mesurer les sources des remplissages de données à la demande sur Zen 3.")
    parser.add_argument("mesures", nargs="*", type=Path, help="CSV bruts des campagnes précédentes")
    args = parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    prefixe = "profil-cache" if args.remplissages else "profil-cpu"
    archive = BUILD / f"{prefixe}-{datetime.now():%Y%m%d-%H%M%S-%f}.zip"
    with TemporaryDirectory(dir=BUILD) as tmp:
        dossier = Path(tmp)
        try:
            bilan = collecter(dossier, REMPLISSAGES if args.remplissages else COEURS)
        except (OSError, RuntimeError, ValueError, KeyError) as exc:
            bilan = f"Collecte partielle. {exc}"
        instantane(dossier, "apres")
        (dossier / "bilan.txt").write_text(bilan + "\n")
        with ZipFile(archive, "x", ZIP_DEFLATED) as z:
            for fichier in sorted(dossier.iterdir()):
                z.write(fichier, fichier.name)
            for p in args.mesures:
                if p.is_file():
                    z.write(p, f"mesures-source/{p.name}")
                else:
                    print(f"CSV source introuvable : {p}")
    print(bilan)
    print(f"Archive : {archive.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
