"""Empêcher une attribution DRAM sur un CSV ambigu ou une référence invalide."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from diagnostic_dram import conclure, lire_debits


class RapportsPcm(unittest.TestCase):
    def lire(self, texte):
        with TemporaryDirectory() as dossier:
            fichier = Path(dossier) / "cumulative.csv"
            fichier.write_text(texte)
            return lire_debits([fichier])

    def test_colonne_systeme_dans_rapport_transpose(self):
        """Retenir le total système et rejeter deux rapports concaténés."""
        csv = ("Metric,Package-0,System (Aggregated)\n"
               "Total Mem RdBw (GB/s),12,19\nTotal Mem WrBw (GB/s),5,7\n")
        self.assertEqual(self.lire(csv), (19, 7))
        self.assertIsNone(self.lire(csv + csv))

    def test_rapport_large(self):
        csv = "Total Mem WrBw (GB/s),Total Mem RdBw (GB/s)\n0,2.1\n"
        self.assertEqual(self.lire(csv), (2.1, 0))
        self.assertIsNone(self.lire(csv + "1,2\n"))

    def test_unites_portee_et_valeurs(self):
        base = "Metric,System\nTotal Mem RdBw (GB/s),23\nTotal Mem WrBw (GB/s),5\n"
        for csv in (base.replace("System", "Package-0"), base.replace("GB/s", "MB/s"),
                    base.replace(",23", ",nan"), base.replace(",5", ",-1"),
                    base + "Total Mem WrBw (GB/s),5\n"):
            with self.subTest(csv=csv):
                self.assertIsNone(self.lire(csv))

    def test_controles_de_la_reference(self):
        lignes = [dict(charge=charge, threads=n, debit_app=1, unite_app="test", fenetre_valide=1,
                       lecture_Go_s=20, ecriture_Go_s=10)
                  for n in (4, 8) for charge in ("triade", "yee") for _ in range(3)]
        repos = [(0.01, 0.02)] * 2
        self.assertIn("atteint le plateau", conclure(lignes, (4, 8), repos)[-1])
        self.assertIn("non chiffrable", conclure(lignes, (4, 8), (repos[0], None))[-1])
        self.assertIn("Trafic de fond", conclure(lignes, (4, 8), [(1.0, 0.5)] * 2)[-1])
        lignes[0]["ecriture_Go_s"] = 0
        self.assertIn("Référence non qualifiée", conclure(lignes, (4, 8), repos)[-1])
