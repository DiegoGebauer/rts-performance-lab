"""Revisión previa al push con texto sintético; los identificadores se componen para no publicarlos."""

import unittest

from scripts.prepush_check import added_lines, reasons

STEAM_ID = "7656119" + "0" * 10
USER_PATH = "C:" + "\\Users\\alguien\\archivo"
EMAIL = "alguien" + "@" + "ejemplo.com"


class PrepushCheckTests(unittest.TestCase):
    def test_identifiers_are_flagged_in_any_file(self):
        for line, reason in ((STEAM_ID, "SteamID"), (USER_PATH, "ruta de usuario"), (EMAIL, "correo")):
            with self.subTest(reason=reason):
                self.assertEqual(reasons("src/modulo.py", line), [reason])
        self.assertEqual(reasons("docs/a.md", "9+alguien" + "@users.noreply.github.com"), [])

    def test_figures_about_private_data_are_flagged_in_prose_comments_and_messages(self):
        line = "En 12 partidas propias el error fue bajo"
        flagged = ["posible cifra derivada de datos privados"]
        for path, text in (("docs/a.md", line), ("", line), ("src/a.py", "# " + line)):
            with self.subTest(path=path):
                self.assertEqual(reasons(path, text), flagged)
        for text in ("Jugadores de 12" + "00 de ELO", "Con 4" + "6 partidas se midió", "Retraso: mediana 5 s"):
            self.assertEqual(reasons("docs/a.md", text), flagged)
        # Sin cifra, o solo con build, versión o fecha, no es un resultado.
        for text in ("Evaluación local con partidas propias", "Grabación propia 68.9, build 188329, 2026-01-02",
                     "91. Cifras de grabaciones propias: no se publican"):
            self.assertEqual(reasons("docs/a.md", text), [])

    def test_private_terms_are_flagged_without_prose_rules(self):
        self.assertEqual(reasons("web/x.json", "id abcdef0123456789", ["abcdef0123456789"]), ["término privado"])

    def test_only_added_lines_and_new_binaries_are_read(self):
        diff = "\n".join([
            "diff --git a/docs/a.md b/docs/a.md", "--- a/docs/a.md", "+++ b/docs/a.md",
            "@@ -3 +3,2 @@", "-antes", "+después", "++++ sigue siendo contenido",
            "diff --git a/x.png b/x.png", "Binary files /dev/null and b/x.png differ",
        ])
        self.assertEqual(list(added_lines(diff)),
                         [("docs/a.md", 3, "después"), ("docs/a.md", 4, "+++ sigue siendo contenido"),
                          ("x.png", 0, None)])


if __name__ == "__main__":
    unittest.main()
