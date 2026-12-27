"""Futtatás: python -m unittest test_izles"""
import unittest

import izles


def fb(d, lang="", cat="", tp=(), t="2026-12-22", **kw):
    return {"d": d, "l": lang, "k": cat, "tp": list(tp), "t": t, **kw}


def item(full, score=50, match=80, lang="Kotlin", cat="Android", topics=(), **kw):
    return {"full": full, "url": "https://github.com/" + full, "score": score, "lang": lang,
            "topics": list(topics), "ai": {"egyezes": match, "kategoria": cat}, **kw}


class Izles(unittest.TestCase):
    def test_egy_dontes_meg_nem_szamit(self):
        self.assertEqual(izles.taste_profile({"a/a": fb("dev", "Kotlin")}), {})

    def test_kedvelt_es_elutasitott(self):
        p = izles.taste_profile({"a/a": fb("dev", "Kotlin"), "b/b": fb("dev", "Kotlin"),
                                 "c/c": fb("no", "Rust"), "d/d": fb("no", "Rust")})
        up, why = izles.taste(item("x/x", cat=""), p)
        down, why2 = izles.taste(item("y/y", lang="Rust", cat=""), p)
        self.assertEqual(up, 15)
        self.assertEqual(down, -10)
        self.assertIn("választottál: kotlin", why)
        self.assertIn("elutasítottál: rust", why2)
        self.assertEqual(izles.taste(item("z/z", lang="Go", cat=""), p), (0.0, ""))

    def test_regi_dontes_tema_nelkul_is_jo(self):
        self.assertEqual(izles.taste_profile({"a/a": {"d": "use"}, "b/b": None}), {})

    def test_top_kihagyja_a_gyenge_egyezest(self):
        items = [item("a/a", 90, 30), item("b/b", 80), item("c/c", 70, "95"), item("d/d", 60), item("e/e", 50, None)]
        izles.mark_top(items, 2, 60)
        self.assertEqual([i["full"] for i in items if i.get("top")], ["b/b", "c/c"])

    def test_top_ai_nelkul(self):
        items = [{"full": f"a/{i}", "score": i} for i in range(8)]
        izles.mark_top(items, 5, 60)
        self.assertEqual(sum(1 for i in items if i.get("top")), 5)

    def test_top_elorebb_az_ertekelt(self):
        items = [{"full": "n/n", "score": 99}, item("a/a", 70), item("b/b", 60)]
        izles.mark_top(items, 2, 60)
        self.assertEqual([i["full"] for i in items if i.get("top")], ["a/a", "b/b"])

    def test_heti(self):
        self.assertEqual(izles.week_of("2026-12-27"), ("2026-12-14", "2026-12-20"))
        self.assertEqual(izles.week_of("2026-12-28"), ("2026-12-21", "2026-12-27"))
        a = {"2026-12-13": [item("regi/x", 99)], "2026-12-15": [item("a/a", 50), item("b/b", 60)],
             "2026-12-16": [item("a/a", 55), item("c/c", 90)]}
        w = izles.weekly(a, {"a/a": fb("dev", t="2026-12-16"), "c/c": fb("no", t="2026-12-17")}, "2026-12-21")
        self.assertEqual([i["full"] for i in w["items"]], ["a/a", "b/b"])
        self.assertEqual(w["decisions"], {"dev": 1, "no": 1})

    def test_archivum_csak_top_es_ritkul(self):
        a = izles.archive_add({"2026-01-01": []}, [item("a/a", top=True), item("b/b")], "2026-12-27")
        self.assertEqual(list(a), ["2026-12-27"])
        self.assertEqual([i["full"] for i in a["2026-12-27"]], ["a/a"])

    def test_otletkartya_egyszer(self):
        sent, got = {}, []
        f = {"a/a": fb("dev", "Kotlin", n="A/a", c="Jó eszköz", s="Leírás"), "b/b": fb("use")}
        self.assertEqual(izles.send_cards(f, sent, "2026-12-27", lambda c: got.append(c) or True), 1)
        self.assertEqual(izles.send_cards(f, sent, "2026-12-28", lambda c: got.append(c) or True), 0)
        self.assertEqual(got[0]["column"], "otletek")
        self.assertIn("https://github.com/A/a", got[0]["description"])

    def test_sikertelen_kuldes_nem_jelolodik(self):
        sent = {}
        self.assertEqual(izles.send_cards({"a/a": fb("dev")}, sent, "2026-12-27", lambda c: False), 0)
        self.assertEqual(sent, {})


if __name__ == "__main__":
    unittest.main()
