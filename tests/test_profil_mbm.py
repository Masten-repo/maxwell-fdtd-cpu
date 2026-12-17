"""Contrôler la portée, les bornes temporelles et la qualification des mesures MBM."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from profil_mbm import configuration, echantillon, qualifier, reponse_sonde


class ProfilMbm(unittest.TestCase):
    def test_compteur_et_portee(self):
        with TemporaryDirectory() as tmp:
            racine = Path(tmp)
            info = racine / "info/L3_MON"
            info.mkdir(parents=True)
            (info / "mon_features").write_text("mbm_total_bytes\n")
            (racine / "mon_groups").mkdir()
            compteur = racine / "mon_data/mon_L3_00/mbm_total_bytes"
            compteur.parent.mkdir(parents=True)
            compteur.write_text("0")
            self.assertEqual(configuration(racine), (compteur, "filtre non exposé"))
            with patch("profil_mbm.lire_compteur", side_effect=[(20, 10, 12), (50, 20, 22)]):
                r = echantillon(compteur, duree=0)
            self.assertEqual((r["mbm_min_Go_s"], r["mbm_Go_s"], r["mbm_max_Go_s"]), (2.5, 3, 3.75))
            compteur.write_text("Unavailable")
            with self.assertRaisesRegex(ValueError, "indisponible"):
                echantillon(compteur, duree=0)
            (racine / "mon_groups/autre").mkdir()
            with self.assertRaisesRegex(ValueError, "supplémentaires"):
                configuration(racine)

    def test_disponibilite_par_compteur_dans_la_boucle(self):
        """Seules les lectures entièrement comprises dans la triade comptent."""
        def point(nom, t, valeur, phase="triade"):
            return dict(compteur=nom, phase=phase, debut_ns=t, fin_ns=t+1, lecture=valeur)

        total, local = "mbm_total_bytes", "mbm_local_bytes"
        lignes = [point(total, 5, "12", "repos-avant"), point(total, 10, "Unavailable"),
                  point(total, 15, "Unavailable"), point(local, 10, "10"), point(local, 15, "18"),
                  point(local, 20, "Unavailable")]
        self.assertFalse(reponse_sonde(lignes, total, 10e-9, 20e-9)[0])
        ok, message = reponse_sonde(lignes, local, 10e-9, 20e-9)
        self.assertTrue(ok)
        self.assertIn("8 octets", message)
        for valeur in ("10", "9", "Unavailable"):
            lignes[4]["lecture"] = valeur
            self.assertFalse(reponse_sonde(lignes, local, 10e-9, 20e-9)[0])

    def test_qualification(self):
        essais = [dict(charge=c, threads=n, fenetre_valide=1, mbm_Go_s=30, mbm_min_Go_s=29.9)
                  for n in (3, 4, 8) for c in ("yee", "triade") for _ in range(3)]
        repos = [dict(charge="repos", mbm_max_Go_s=0.1) for _ in range(2)]
        lignes = essais + repos
        self.assertEqual(len(qualifier(lignes)), 6)
        essais[0]["fenetre_valide"] = 0
        with self.assertRaisesRegex(ValueError, "fenêtre"):
            qualifier(lignes)
        essais[0]["fenetre_valide"] = 1
        repos[0]["mbm_max_Go_s"] = 1.5
        with self.assertRaisesRegex(ValueError, "repos trop élevé"):
            qualifier(lignes)
