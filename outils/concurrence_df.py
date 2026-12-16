"""Contrôle du ralentissement de Yee sur le Ryzen 7 7735HS, aux placements 4 + 4."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime
import hashlib
from io import StringIO
import os
from pathlib import Path
import re
import select
import signal
import subprocess
from tempfile import TemporaryDirectory
import time
from zipfile import ZIP_DEFLATED, ZipFile

from diagnostic_dram import coeurs_physiques, essai, placement
from profil_cpu import BUILD, CPU, REMPLISSAGES, instantane, relever_machine

YEE = [0, 2, 4, 6]
VOISIN = [8, 10, 12, 14]
DF = [f"amd_df/dram_channel_data_controller_{i}/" for i in range(4)]
FREQ = ["msr/aperf/", "msr/mperf/"]
COEUR = ["cycles", "instructions", REMPLISSAGES[1], REMPLISSAGES[2]]
CAS = ["yee", "dram", "yee+cache", "yee+dram", "cache"]
SECTEUR = Path("/sys/class/power_supply/ADP0/online")


def conditions():
    fichiers = [SECTEUR, Path("/sys/firmware/acpi/platform_profile")]
    for cpu in YEE + VOISIN:
        politique = CPU / f"cpu{cpu}/cpufreq"
        fichiers.extend([politique / "scaling_governor", politique / "energy_performance_preference"])
    return tuple(p.read_text().strip() for p in fichiers)


@contextmanager
def ouvrir_perf(chemin, cpus, groupes):
    ctl_r, ctl_w = os.pipe()
    ack_r, ack_w = os.pipe()
    cmd = ["perf", "stat", "-D", "-1", "--control", f"fd:{ctl_r},{ack_w}",
           "--no-big-num", "--no-scale", "-A", "-C", ",".join(map(str, cpus)),
           "-x", ";", "-o", str(chemin)]
    for groupe in groupes:
        cmd.extend(["-e", "{" + ",".join(groupe) + "}"])
    try:
        proc = subprocess.Popen(cmd, pass_fds=(ctl_r, ack_w), stderr=subprocess.PIPE,
                                text=True, env=dict(os.environ, LC_ALL="C"))
    except BaseException:
        os.close(ctl_w)
        os.close(ack_r)
        raise
    finally:
        os.close(ctl_r)
        os.close(ack_w)
    try:
        yield ctl_w, ack_r
        proc.send_signal(signal.SIGINT)
        _, err = proc.communicate(timeout=5)
        if proc.returncode not in (0, -signal.SIGINT):
            raise RuntimeError(f"perf {chemin.name} : {err}")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(ctl_w)
        os.close(ack_r)


def commander(groupes, action):
    for ctl, _ in groupes:
        os.write(ctl, action + b"\n")
    for _, ack in groupes:
        if not select.select([ack], [], [], 5)[0] or os.read(ack, 32).rstrip(b"\x00") != b"ack\n":
            raise RuntimeError("Acquittement perf manquant")


def lire_perf(chemin, cpus, groupes):
    valeurs = {}
    durees = []
    with chemin.open() as f:
        for ligne in csv.reader(f, delimiter=";"):
            if not ligne or not ligne[0].startswith("CPU"):
                continue
            cpu = int(ligne[0][3:])
            evenement = ligne[3].removesuffix(" [cpu]")
            cle = (cpu, evenement)
            if cle in valeurs or float(ligne[5]) != 100:
                raise ValueError(f"{chemin.name} : comptage incomplet pour {cle}")
            compte, duree = int(ligne[1]), int(ligne[4])
            if compte < 0 or not 1.95e9 <= duree <= 2.15e9:
                raise ValueError(f"{chemin.name} : valeur ou durée inattendue")
            valeurs[cle] = compte
            durees.append(duree)
    if set(valeurs) != {(c, e) for c in cpus for g in groupes for e in g}:
        raise ValueError(f"{chemin.name} : événements ou CPU manquants")
    return min(durees), valeurs


def mesurer(dossier, label):
    df = dossier / f"{label}-df.csv"
    coeurs = dossier / f"{label}-coeurs.csv"
    with ouvrir_perf(df, [0], [DF]) as gdf, ouvrir_perf(coeurs, YEE + VOISIN, [FREQ, COEUR]) as gc:
        groupes = (gdf, gc)
        commander(groupes, b"disable")
        time.sleep(1.25)
        avant = time.monotonic_ns()
        commander(groupes, b"enable")
        debut_commun = time.monotonic_ns()
        time.sleep(2)
        fin_commun = time.monotonic_ns()
        commander(groupes, b"disable")
        apres = time.monotonic_ns()
    duree_df, canaux = lire_perf(df, [0], [DF])
    _, compte = lire_perf(coeurs, YEE + VOISIN, [FREQ, COEUR])
    if fin_commun - debut_commun < 1_900_000_000:
        raise ValueError(f"{label} : recouvrement des groupes trop court")
    res = dict(avant_perf_ns=avant, apres_perf_ns=apres, debut_commun_ns=debut_commun,
               fin_commun_ns=fin_commun, commun_min_s=(fin_commun - debut_commun) / 1e9,
               df_Go_s=64 * sum(canaux.values()) / duree_df)
    for nom, cpus in (("yee", YEE), ("voisin", VOISIN)):
        def somme(e):
            return sum(compte[cpu, e] for cpu in cpus)
        # APERF/MPERF pondéré sur les périodes actives des quatre CPU logiques.
        res[f"{nom}_aperf_sur_mperf"] = somme(FREQ[0]) / somme(FREQ[1]) if somme(FREQ[1]) else ""
        for evt in COEUR[2:]:
            ins = somme("instructions")
            res[f"{nom}_{evt.split('.')[-1]}_par_1000_inst"] = 1000 * somme(evt) / ins if ins else ""
    return res


@contextmanager
def lancer_voisin(mode):
    env, aff = placement(VOISIN)
    args = [*aff, str(BUILD / "triade"), f"--voisin-{mode}"]
    with subprocess.Popen(args, env=dict(env, MAXWELL_PLACEMENT="1"), text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
        try:
            if not select.select([p.stdout], [], [], 15)[0] or p.stdout.readline().strip() != "TRIADE_PRETE":
                raise RuntimeError("Échauffement du voisin incomplet")
            resultat = {}
            yield resultat
            p.terminate()  # Arrêt entre deux passages puis contrôle des valeurs par le binaire.
            sortie, erreurs = p.communicate(timeout=10)
            places = re.findall(r"^thread=(\d+) cpu_observe=(\d+) cpu_autorises=\s*(\d+)\s*$", erreurs, re.M)
            if p.returncode or sorted(tuple(map(int, x)) for x in places) != [(i, c, c) for i, c in enumerate(VOISIN)]:
                raise RuntimeError(f"Contrôle ou placement du voisin invalide : {erreurs}")
            ligne, = csv.DictReader(StringIO(sortie))
            if int(ligne["threads"]) != 4 or int(ligne["pas"]) <= 0 or float(ligne["secondes"]) <= 0:
                raise ValueError(f"Travail du voisin incorrect : {ligne}")
            attendu = 16 * 1024 if mode == "cache" else 8 * 1024 * 1024
            if int(ligne["elements"]) != attendu:
                raise ValueError("Taille des tableaux incorrecte")
            resultat.update({f"voisin_{k}": v for k, v in ligne.items()})
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate()


def essai_instrumente(cas, dossier, label, pool):
    def collecter():
        future = pool.submit(mesurer, dossier, label)
        yee = {}
        if "yee" in cas:
            ligne = essai("yee", YEE, 548, dossier, label, verifier_placement=True)
            yee = {k: ligne[k] for k in ("secondes", "debit_app", "sonde_finale", "debut_certain_mono_s", "fin_certaine_mono_s")}
        return dict(**future.result(), **yee)

    voisin = {}
    if cas.endswith(("dram", "cache")):
        with lancer_voisin(cas.split("+")[-1]) as voisin:
            res = collecter()
    else:
        res = collecter()
    debut = res["avant_perf_ns"] / 1e9
    fin = res["apres_perf_ns"] / 1e9
    if "yee" in cas and not res["debut_certain_mono_s"] <= debut < fin <= res["fin_certaine_mono_s"]:
        raise ValueError(f"{label} : fenêtre hors de Yee")
    if voisin:
        va, vb = (float(voisin[k]) for k in ("voisin_debut_mono_s", "voisin_fin_mono_s"))
        if not va <= debut < fin <= vb:
            raise ValueError(f"{label} : fenêtre hors du voisin")
        if "yee" in cas and not va <= res["debut_certain_mono_s"] < res["fin_certaine_mono_s"] <= vb:
            raise ValueError(f"{label} : voisin trop court")
    return dict(**res, **voisin)


def campagne(qualification):
    etat = conditions()
    if not qualification and etat[0] != "1":
        raise RuntimeError("La campagne finale est prévue sur secteur. Le mode --qualification exécute un bloc.")
    if list(etat[1:]) != ["performance"] * (len(etat) - 1) or coeurs_physiques() != YEE + VOISIN:
        raise RuntimeError("Vérifier le profil performance et la topologie des huit cœurs")
    mode = "qualification" if qualification else "finale"
    archive = BUILD / f"concurrence-df-{mode}-{datetime.now():%Y%m%d-%H%M%S-%f}.zip"
    lignes = []
    print(archive, flush=True)
    with TemporaryDirectory(dir=BUILD) as tmp, ThreadPoolExecutor(max_workers=1) as pool:
        dossier = Path(tmp)
        relever_machine(dossier)
        instantane(dossier, "avant")
        (dossier / "conditions.txt").write_text(f"{mode}\n{etat}\n" + "\n".join(
            hashlib.sha256((BUILD / nom).read_bytes()).hexdigest() + "  " + nom for nom in ("maxwell3d", "triade")))
        try:
            nb = 1 if qualification else len(CAS)
            for i in range(nb):
                ordre = ["fond", *CAS[i:], *CAS[:i]]
                if i == nb - 1:
                    ordre.append("fond")
                for j, cas in enumerate(ordre):
                    label = f"{i+1}-{j+1}-{cas}"
                    if conditions() != etat:
                        raise ValueError(f"{label} : alimentation ou profil modifié avant la mesure")
                    res = essai_instrumente(cas, dossier, label, pool)
                    if conditions() != etat:
                        raise ValueError(f"{label} : alimentation ou profil modifié en cours de mesure")
                    lignes.append(dict(bloc=i+1, cas=cas, **res))
                    print(label, f"{res['df_Go_s']:.2f} Go/s", flush=True)
        except BaseException as e:
            (dossier / "interruption.txt").write_text(str(e))
            raise
        finally:
            if lignes:
                cles = list(dict.fromkeys(k for r in lignes for k in r))
                with (dossier / "mesures.csv").open("w", newline="") as f:
                    table = csv.DictWriter(f, fieldnames=cles)
                    table.writeheader()
                    table.writerows(lignes)
            instantane(dossier, "apres")
            with ZipFile(archive, "x", ZIP_DEFLATED) as z:
                for p in sorted(dossier.iterdir()):
                    z.write(p, p.name)
                for nom in ("outils/concurrence_df.py", "outils/diagnostic_dram.py", "src/triade.cpp"):
                    z.write(BUILD.parent / nom, nom)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qualification", action="store_true", help="Un seul bloc sur l’alimentation courante.")
    campagne(parser.parse_args().qualification)
