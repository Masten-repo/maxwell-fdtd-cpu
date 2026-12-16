"""Comparer le compteur Linux MBM de la racine resctrl pendant les pas de Yee et la triade."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import math
import os
from pathlib import Path
from statistics import median
import subprocess
from tempfile import TemporaryDirectory
from threading import Event
import time
from zipfile import ZIP_DEFLATED, ZipFile

from diagnostic_dram import coeurs_physiques, essai
from profil_cpu import BUILD, RACINE, instantane, relever_machine

RESCTRL = Path("/sys/fs/resctrl")


def domaine_racine(racine):
    domaines = sorted(p for p in (racine / "mon_data").glob("mon_L3_*") if p.is_dir())
    if len(domaines) != 1:
        raise ValueError(f"Un domaine L3 racine est attendu sur l’ASUS, trouvé(s) : {domaines}.")
    # Mesurer le groupe racine sur cette machine personnelle. Si des groupes
    # existent, son trafic ne représente plus forcément l'ensemble de la charge.
    if any((racine / "mon_groups").iterdir()) or any((p / "tasks").is_file() for p in racine.iterdir() if p.is_dir()):
        raise ValueError("Groupes resctrl supplémentaires présents. Portée du compteur racine à examiner.")
    return domaines[0]


def configuration(racine):
    info = racine / "info/L3_MON"
    features = (info / "mon_features").read_text().split()
    if "mbm_total_bytes" not in features:
        raise ValueError(f"mbm_total_bytes absent des événements exposés : {features}")
    compteur = domaine_racine(racine) / "mbm_total_bytes"
    masque = info / "mbm_total_bytes_config"
    filtre = masque.read_text().strip() if masque.exists() else "filtre non exposé"
    return compteur, filtre


def lire_compteur(fichier):
    avant = time.monotonic_ns()
    texte = fichier.read_text().strip()
    apres = time.monotonic_ns()
    if not texte.isdecimal():
        raise ValueError(f"{fichier} : lecture MBM indisponible ({texte!r}).")
    return int(texte), avant, apres


def echantillon(fichier, attente=0.0, duree=2.0):
    time.sleep(attente)
    debut, t0, t1 = lire_compteur(fichier)
    time.sleep(duree)
    fin, t2, t3 = lire_compteur(fichier)
    if fin < debut or t2 <= t1:
        raise ValueError("Compteur décroissant ou horodatages invalides.")
    # Chaque lecture réelle se trouve entre les deux horodatages qui l'encadrent.
    delta = fin - debut
    return dict(octets_debut=debut, octets_fin=fin, t0_ns=t0, t1_ns=t1, t2_ns=t2, t3_ns=t3,
                mbm_Go_s=delta / ((t2+t3-t0-t1) / 2),
                mbm_min_Go_s=delta / (t3-t0), mbm_max_Go_s=delta / (t2-t1))


def qualifier(lignes):
    repos = [r for r in lignes if r["charge"] == "repos"]
    essais = [r for r in lignes if r["charge"] != "repos"]
    if len(repos) != 2 or len(essais) != 18 or not all(r["fenetre_valide"] for r in essais):
        raise ValueError("Campagne incomplète ou fenêtre MBM extérieure à la boucle chaude.")
    if min(r["mbm_min_Go_s"] for r in essais) <= 0:
        raise ValueError("Compteur immobile sous charge.")
    if max(r["mbm_max_Go_s"] for r in repos) >= 0.05 * min(r["mbm_min_Go_s"] for r in essais):
        raise ValueError("Trafic du groupe racine au repos trop élevé pour la comparaison (critère de 5 %).")
    bilan = []
    for charge in ("triade", "yee"):
        for n in (3, 4, 8):
            valeurs = [r["mbm_Go_s"] for r in essais if r["charge"] == charge and r["threads"] == n]
            if len(valeurs) != 3:
                raise ValueError("Trois répétitions par configuration sont nécessaires.")
            bilan.append(f"{charge}, {n} cœurs : MBM {median(valeurs):.3f} Go/s "
                         f"({min(valeurs):.3f}–{max(valeurs):.3f}).")
    return bilan


def campagne(dossier, lignes, attente_fond=0.0):
    compteur, filtre = configuration(RESCTRL)
    (dossier / "compteur.txt").write_text(f"{compteur}\nFiltre : {filtre}\n")
    cpus = coeurs_physiques()
    if len(cpus) < 8:
        raise ValueError("Cette comparaison requiert les huit cœurs physiques de l’ASUS.")
    cas = [(c, n) for n in (3, 4, 8) for c in ("triade", "yee")]
    # La première lecture après une reconfiguration peut renvoyer Unavailable.
    premiere = compteur.read_text().strip()
    (dossier / "lecture-initiale.txt").write_text(premiere + "\n")
    if premiere == "Unavailable":
        time.sleep(1.0)
    lire_compteur(compteur)
    pas = {}
    for c, n in cas:
        bref = essai(c, cpus[:n], 16, dossier, "calibration", verifier_placement=True)
        pas[c] = max(pas.get(c, 0), math.ceil(16 * 5 / bref["secondes"]))
    lignes.append(dict(charge="repos", repetition=0, **echantillon(compteur, attente=attente_fond)))
    with ThreadPoolExecutor(max_workers=1) as lecteur:
        for rep, ordre in enumerate((cas, list(reversed(cas)), cas[3:] + cas[:3])):
            for c, n in ordre:
                lecture = lecteur.submit(echantillon, compteur, 1.3)
                resultat = essai(c, cpus[:n], pas[c], dossier, "profil-mbm", verifier_placement=True)
                mesure = lecture.result()
                debut, fin = resultat["debut_certain_mono_s"], resultat["fin_certaine_mono_s"]
                dedans = debut <= mesure["t0_ns"] / 1e9 and mesure["t3_ns"] / 1e9 <= fin
                lignes.append(dict(charge=c, threads=n, repetition=rep+1, cpus=resultat["cpus"], pas=pas[c],
                                   secondes=resultat["secondes"], debit_app=resultat["debit_app"],
                                   unite_app=resultat["unite_app"], sonde_finale=resultat["sonde_finale"],
                                   placement_observe=resultat["placement_observe"],
                                   debut_certain_mono_s=debut, fin_certaine_mono_s=fin,
                                   fenetre_valide=int(dedans), **mesure))
            print(f"MBM : répétition {rep+1}/3 terminée.", flush=True)
    lignes.append(dict(charge="repos", repetition=4, **echantillon(compteur, attente=attente_fond)))
    if configuration(RESCTRL) != (compteur, filtre):
        raise ValueError("Configuration resctrl modifiée pendant la campagne.")
    return qualifier(lignes)


def campagne_avec_temoin(dossier, lignes):
    cpu = coeurs_physiques()[0]
    args = ["chrt", "--idle", "0", "taskset", "-c", str(cpu), str(BUILD / "veille-mbm"), str(os.getpid())]
    with subprocess.Popen(args, stdout=subprocess.PIPE, text=True) as temoin:
        try:
            if temoin.stdout.readline().strip() != "pret":
                raise RuntimeError("Échec du démarrage du témoin MBM.")
            if os.sched_getaffinity(temoin.pid) != {cpu} or os.sched_getscheduler(temoin.pid) != os.SCHED_IDLE:
                raise RuntimeError("Placement ou politique du témoin MBM inattendu.")
            (dossier / "temoin.txt").write_text(
                f"Boucle PAUSE sur CPU {cpu}, SCHED_IDLE, durant la calibration, les témoins de fond "
                "et les 18 essais. Les lignes repos mesurent le fond avec cette boucle seule, "
                "après cinq secondes d’attente suivant la calibration et le dernier essai.\n")
            time.sleep(0.5)
            bilan = campagne(dossier, lignes, attente_fond=5.0)
            if temoin.poll() is not None:
                raise RuntimeError("Arrêt prématuré du témoin MBM.")
            return bilan
        finally:
            temoin.terminate()


def relever_sonde(compteurs, phase, writer):
    for compteur in compteurs:
        debut = time.monotonic_ns()
        try:
            lecture = compteur.read_text().strip()
        except OSError as exc:
            lecture = f"{type(exc).__name__}: {exc.strerror}"
        fin = time.monotonic_ns()
        writer.writerow((phase, compteur.name, debut, fin, lecture))


def suivre_triade(compteurs, writer, arret):
    while not arret.is_set():
        relever_sonde(compteurs, "triade", writer)
        arret.wait(0.25)


def reponse_sonde(lignes, nom, debut, fin):
    # Le temps de chaque lecture complète doit appartenir à la boucle chaude.
    lectures = [r["lecture"] for r in lignes if r["phase"] == "triade" and r["compteur"] == nom
                and debut <= int(r["debut_ns"]) / 1e9 and int(r["fin_ns"]) / 1e9 <= fin]
    if len(lectures) < 2:
        return False, f"{nom} : {len(lectures)} lecture(s) dans la fenêtre certaine."
    if any(not t.isdecimal() for t in lectures):
        etats = ", ".join(sorted({t for t in lectures if not t.isdecimal()}))
        return False, f"{nom} : {sum(t.isdecimal() for t in lectures)}/{len(lectures)} lectures numériques ; {etats}."
    valeurs = [int(t) for t in lectures]
    if any(b < a for a, b in zip(valeurs, valeurs[1:])):
        return False, f"{nom} : recul du compteur pendant la triade."
    delta = valeurs[-1] - valeurs[0]
    return delta > 0, f"{nom} : {len(valeurs)} lectures numériques, variation {delta} octets pendant la triade."


def sonder(dossier):
    info = RESCTRL / "info/L3_MON"
    features = (info / "mon_features").read_text().split()
    domaine = domaine_racine(RESCTRL)
    compteurs = [domaine / nom for nom in ("mbm_total_bytes", "mbm_local_bytes") if nom in features]
    with (dossier / "compteurs.txt").open("w") as f:
        print(domaine, "mon_features", *features, sep="\n", file=f)
        for nom in ("num_rmids", "mbm_total_bytes_config", "mbm_local_bytes_config"):
            chemin = info / nom
            print(nom, chemin.read_text().strip() if chemin.exists() else "non exposé", file=f)
    if not compteurs:
        raise ValueError("Aucun des deux événements MBM n’est annoncé.")
    cpus = coeurs_physiques()[:3]
    chemin = dossier / "lectures.csv"
    with chemin.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("phase", "compteur", "debut_ns", "fin_ns", "lecture"))
        for _ in range(4):
            relever_sonde(compteurs, "repos-avant", writer)
            time.sleep(0.25)
        bref = essai("triade", cpus, 16, dossier, "calibration", verifier_placement=True)
        pas = max(16, math.ceil(16 * 3 / bref["secondes"]))
        arret = Event()
        with ThreadPoolExecutor(max_workers=1) as pool:
            lecture = pool.submit(suivre_triade, compteurs, writer, arret)
            try:
                triade = essai("triade", cpus, pas, dossier, "sonde", verifier_placement=True)
            finally:
                arret.set()
                lecture.result()
        for _ in range(4):
            relever_sonde(compteurs, "repos-apres", writer)
            time.sleep(0.25)
    with (dossier / "triade.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=triade)
        w.writeheader()
        w.writerow(triade)
    with chemin.open(newline="") as f:
        lignes = list(csv.DictReader(f))
    bilan, disponibles = [], []
    for compteur in compteurs:
        ok, message = reponse_sonde(lignes, compteur.name, triade["debut_certain_mono_s"], triade["fin_certaine_mono_s"])
        bilan.append(message)
        if ok:
            disponibles.append(compteur.name)
    if not disponibles:
        bilan.append("Aucun compteur MBM qualifié par cette sonde sur le groupe racine.")
    return bilan, bool(disponibles)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sonder", action="store_true", help="tester les deux compteurs au repos et sous triade")
    mode.add_argument("--temoin", action="store_true", help="comparer Yee et la triade avec un témoin SCHED_IDLE")
    args = parser.parse_args()
    prefixe = "sonde-mbm" if args.sonder else "profil-mbm"
    if args.temoin:
        prefixe = "profil-mbm-temoin"
    BUILD.mkdir(exist_ok=True)
    archive = BUILD / f"{prefixe}-{datetime.now():%Y%m%d-%H%M%S-%f}.zip"
    lignes, succes = [], False
    with TemporaryDirectory(dir=BUILD) as tmp:
        dossier = Path(tmp)
        relever_machine(dossier)
        instantane(dossier, "avant")
        try:
            if args.sonder:
                bilan, succes = sonder(dossier)
            else:
                bilan = campagne_avec_temoin(dossier, lignes) if args.temoin else campagne(dossier, lignes)
                succes = True
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
            bilan = [f"Comparaison MBM non qualifiée : {e}"]
        if lignes:
            with (dossier / "mesures.csv").open("w", newline="") as f:
                colonnes = dict.fromkeys(k for row in lignes for k in row)
                w = csv.DictWriter(f, fieldnames=colonnes)
                w.writeheader()
                w.writerows(lignes)
        instantane(dossier, "apres")
        (dossier / "bilan.txt").write_text("\n".join(bilan) + "\n")
        with ZipFile(archive, "x", ZIP_DEFLATED) as z:
            for p in sorted(dossier.iterdir()):
                z.write(p, p.name)
    print("\n".join(bilan))
    print("Archive :", archive.relative_to(RACINE))
    return 0 if succes else 1


if __name__ == "__main__":
    raise SystemExit(main())
