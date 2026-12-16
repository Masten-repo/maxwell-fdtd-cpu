"""Créer les figures de validation et de débit CPU pour la fiche."""
import csv
from itertools import product
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

plt.rcParams.update({"font.size": 9, "font.family": "DejaVu Sans", "svg.fonttype": "path"})
ink, blue, teal, orange = "#172e46", "#356379", "#166b69", "#b84c25"
fig, (box, field) = plt.subplots(1, 2, figsize=(7, 2.05), gridspec_kw={"width_ratios": [1, 1]})
fig.subplots_adjust(left=0.025, right=0.97, bottom=0.23, top=0.90, wspace=0.40)
x = np.array([1.92, 0])
y = np.array([0, 0.96])
z = np.array([0.94, 0.81])
basis = (x, y, z)
def vertex(bits):
    return sum(bit * v for bit, v in zip(bits, basis))
for bits in product((0, 1), repeat=3):
    p = vertex(bits)
    for axis in range(3):
        if bits[axis]:
            continue
        q = p + basis[axis]
        hidden = bits == (0, 0, 1) or (bits == (0, 0, 0) and axis == 2)
        box.plot(*np.stack([p, q]).T, color=blue, linestyle="--" if hidden else "-", lw=1)
p = 0.5 * (x + y + z)
box.scatter(*p, s=32, color=orange, zorder=4)
box.annotate("sonde", p, xytext=(9, 8), textcoords="offset points", color=orange)
box.text(0.96, -0.22, "x · 30 mm", ha="center", color=ink)
box.text(-0.09, 0.48, "y · 15 mm", ha="right", va="center", rotation=90, color=ink)
box.text(2.49, 0.23, "z · 40 mm", ha="center", color=ink, rotation=40)
box.set(xlim=(-0.41, 3.18), ylim=(-0.32, 1.9), aspect="equal")
box.set_axis_off()

xs, zs = np.linspace(0, 30, 151), np.linspace(0, 40, 201)
amplitude = np.sin(np.pi * xs[:, None] / 30) * np.sin(np.pi * zs[None, :] / 40)
colors = LinearSegmentedColormap.from_list("champ", ["#edf4f4", "#8ac6c1", "#348e8b", "#114a56"])
field.imshow(amplitude, origin="lower", extent=[0, 40, 0, 30], cmap=colors, vmin=0, vmax=1)
field.contour(zs, xs, amplitude, levels=[0.25, 0.5, 0.75], colors="white", linewidths=0.6)
field.scatter([20], [15], color=orange, edgecolors="white", linewidths=1.1, s=35)
field.set(xlabel="z (mm)", ylabel="x (mm)", xticks=[0, 20, 40], yticks=[0, 15, 30])
field.tick_params(labelsize=8, colors=ink, length=2)
for spine in field.spines.values():
    spine.set_color(blue)
fig.savefig(Path(__file__).with_name("cavite.svg"), format="svg", bbox_inches="tight", pad_inches=0.075)

# Signal issu du calcul, sur trois périodes environ.
t, ey = np.loadtxt(Path(__file__).resolve().parent.parent / "resultats/sonde_48.csv",
                   delimiter=",", skiprows=1, unpack=True)
visible = t <= 5e-10
fig, ax = plt.subplots(figsize=(6.6, 1.23))
fig.subplots_adjust(left=0.13, right=0.98, bottom=0.37, top=0.97)
ax.axhline(0, color="#b4c9c7", lw=0.8)
ax.plot(t[visible] * 1e12, ey[visible], color=teal, lw=1.4)
ax.set(xlim=(0, 500), ylim=(-1.12, 1.12), xticks=[0, 100, 200, 300, 400, 500],
       yticks=[-1, 0, 1], xlabel="Temps (ps)", ylabel="Eᵧ (V/m)")
ax.spines[["top", "right"]].set_visible(False)
for side in ["left", "bottom"]:
    ax.spines[side].set_color(blue)
ax.tick_params(labelsize=8, colors=ink, length=2)
fig.savefig(Path(__file__).with_name("sonde.svg"), format="svg", bbox_inches="tight", pad_inches=0.04)

# Coupe du mode TM111 à x=a/2. Ez change de signe au milieu selon z.
ys = np.linspace(0, 15, 121)
ez = np.sin(np.pi * ys[:, None] / 15) * np.cos(np.pi * zs[None, :] / 40)
divergent = LinearSegmentedColormap.from_list("signe", ["#934226", "#f7f8f4", "#166b69"])
fig, ax = plt.subplots(figsize=(5.25, 2.40))
fig.subplots_adjust(left=0.10, right=0.94, bottom=0.23, top=0.94)
champ = ax.imshow(ez, origin="lower", extent=[0, 40, 0, 15], cmap=divergent, vmin=-1, vmax=1)
ax.axvline(20, ls="--", lw=0.9, color=ink)
ax.plot(10, 7.5, "o", ms=5.8, color="#ffe1a6", markeredgecolor=ink, markeredgewidth=0.9)
ax.annotate("sonde", xy=(10, 7.5), xytext=(2.4, 4.0), arrowprops=dict(arrowstyle="-", color=ink),
            color=ink, bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none"))
ax.set(xlabel="z (mm)", ylabel="y (mm)", xticks=[0, 10, 20, 30, 40], yticks=[0, 7.5, 15])
ax.tick_params(labelsize=8, colors=ink, length=2)
bar = fig.colorbar(champ, ax=ax, shrink=0.80, pad=0.04, ticks=[-1, 0, 1])
bar.set_label("E$_z$ / E$_0$")
fig.savefig(Path(__file__).with_name("tm111.svg"), format="svg", bbox_inches="tight", pad_inches=0.04)

# Débit médian du solveur TM111 sur le Ryzen 7 7735HS.
donnees = Path(__file__).resolve().parent.parent / "resultats"
source_cpu = donnees / "annexes/ryzen7735hs-medianes.csv"
mesures = np.genfromtxt(source_cpu, delimiter=",", names=True, dtype=None, encoding="utf-8")
fig, ax = plt.subplots(figsize=(6.2, 2.42))
for nx, color, decalage in [(48, teal, -0.17), (144, orange, 0.17)]:
    serie = np.sort(mesures[mesures["nx"] == nx], order="threads")
    x = np.arange(serie.size)
    etiquette = f"{nx} × {serie['ny'][0]} × {serie['nz'][0]}"
    barres = ax.bar(x + decalage, serie["gcellules_s"], width=0.31, color=color, label=etiquette)
    valeurs = [f"{v:.4f}".replace(".", ",") for v in serie["gcellules_s"]]
    ax.bar_label(barres, labels=valeurs, fontsize=8, color=ink, padding=3)
ax.set_xticks(x, [str(n) for n in serie["threads"]])
ax.set(xlabel="Threads OpenMP", ylabel="Débit (Gcellules/s)", ylim=(0, 0.56))
ax.set_yticks([0, 0.2, 0.4], ["0", "0,2", "0,4"])
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", color="#dbe4e4", lw=0.6)
ax.set_axisbelow(True)
ax.tick_params(labelsize=8, colors=ink)
ax.legend(loc="upper left", frameon=False, ncol=2, fontsize=8)
fig.tight_layout()
fig.savefig(Path(__file__).with_name("debit-ryzen.svg"), format="svg", bbox_inches="tight", pad_inches=0.045)

# Remplissages à la demande depuis la DRAM ou les E/S locales, sur trois répétitions.
source_remplissages = source_cpu.with_name("ryzen7735hs-remplissages.csv")
profils = np.genfromtxt(source_remplissages, delimiter=",", names=True, dtype=None, encoding="utf-8")
fig, ax = plt.subplots(figsize=(6.1, 2.85))
for nx, couleur, forme, decalage in [(48, teal, "o", -0.07), (144, orange, "s", 0.07)]:
    serie = profils[profils["nx"] == nx]
    equipes = np.unique(serie["threads"])
    bornes, medianes = [], []
    for equipe in equipes:
        essais = serie[serie["threads"] == equipe]
        mises_a_jour = essais["nx"] * essais["ny"] * essais["nz"] * essais["pas"]
        taux = 1000.0 * essais["mem_io_local_u"] / mises_a_jour
        centre = np.median(taux)
        medianes.append(centre)
        bornes.append((centre - taux.min(), taux.max() - centre))
    ax.errorbar(np.arange(len(equipes)) + decalage, medianes, yerr=np.asarray(bornes).T,
                fmt=forme, color=couleur, ms=5, capsize=4, lw=1.1,
                label=f"{nx} × {serie['ny'][0]} × {serie['nz'][0]}")
ax.set_yscale("log")
ax.set_xticks(np.arange(len(equipes)), [str(n) for n in equipes])
ax.set_yticks([0.0001, 0.001, 0.01, 0.1, 1, 10], ["0,0001", "0,001", "0,01", "0,1", "1", "10"])
ax.set(xlim=(-0.4, 2.4), ylim=(0.00012, 21), xlabel="Threads OpenMP",
       ylabel="Remplissages pour 1 000\nmises à jour de cellule")
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", color="#dbe4e4", lw=0.6)
ax.set_axisbelow(True)
ax.tick_params(labelsize=8, colors=ink)
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig(Path(__file__).with_name("remplissages-ryzen.svg"), format="svg", bbox_inches="tight", pad_inches=0.045)

# La position horizontale de chaque point indique son bloc dans la campagne.
def tracer_placement(essais, colonne_debit, fichier, limites, graduations):
    fig, ax = plt.subplots(figsize=(6.3, 2.45))
    for equipe in range(1, 9):
        points = [r for r in essais if int(r["threads"]) == equipe]
        valeurs = [float(r[colonne_debit]) for r in points]
        positions = [equipe + 0.045 * (int(r["bloc"]) - 4.5) for r in points]
        ax.scatter(positions, valeurs, s=12, color=blue, alpha=0.72, zorder=2,
                   label="Essai individuel" if equipe == 1 else None)
        ax.hlines(np.median(valeurs), equipe-0.27, equipe+0.27, linewidth=2, color=orange, zorder=3,
                  label="Médiane" if equipe == 1 else None)
    ax.set(xlabel="Cœurs physiques", ylabel="Débit (Gcellules/s)", xticks=range(1, 9),
           xlim=(0.5, 8.5), ylim=limites)
    ax.set_yticks(graduations, [f"{v:.2f}".replace(".", ",") for v in graduations])
    ax.grid(axis="y", color="#dce6e6", linewidth=0.65)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="lower right", frameon=False, ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(Path(__file__).with_name(fichier), format="svg", bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)


with source_cpu.with_name("ryzen7735hs-placement.csv").open(newline="") as entree:
    tracer_placement(list(csv.DictReader(entree)), "debit_app", "placement-ryzen.svg",
                     (0.13, 0.21), np.arange(0.13, 0.211, 0.02))

with (donnees / "ryzen7735hs-localite.csv").open(newline="") as entree:
    nouveaux = [r for r in csv.DictReader(entree) if r["serie"] == "placement"]
    tracer_placement(nouveaux, "Gcellules_s", "placement-lignes-ryzen.svg",
                     (0.145, 0.27), [0.15, 0.18, 0.21, 0.24, 0.27])

# Latence des chargements classés RAM dans chaque boucle, trois blocs IBS.
with source_cpu.with_name("ryzen7735hs-ibs-latences.csv").open(newline="") as entree:
    latences = list(csv.DictReader(entree))
champs = ["Ex", "Ey", "Ez", "Hx", "Hy", "Hz"]
fig, ax = plt.subplots(figsize=(6.3, 2.45))
for voisin, libelle, couleur, marqueur, decalage in (
    ("seul", "Yee seul", blue, "o", -0.19),
    ("cache", "Petite triade", teal, "s", 0),
    ("dram", "Grande triade", orange, "D", 0.19),
):
    for i, champ in enumerate(champs):
        mesures = [float(r["mediane_cycles"]) for r in latences
                   if r["champ"] == champ and r["voisin"] == voisin]
        centre = np.median(mesures)
        ax.errorbar(centre, i + decalage, xerr=[[centre - min(mesures)], [max(mesures) - centre]],
                    color=couleur, marker=marqueur, ms=3.5, capsize=2, lw=1.1,
                    label=libelle if i == 0 else None)
ax.set(yticks=range(len(champs)), yticklabels=champs, xlabel="Latence du chargement (cycles)")
ax.invert_yaxis()
ax.grid(axis="x", color="#dce6e6", lw=0.65)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1), frameon=False, ncol=3, fontsize=8)
fig.tight_layout()
fig.savefig(Path(__file__).with_name("ibs-ryzen.svg"), format="svg", bbox_inches="tight", pad_inches=0.05)

# Modèle empirique sur le placement du solveur. Chaque point vient d'un seul essai.
with (donnees / "ryzen7735hs-roofline.csv").open(newline="") as entree:
    blocs = list(csv.DictReader(entree))

def valeurs_toit(cas, colonne):
    return [float(r[colonne]) for r in blocs if r["cas"] == cas]

calcul = np.median(valeurs_toit("fma", "GFLOP_s"))
bande = max(np.median(valeurs_toit(cas, "Go_s_DF")) for cas in ("lecture", "ecriture", "mixte"))
mixte = np.median(valeurs_toit("mixte", "Go_s_DF"))
fig, axes = plt.subplots(1, 2, figsize=(7.1, 2.7), gridspec_kw={"width_ratios": [1.12, 1]})
for ax, zoom in zip(axes, [False, True]):
    x = np.geomspace(0.115, 0.194, 80) if zoom else np.geomspace(0.08, 32, 300)
    ax.plot(x, np.minimum(bande*x, calcul), color=ink, lw=1.5, label="Toit empirique")
    ax.plot(x, np.minimum(mixte*x, calcul), color=teal, lw=1, ls="--", label="Flux mixte")
    for cas, label, marque, couleur in [("ancien","Six parcours","o",blue),("lignes","Par lignes","^",orange)]:
        ax.scatter(valeurs_toit(cas, "intensite"), valeurs_toit(cas, "GFLOP_s"), s=17,
                   marker=marque, color=couleur, alpha=0.8, zorder=3, label=label)
    ax.spines[["top","right"]].set_visible(False)
    ax.grid(which="major",color="#dce6e6",lw=0.6)
    ax.set_xlabel("Intensité (FLOP/octet DRAM)")
    ax.set_xlim(x[0],x[-1])
    if zoom:
        ax.set(ylim=(4.8,10.6), title="Détail des mesures")
        ax.set_xticks([.12,.14,.16,.18], ["0,12","0,14","0,16","0,18"])
        ax.legend(loc="upper left", frameon=False, fontsize=7, ncol=1)
    else:
        ax.set(xscale="log",yscale="log",ylim=(3,400),ylabel="Performance FP64 (GFLOP/s)",title="Roofline à quatre cœurs")
        ax.set_xticks([.1,1,10],["0,1","1","10"])
        ax.set_yticks([5,10,50,100,275],["5","10","50","100","275"])
        ax.text(9,220,f"{calcul:.0f} GFLOP/s",color=ink,fontsize=7)
fig.tight_layout()
fig.savefig(Path(__file__).with_name("roofline-ryzen.svg"),format="svg",bbox_inches="tight",pad_inches=0.055)
plt.close(fig)

with (donnees / "ryzen7735hs-hotspots.csv").open(newline="") as entree:
    profils = list(csv.DictReader(entree))
fig, ax = plt.subplots(figsize=(6.3, 1.9))
composantes = ["Ex", "Hz", "Ey", "Hy", "Hx", "Ez"]
for i, champ in enumerate(composantes):
    parts = [100*float(r["part"]) for r in profils if r["groupe"] == champ]
    couleur = teal if champ.startswith("E") else blue
    ax.barh(i, np.median(parts), color=couleur, height=0.55)
    ax.plot([min(parts), max(parts)], [i, i], color=ink, marker="|", ms=5, lw=1.1)
ax.set_yticks(range(len(composantes)), composantes)
ax.invert_yaxis()
ax.set(xlim=(0,21), xticks=[0,5,10,15,20], xlabel="Échantillons de cycles utilisateur (%)")
ax.spines[["top","right"]].set_visible(False)
ax.grid(axis="x",color="#dce6e6",lw=0.65)
ax.set_axisbelow(True)
fig.tight_layout()
fig.savefig(Path(__file__).with_name("hotspots-ryzen.svg"),format="svg",bbox_inches="tight",pad_inches=0.055)
plt.close(fig)


def couverture():
    """Surface analytique Ey/E0 du mode TE101 à t=0, projetée sur le plan de la page."""
    from matplotlib.collections import PolyCollection

    # L'axe horizontal long correspond à z et la profondeur à x.
    x, z = np.meshgrid(np.linspace(0, 1, 37), np.linspace(0, 1, 65), indexing="ij")
    e = np.sin(np.pi * x) * np.sin(np.pi * z)
    u, v = 4 * z + 1.65 * x, 0.60 * z - 1.16 * x
    points = np.stack((u, v + 1.96 * e), axis=-1)
    fig, ax = plt.subplots(figsize=(7, 3.34))
    ax.set_aspect("equal")
    ax.axis("off")
    for a, b in ((u, v), (u.T, v.T)):
        ax.plot(a[:, ::4], b[:, ::4], color="#aed5d4", lw=0.36)
    couleurs = LinearSegmentedColormap.from_list(
        "champ", ["#ecf9f8", "#9bded6", "#21aaa6", "#08778b", "#123554"])
    faces, niveaux = [], []
    for i in range(len(x) - 1):
        for j in reversed(range(x.shape[1] - 1)):
            faces.append(points[[i, i, i+1, i+1], [j, j+1, j+1, j]])
            niveaux.append(e[i:i+2, j:j+2].mean())
    ax.add_collection(PolyCollection(faces, facecolors=couleurs(niveaux),
                                    edgecolors="#ffffff", linewidths=0.35, zorder=3))
    for a in (points, points.swapaxes(0, 1)):
        for edge in (a[0], a[-1]):
            ax.plot(*edge.T, color="#257d84", lw=0.55, zorder=4)
    ax.margins(0.01)
    fig.savefig(Path(__file__).with_name("mode-te101.svg"), format="svg",
                bbox_inches="tight", pad_inches=0.01, metadata={"Date": None})
    plt.close(fig)


couverture()
