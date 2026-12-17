# Hauptbild-Werkzeug (README-Regel Abschnitt 8, Animation): Die Schleife ist für jede auslosbare Kombination von Effekten
# 6–8 s lang (seit 0.93 – vorher konnten lange Effekte mit Teilchen 8,1 s ergeben). Nur Standardbibliothek.
import itertools, os, sys, unittest

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASIS, "werkzeug"))
import hauptbild as H  # noqa: E402


class Zeitplan(unittest.TestCase):
    def test_jede_kombination_6_bis_8_sekunden(self):
        A = H._animationen()
        je_art = {t: [dict(e, id=k) for k, e in A.EFFEKTE.items() if e["typ"] == t] for t in H.ANIM_TYPEN}
        for t in H.ANIM_TYPEN:
            self.assertTrue(je_art[t], t)
        for wahl in itertools.product(*(je_art[t] for t in H.ANIM_TYPEN)):
            effekte = dict(zip(H.ANIM_TYPEN, wahl))
            abschnitte, laenge, standbild = H.zeitplan(effekte)
            name = ",".join(e["id"] for e in wahl)
            self.assertTrue(H.ANIM_DAUER_MS[0] <= laenge <= H.ANIM_DAUER_MS[1], f"{name}: {laenge} ms")
            self.assertEqual(laenge, sum(d for _, d, _ in abschnitte), name)
            self.assertTrue(all(d >= 400 for _, d, _ in abschnitte), name)
            beginn, dauer, phase = abschnitte[4]
            self.assertEqual(phase, "da")
            self.assertTrue(beginn <= standbild < beginn + dauer, name)


if __name__ == "__main__":
    unittest.main()
