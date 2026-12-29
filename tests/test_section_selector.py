import unittest
from unittest.mock import Mock, patch

import app
from parashot import PARASHOT


class TextIndexTests(unittest.TestCase):
    def test_complex_index_builds_refs_from_primary_names_and_default_nodes(self):
        response = Mock()
        response.json.return_value = {
            "title": "Chizkuni",
            "schema": {"nodes": [
                {"sharedTitle": "Introduction", "depth": 1},
                {"key": "other", "titles": [{"lang": "en", "text": "Genesis", "primary": True}],
                 "depth": 3},
                {"titles": [{"lang": "en", "text": "Exodus", "primary": True}],
                 "nodes": [{"default": True, "depth": 3},
                           {"sharedTitle": "Introduction", "depth": 1}]},
            ]},
        }
        with patch.object(app.requests, "get", return_value=response):
            refs = app.load_text_refs("Chizkuni")
        self.assertEqual(refs, [
            "Chizkuni, Introduction", "Chizkuni, Genesis",
            "Chizkuni, Exodus", "Chizkuni, Exodus, Introduction",
        ])
        self.assertEqual(
            app.build_sefaria_url(refs[1], "1:1", "1:10"),
            "https://www.sefaria.org/Chizkuni%2C_Genesis.1.1-10",
        )

    def test_simple_index_uses_canonical_title(self):
        response = Mock()
        response.json.return_value = {"title": "Genesis", "schema": {"depth": 2}}
        with patch.object(app.requests, "get", return_value=response):
            self.assertEqual(app.load_text_refs("Bereishit"), ["Genesis"])

    def test_title_with_standalone_presentation_omits_parent(self):
        response = Mock()
        response.json.return_value = {"title": "Collection", "schema": {"nodes": [
            {"depth": 2, "titles": [
                {"lang": "en", "text": "Independent", "primary": True, "presentation": "alone"}
            ]}
        ]}}
        with patch.object(app.requests, "get", return_value=response):
            self.assertEqual(app.load_text_refs("Collection"), ["Independent"])

    def test_invalid_index_is_reported(self):
        response = Mock()
        with patch.object(app.requests, "get", return_value=response):
            response.json.return_value = {"error": "No book"}
            with self.assertRaisesRegex(ValueError, "No book"):
                app.load_text_refs("Unknown")
            response.json.return_value = {"title": "Book", "schema": {"nodes": [{"depth": 2}]}}
            with self.assertRaisesRegex(ValueError, "nincs angol neve"):
                app.load_text_refs("Book")


class SectionShapeTests(unittest.TestCase):
    def test_chapter_lengths_come_from_selected_version(self):
        response = Mock()
        response.json.return_value = {
            "sectionNames": ["Chapter", "Verse", "Comment"],
            "addressTypes": ["Perek", "Pasuk", "Integer"],
            "versions": [{"text": [[["comment"], []], [["comment"]]]}],
        }
        with patch.object(app.requests, "get", return_value=response) as get:
            shape = app.load_section_shape("Rashi on Genesis", "hebrew")
        self.assertEqual(shape["counts"], [2, 1])
        self.assertEqual(shape["names"], ["Chapter", "Verse"])
        self.assertEqual(get.call_args.kwargs["headers"], {"User-Agent": "tzurat-hadaf"})
        response.raise_for_status.assert_called_once()

    def test_missing_version_and_unsupported_schema_are_reported(self):
        response = Mock()
        with patch.object(app.requests, "get", return_value=response):
            response.json.return_value = {"versions": []}
            with self.assertRaisesRegex(ValueError, "nincs elérhető"):
                app.load_section_shape("Genesis", "hebrew")
            response.json.return_value = {
                "versions": [{"text": [[1]]}],
                "sectionNames": ["Volume", "Paragraph"],
                "addressTypes": ["Unsupported", "Integer"],
            }
            with self.assertRaisesRegex(ValueError, "nem áll rendelkezésre"):
                app.load_section_shape("Example", "hebrew")

    def test_range_order_and_bounds(self):
        shape = {"names": ["Chapter", "Verse"], "talmud": False, "counts": [31, 25]}
        app.validate_section_range("1:31", "2:1", shape)
        app.validate_section_range("1:5", "1", shape)
        with self.assertRaisesRegex(ValueError, "előtt"):
            app.validate_section_range("2:1", "1:31", shape)
        with self.assertRaisesRegex(ValueError, "nem szerepel"):
            app.validate_section_range("1:1", "2:26", shape)
        with self.assertRaisesRegex(ValueError, "kezdőpontot"):
            app.validate_section_range("", "1:1", shape)

    def test_talmud_addresses_and_range(self):
        shape = {"names": ["Daf", "Line"], "talmud": True, "counts": [0, 0, 14, 19]}
        self.assertEqual(app.section_label(2, True), "2a")
        self.assertEqual(app.section_label(3, True), "2b")
        app.validate_section_range("2a:14", "2b:1", shape)
        with self.assertRaisesRegex(ValueError, "előtt"):
            app.validate_section_range("2b:1", "2a:14", shape)


class SharedTorahRangeTests(unittest.TestCase):
    def setUp(self):
        self.shape = {"names": ["Chapter", "Verse"], "talmud": False, "counts": [31, 25]}
        self.sources = {
            "main": {"url": "https://www.sefaria.org/Genesis.1.1-5", "title": "Genesis"},
            "abudraham": {"url": "https://www.sefaria.org/Chizkuni%2C_Genesis.1.1-5",
                          "title": "Chizkuni", "section_ref": "Chizkuni, Genesis"},
            "extra_1": {"url": "https://www.sefaria.org/Rashi_on_Genesis.1.1-5",
                        "label": "Rashi"},
        }

    def test_all_sources_updated_across_chapters_without_mutating_original(self):
        updated = app.shared_torah_sources(self.sources, "1:30", "2:2", self.shape)
        self.assertEqual(updated["main"]["url"], "https://www.sefaria.org/Genesis.1.30-2.2")
        self.assertEqual(updated["abudraham"]["url"],
                         "https://www.sefaria.org/Chizkuni%2C_Genesis.1.30-2.2")
        self.assertEqual(updated["extra_1"]["url"],
                         "https://www.sefaria.org/Rashi_on_Genesis.1.30-2.2")
        self.assertEqual(updated["extra_1"]["section_ref"], "Rashi on Genesis")
        self.assertTrue(all(s["from"] == "1:30" and s["to"] == "2:2" for s in updated.values()))
        self.assertNotIn("from", self.sources["main"])

    def test_rejects_mismatched_book_and_invalid_ranges(self):
        self.sources["extra_1"]["url"] = "https://www.sefaria.org/Rashi_on_Exodus.1.1"
        with self.assertRaisesRegex(ValueError, "nem a\\(z\\) Genesis"):
            app.shared_torah_sources(self.sources, "1:1", "1:2", self.shape)
        self.assertNotIn("from", self.sources["main"])
        for start, end in [("", "1:2"), ("1:3", "1:2"), ("2:26", "2:26"), ("1", "1:2")]:
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                app.shared_torah_sources(self.sources, start, end, self.shape)

    def test_selecting_another_book_updates_all_source_references(self):
        self.sources["extra_1"]["title"] = "Rashi on Genesis"
        updated = app.shared_torah_sources(
            self.sources, "1:1", "1:2", self.shape, "Exodus",
        )
        self.assertEqual(updated["main"]["url"], "https://www.sefaria.org/Exodus.1.1-2")
        self.assertEqual(updated["main"]["title"], "Exodus")
        self.assertEqual(
            updated["abudraham"]["url"],
            "https://www.sefaria.org/Chizkuni%2C_Exodus.1.1-2",
        )
        self.assertEqual(updated["abudraham"]["section_ref"], "Chizkuni, Exodus")
        self.assertEqual(
            updated["extra_1"]["url"],
            "https://www.sefaria.org/Rashi_on_Exodus.1.1-2",
        )
        self.assertEqual(updated["extra_1"]["title"], "Rashi on Exodus")
        self.assertEqual(self.sources["main"]["url"], "https://www.sefaria.org/Genesis.1.1-5")

    def test_fetch_checks_all_sources_even_if_main_is_not_first(self):
        updated = app.shared_torah_sources(self.sources, "1:1", "1:2", self.shape)
        reordered = {"extra_1": updated["extra_1"], "main": updated["main"],
                     "abudraham": updated["abudraham"]}

        def response(source, cache):
            ref = app.source_ref(source)
            return {"book": ref, "primary_category": "Tanakh",
                    "sectionNames": ["Chapter", "Verse"],
                    "versions": [{"text": ["א"]}]}

        with patch.object(app, "fetch_data", side_effect=response), \
             patch.object(app, "fetch_verse_commentary",
                          side_effect=lambda source, main, cache: (response(source, cache), False)):
            previews, missing = app.fetch_shared_torah_sources(reordered)
        self.assertEqual(set(previews), set(updated))
        self.assertEqual(missing, [])
        with patch.object(app, "fetch_data", return_value=response(updated["main"], None)), \
             patch.object(app, "fetch_verse_commentary",
                          return_value=({"book": "Rashi on Exodus",
                                         "sectionNames": ["Chapter", "Verse"]}, False)):
            with self.assertRaisesRegex(ValueError, "nem a\\(z\\) Genesis"):
                app.fetch_shared_torah_sources(reordered)

    def test_weekly_portions_are_local_complete_and_usable_as_ranges(self):
        self.assertEqual(set(PARASHOT), app.TORAH_BOOKS)
        self.assertEqual(sum(map(len, PARASHOT.values())), 54)
        self.assertIn(("Vayeshev", "37:1", "40:23"), PARASHOT["Genesis"])
        self.assertIn(("Vayeilech", "31:1", "31:30"), PARASHOT["Deuteronomy"])
        shape = {"names": ["Chapter", "Verse"], "talmud": False, "counts": [176] * 50}
        for book, portions in PARASHOT.items():
            for name, start, end in portions:
                with self.subTest(book=book, name=name):
                    app.validate_section_range(start, end, shape)


if __name__ == "__main__":
    unittest.main()
