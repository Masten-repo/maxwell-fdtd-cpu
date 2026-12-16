"""Comparer Yee à une triade sur le même placement, avec AMDuProfPcm si disponible."""
import csv
from collections import defaultdict
from datetime import datetime
from io import StringIO
import math
import os
from pathlib import Path
import re
import select
import shutil
from statistics import median
import subprocess
from tempfile import TemporaryDirectory
import time
from zipfile import ZIP_DEFLATED, ZipFile

from profil_cpu import BUILD, CPU, ENV, commande, instantane, relever_machine
from verifier_3d import references_modales


def coeurs_physiques():
    selection = {}
    for cpu in sorted(os.sched_getaffinity(0)):
        topologie = CPU / f"cpu{cpu}/topology"
        socket = int((topologie / "physical_package_id").read_text())
        coeur = int((topologie / "core_id").read_text())
        selection.setdefault((socket, coeur), cpu)
    premier_socket = min(socket for socket, _ in selection)
    return [cpu for (socket, _), cpu in sorted(selection.items()) if socket == premier_socket][:8]


def lire_debits(fichiers):
    # Accepter une paire unique de totaux système, avec unités explicites.
    attendus = ("totalmemrdbw(gb/s)", "totalmemwrbw(gb/s)")
    systeme = {"system", "system(aggregated)"}
    mesures = []
    for fichier in fichiers:
        with fichier.open(encoding="utf-8-sig", errors="replace", newline="") as entree:
            lignes = [[re.sub(r"\s+", "", champ.lower()) for champ in ligne] for ligne in csv.reader(entree)]
        for i, ligne in enumerate(lignes):
            if all(ligne.count(nom) == 1 for nom in attendus):
                # Rapport large produit avec -A system ; une seule ligne cumulative.
                indices = [ligne.index(nom) for nom in attendus]
                for valeurs in lignes[i+1:]:
                    if not any(valeurs):
                        continue
                    if len(valeurs) != len(ligne):
                        break
                    if any(re.match(r"^(package|socket|numa|ccd|ccx|core)[-_=:]?\d+", v) for v in valeurs):
                        return None
                    mesures.append([valeurs[j] for j in indices])
            if not ligne or ligne[0] not in ("metric", "metrics"):
                continue
            colonnes = [j for j, nom in enumerate(ligne) if nom in systeme]
            if len(colonnes) != 1:
                continue
            # Rapport transposé, une ligne par métrique. Ignorer les colonnes par socket.
            j, valeurs = colonnes[0], {}
            for suite in lignes[i+1:]:
                if len(suite) <= j or not any(suite) or suite[0] in ("metric", "metrics"):
                    break
                if suite[0] in attendus:
                    if suite[0] in valeurs:
                        return None
                    valeurs[suite[0]] = suite[j]
            if all(nom in valeurs for nom in attendus):
                mesures.append([valeurs[nom] for nom in attendus])
    if len(mesures) != 1:
        return None
    try:
        valeurs = tuple(map(float, mesures[0]))
    except ValueError:
        return None
    return valeurs if all(math.isfinite(v) and v >= 0 for v in valeurs) else None


def sonde_pcm(pcm, dossier, label):
    prefixe = dossier / label
    args = [*pcm, "-m", "memory", "-a", "-A", "system", "-C", "-d", "2", "-o", str(prefixe)]
    proc = commande(args)
    prefixe.with_suffix(".log").write_text(f"{args!r}\ncode={proc.returncode}\n" + proc.stdout + proc.stderr)
    if proc.returncode:
        return False, None
    fichiers = [p for p in sorted(dossier.glob(label + "*.csv")) if p.stat().st_size]
    valeurs = lire_debits(fichiers)
    return valeurs is not None, valeurs


def detecter_pcm(dossier, perf_linux=False):
    choix = os.environ.get("UPROF_PCM")
    exe = shutil.which(choix or "AMDuProfPcm")
    if not exe and not choix:
        for racine in (BUILD / "uprof/opt", Path("/opt")):
            exe = next((str(p) for p in sorted(racine.glob("AMDuProf*/bin/AMDuProfPcm"), reverse=True)
                        if os.access(p, os.X_OK)), None)
            if exe:
                break
    if not exe:
        (dossier / "uprof.txt").write_text("AMDuProfPcm introuvable. Vérifier UPROF_PCM, PATH, build/uprof/opt et /opt.\n")
        return None, None
    with (dossier / "uprof.txt").open("w") as sortie:
        for args in ([exe, "-v"], [exe, "info", "--metrics"]):
            proc = commande(args)
            print(args, f"code={proc.returncode}", proc.stdout, proc.stderr, sep="\n", file=sortie)
    pcm = [exe, "-X"] if perf_linux else [exe]
    disponible, repos = sonde_pcm(pcm, dossier, "repos-avant")
    return (pcm if disponible else None), repos


def placement(cpus):
    places = ",".join("{" + str(cpu) + "}" for cpu in cpus)
    env = dict(ENV, OMP_NUM_THREADS=str(len(cpus)), OMP_PLACES=places, OMP_PROC_BIND="close",
               OMP_DYNAMIC="FALSE", OMP_DISPLAY_AFFINITY="FALSE", OMP_DISPLAY_ENV="FALSE")
    env.pop("MAXWELL_PERF_DIR", None)
    env.pop("MAXWELL_PLACEMENT", None)
    env.pop("MAXWELL_TRACE_TRIADE", None)
    # Le masque hérité s'applique également à la triade et à la phase d'initialisation.
    return env, ["taskset", "-c", ",".join(map(str, cpus))]


def essai(charge, cpus, pas, dossier, label, pcm=None, verifier_placement=False):
    env, affinite = placement(cpus)
    if verifier_placement:
        env["MAXWELL_PLACEMENT"] = "1"
    tache = [str(BUILD / "triade"), str(pas)] if charge == "triade" else [
        str(BUILD / "maxwell3d"), "TM111", "144", "--bench", str(pas)]
    args = [*affinite, *tache]
    avant = time.monotonic()
    with subprocess.Popen(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
        try:
            debits, fenetre = None, None
            if pcm:
                time.sleep(1.0)
                debut_pcm = time.monotonic()
                _, debits = sonde_pcm(pcm, dossier, label)
                fenetre = (debut_pcm, time.monotonic())
            sortie, erreurs = proc.communicate(timeout=120)
        except BaseException:
            proc.kill()
            proc.communicate()
            raise
    apres = time.monotonic()
    if proc.returncode:
        raise RuntimeError(f"{label} : {erreurs or proc.returncode}")
    if verifier_placement:
        rencontres = re.findall(r"^thread=(\d+) cpu_observe=(\d+) cpu_autorises=[ \t]*(\d+)[ \t]*$", erreurs, re.M)
        attendu = {(t, cpu, cpu) for t, cpu in enumerate(cpus)}
        if {tuple(map(int, x)) for x in rencontres} != attendu or len(rencontres) != len(attendu):
            raise ValueError(f"{label} : placement inattendu. {erreurs}")
    ligne, = csv.DictReader(StringIO(sortie))
    secondes = float(ligne["secondes"])
    if not math.isfinite(secondes) or secondes <= 0 or int(ligne["pas"]) != pas or int(ligne["threads"]) != len(cpus):
        raise ValueError(f"{label} : chronométrage, nombre de pas ou équipe OpenMP invalide.")
    if charge == "yee":
        _, _, phase, amplitude = references_modales("TM111", 144)
        attendu = amplitude * math.cos(phase * (pas + int(ligne["echauffement"])))
        if not math.isclose(float(ligne["sonde_finale"]), attendu, rel_tol=0, abs_tol=3e-10):
            raise ValueError(f"{label} : sonde incorrecte.")
        travail = 144 * 72 * 192 * pas
    else:
        travail = 24 * int(ligne["elements"]) * pas

    # Toute la prise de mesure doit être dans le calcul. Sa fenêtre certaine
    # commence au plus tard à après - secondes et finit au plus tôt à avant + secondes.
    valide = bool(fenetre and debits is not None and
                  fenetre[0] >= apres - secondes and fenetre[1] <= avant + secondes)
    return dict(charge=charge, threads=len(cpus), cpus=",".join(map(str, cpus)), pas=pas,
                sonde_finale=ligne.get("sonde_finale", ""), placement_observe=erreurs.strip() if verifier_placement else "",
                secondes=secondes, debit_app=travail/secondes/1e9,
                unite_app="Gcellules/s" if charge == "yee" else "Go_utiles/s",
                duree_processus_s=apres-avant,
                debut_certain_mono_s=apres-secondes, fin_certaine_mono_s=avant+secondes,
                debut_pcm_relatif_s=fenetre[0]-avant if fenetre else "",
                fin_pcm_relative_s=fenetre[1]-avant if fenetre else "",
                fenetre_valide=int(valide), lecture_Go_s=debits[0] if valide else "",
                ecriture_Go_s=debits[1] if valide else "")


def concurrence(dossier, cpus, pas_yee, pas_triade):
    # Un seul CPU logique par cœur. Les deux ensembles sont disjoints.
    n = len(cpus) // 2
    solveur, temoin = cpus[:n], cpus[n:2*n]
    env, affinite = placement(temoin)
    mesures = []
    for rep in range(1, 5):
        seul = essai("triade", temoin, pas_triade, dossier, "triade-seule")
        paire = {}
        for voisin in ((False, True) if rep % 2 else (True, False)):
            if not voisin:
                paire["seul"] = essai("yee", solveur, pas_yee, dossier, "yee-seul")
                continue
            trace = dossier / f"triade-voisine-r{rep}.txt"
            args = [*affinite, str(BUILD / "triade"), str(pas_triade * 4)]
            with subprocess.Popen(args, env=dict(env, MAXWELL_TRACE_TRIADE=str(trace)),
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
                try:
                    actifs, _, _ = select.select([proc.stderr], [], [], 30)
                    if not actifs or proc.stderr.readline().strip() != "TRIADE_PRETE":
                        raise RuntimeError("La triade voisine n’a pas signalé la fin de son échauffement.")
                    paire["ensemble"] = essai("yee", solveur, pas_yee, dossier, "yee-avec-triade")
                    sortie, err = proc.communicate(timeout=120)
                    if proc.returncode:
                        raise RuntimeError(f"Triade voisine en échec : {err}")
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.communicate()
            triade, = csv.DictReader(StringIO(sortie))
            if int(triade["threads"]) != len(temoin):
                raise ValueError("Équipe OpenMP de la triade voisine incorrecte.")
            y = paire["ensemble"]
            bornes = [float(t) for t in trace.read_text().splitlines()]
            if len(bornes) != int(triade["pas"])+1 or any(b <= a for a, b in zip(bornes, bornes[1:])):
                raise ValueError("Trace de la triade incomplète.")
            dedans = [t for t in bornes if y["debut_certain_mono_s"] <= t <= y["fin_certaine_mono_s"]]
            recouvrement = dedans[-1] - dedans[0] if len(dedans) >= 2 else 0
            bande = (24 * int(triade["elements"]) * (len(dedans)-1) / recouvrement / 1e9
                     if recouvrement else 0)
        mesures.append(dict(repetition=rep, cpus_yee=paire["seul"]["cpus"], cpus_triade=seul["cpus"],
                           pas_yee=pas_yee, yee_seul_s=paire["seul"]["secondes"], yee_avec_triade_s=y["secondes"],
                           triade_seule_Go_utiles_s=seul["debit_app"], triade_concurrente_Go_utiles_s=bande,
                           fraction_temps_recouvert=recouvrement/y["secondes"],
                           debut_certain_mono_s=y["debut_certain_mono_s"], fin_certaine_mono_s=y["fin_certaine_mono_s"]))
    with (dossier / "concurrence.csv").open("w", newline="") as f:
        table = csv.DictWriter(f, fieldnames=mesures[0])
        table.writeheader()
        table.writerows(mesures)
    if any(r["fraction_temps_recouvert"] < 0.8 for r in mesures):
        return "Test de concurrence : recouvrement insuffisant pour conclure."
    temps = [r["yee_avec_triade_s"]/r["yee_seul_s"] for r in mesures]
    debit = [r["triade_concurrente_Go_utiles_s"]/r["triade_seule_Go_utiles_s"] for r in mesures]
    resultat = (f"Concurrence sur cœurs disjoints : rapport des temps Yee {min(temps):.2f}–{max(temps):.2f}, "
                f"débit utile conservé par la triade {100*min(debit):.0f}–{100*max(debit):.0f} %. ")
    if max(temps) <= 1.05 and min(debit) >= 0.5:
        return resultat + "Une marge de débit exploitable est observée avec cette charge concurrente."
    if min(temps) >= 1.10:
        return resultat + "Le voisin ralentit Yee d’au moins 10 % dans les quatre paires."
    return resultat + "Les quatre paires ne franchissent pas un même seuil de décision."


def conclure(lignes, equipes, repos):
    groupes = defaultdict(list)
    for ligne in lignes:
        groupes[ligne["charge"], ligne["threads"]].append(ligne)
    texte = []
    for (charge, threads), groupe in sorted(groupes.items()):
        utile = median(x["debit_app"] for x in groupe)
        texte.append(f"{charge:7s} {threads} thread(s) : {utile:.4f} {groupe[0]['unite_app']} (médiane).")
    if len(equipes) != 2 or None in repos or any(not x["fenetre_valide"] for x in lignes):
        return texte + ["Diagnostic DRAM non chiffrable pour cette collecte. Voir uprof.txt et les journaux bruts."]
    totaux = {k: [r["lecture_Go_s"] + r["ecriture_Go_s"] for r in g] for k, g in groupes.items()}
    for (charge, threads), valeurs in sorted(totaux.items()):
        texte.append(f"DF {charge}, {threads} thread(s) : {median(valeurs):.2f} Go/s (lecture + écriture).")
    petite, grande = equipes
    if any(min(r["lecture_Go_s"], r["ecriture_Go_s"]) <= 0
           for n in equipes for r in groupes["triade", n]):
        return texte + ["La triade ne fait pas réagir les deux compteurs en charge. Référence non qualifiée."]
    demi, plein = totaux["triade", petite], totaux["triade", grande]
    base = max(sum(b) for b in repos)
    if min(v for g in totaux.values() for v in g) <= 0 or base >= 0.05 * min(v for g in totaux.values() for v in g):
        return texte + ["Trafic de fond trop élevé ou mesure nulle : comparaison non qualifiée."]
    if min(plein)/max(demi) < 0.9 or max(plein)/min(demi) > 1.1:
        return texte + ["La triade ne présente pas de plateau reproductible à ±10 % entre les deux équipes."]
    for threads in equipes:
        g = groupes["yee", threads]
        reference = groupes["triade", grande]
        parts = lambda rows: [r["lecture_Go_s"] / (r["lecture_Go_s"] + r["ecriture_Go_s"]) for r in rows]
        if max(abs(x-y) for x in parts(g) for y in parts(reference)) > 0.1:
            texte.append(f"{threads} threads : parts de lecture différentes de plus de 10 points ; référence à ajuster.")
            continue
        y = totaux["yee", threads]
        bas, haut = min(y)/max(plein), max(y)/min(plein)
        if bas >= 0.90 and haut <= 1.10:
            avis = "Yee atteint le plateau de la triade selon le critère choisi."
        elif haut < 0.90:
            avis = "Yee reste sous 90 % de la référence soutenue."
        else:
            avis = "Écart variable ou dépassement du domaine de la référence."
        texte.append(f"{threads} threads : Yee/référence = {bas:.2f} à {haut:.2f}. {avis}")
    return texte


def mesurer_charges(dossier, cpus, equipes, pcm, repos_avant, lignes):
    configurations = [(charge, n) for n in equipes for charge in ("triade", "yee")]
    pas, courts = {}, {}
    for charge, n in configurations:
        essai_court = essai(charge, cpus[:n], 12, dossier, "calibration")
        duree = 7.0 if pcm else 1.0
        pas[charge, n] = max(12, math.ceil(12 * duree / essai_court["secondes"]))
        courts[charge, n] = max(12, math.ceil(18 / essai_court["secondes"]))
    for rep in range(3):
        ordre = configurations[rep:] + configurations[:rep]
        for charge, n in ordre:
            label = f"{charge}-t{n}-r{rep+1}"
            r = essai(charge, cpus[:n], pas[charge, n], dossier, label, pcm, verifier_placement=bool(pcm))
            r["repetition"] = rep + 1
            lignes.append(r)
    repos_apres = sonde_pcm(pcm, dossier, "repos-apres")[1] if pcm else None
    bilan = conclure(lignes, equipes, (repos_avant, repos_apres))
    return bilan, courts, repos_apres


def main():
    cpus = coeurs_physiques()
    equipes = sorted({max(1, len(cpus)//2), len(cpus)})
    BUILD.mkdir(exist_ok=True)
    archive = BUILD / f"diagnostic-dram-{datetime.now():%Y%m%d-%H%M%S-%f}.zip"
    with TemporaryDirectory(dir=BUILD) as tmp:
        dossier = Path(tmp)
        relever_machine(dossier)
        instantane(dossier, "avant")
        pcm, repos_avant = detecter_pcm(dossier)
        print(f"CPU logiques sélectionnés : {cpus}. " +
              ("Sonde DF disponible." if pcm else "Débits applicatifs seuls, voir uprof.txt."), flush=True)
        lignes = []
        bilan = []
        try:
            bilan, courts, _ = mesurer_charges(dossier, cpus, equipes, pcm, repos_avant, lignes)
            if len(cpus) >= 2:
                n = len(cpus)//2
                bilan.append(concurrence(dossier, cpus, courts["yee", n], courts["triade", n]))
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            bilan.append(f"Collecte partielle : {exc}")
        if lignes:
            with (dossier / "essais.csv").open("w", newline="") as fichier:
                tableau = csv.DictWriter(fichier, fieldnames=lignes[0])
                tableau.writeheader()
                tableau.writerows(lignes)
        instantane(dossier, "apres")
        (dossier / "bilan.txt").write_text("\n".join(bilan) + "\n")
        with ZipFile(archive, "x", ZIP_DEFLATED) as z:
            for p in sorted(dossier.iterdir()):
                z.write(p, p.name)
    print("\n".join(bilan))
    print("Archive :", archive.relative_to(BUILD.parent))


if __name__ == "__main__":
    main()
