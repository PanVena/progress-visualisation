import json
import os
import re
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main
from data_manager import DataManager, ValidationError, progress_totals, texture_totals
import update_index as sites
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "Тестова спілка"
        sites.create_project(self.root)

    def test_texture_totals(self):
        text = dict(name="Текст", total=100, translated=50, approved=20)
        textures = dict(name="Текстури", total=10, translated=4, approved=2, texture_weight=0)
        sections = [text, textures, dict(text, exclude_from_total=True)]
        self.assertEqual(progress_totals(sections, "слів"), (100, 50, 20, "слів"))
        textures["texture_weight"] = 5
        self.assertEqual(progress_totals(sections, "слів"), (100, 50, 20, "слів"))
        self.assertEqual(texture_totals(sections), (10, 4))
        for invalid in (-1, 1.5, True, "2"):
            with self.assertRaises(ValidationError):
                DataManager().validate_section(dict(textures, texture_weight=invalid))

    def test_blank_and_custom_header(self):
        site = sites.read_site(self.root)
        site.update(title='Світ <ігор>', theme='aurora', accent='#abcdef',
                    links=[dict(label='Чат & сайт', url='https://example.org/')])
        sites.write_json(self.root / "site.json", site)
        html, _ = sites.page_files(self.root)
        self.assertIn('Світ &lt;ігор&gt;', html)
        self.assertIn('Чат &amp; сайт', html)
        self.assertIn('--accent-translated:#abcdef', html)
        self.assertNotIn('Ліниві ШІ', html)
        self.assertNotIn('monobank', html)
        site["links"][0]["url"] = "javascript:void(0)"
        with self.assertRaises(ValueError):
            sites.validate_site(site)

    def test_protect_user_files(self):
        with self.assertRaises(ValueError):
            sites.create_project(self.root)
        output = sites.build(self.root)
        custom = output / "notes.txt"
        custom.write_text("keep")
        with self.assertRaises(ValueError):
            sites.build(self.root)
        self.assertEqual(custom.read_text(), "keep")
        with self.assertRaises(ValueError):
            sites.export_zip(self.root, output / "site.zip")

    def test_rebuild_omits_unused_images(self):
        site = sites.read_site(self.root)
        site["logo"] = sites.import_image(self.root, sites.APP / "icons/logos/infinite.png", "logos")
        sites.write_json(self.root / "site.json", site)
        output = sites.build(self.root)
        logo = output / site["logo"]
        self.assertTrue(logo.is_file())
        site["logo"] = ""
        sites.write_json(self.root / "site.json", site)
        sites.build(self.root)
        self.assertFalse(logo.exists())

    @patch.object(QMessageBox, "warning", side_effect=AssertionError)
    @patch.object(QMessageBox, "information")
    @patch.object(QMessageBox, "exec", return_value=0)
    def test_edit_switch_reopen_and_export(self, *_):
        window = main.MainWindow()
        self.addCleanup(window.deleteLater)
        site = window.site
        window.site_btn.click()
        site.open_project(self.root)
        self.assertEqual(window.editor.project_list.count(), 0)
        site.team.setText("Моя спілка")
        site.add_link("Чат", "https://example.org")
        self.assertTrue(site.run("save", quiet=True))
        window.edit_btn.click()
        editor = window.editor
        editor.add_project()
        editor.game_name_input.setText("Гра </script>")
        with patch.object(QFileDialog, "getOpenFileName", side_effect=[
            (str(sites.APP / "icons/logos/infinite.png"), ""),
            (str(sites.APP / "icons/headers/infinite.jpg"), ""),
        ]):
            editor.pick_icon()
            editor.pick_header()
        editor.add_textures()
        table = editor.sections_table
        table.cellWidget(1, 1).setValue(12)
        counter = table.cellWidget(1, 6)
        self.assertEqual(counter.value(), 0)
        counter.mode.setCurrentIndex(1)
        counter.weight.setValue(5)
        editor.save_project()
        window.released_btn.click()
        releases = window.released_editor
        releases.add_new_project()
        releases.title_input.setText("Реліз")
        self.assertFalse(releases.has_voiceover.isChecked())
        self.assertFalse(releases.has_textures.isChecked())
        releases.has_textures.setChecked(True)
        releases.has_voiceover.setChecked(True)
        releases.save_current()
        window.site_btn.click()
        site.open_project(sites.APP)
        self.assertEqual(window.editor.data_manager.root, sites.APP)
        site.open_project(self.root)
        self.assertEqual(site.team.text(), "Моя спілка")
        self.assertEqual(window.editor.project_list.count(), 1)
        self.assertEqual(releases.project_list.count(), 1)
        releases.project_list.setCurrentRow(0)
        self.assertTrue(releases.has_voiceover.isChecked())
        self.assertTrue(releases.has_textures.isChecked())
        destination = self.root / "site.zip"
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(destination), "")):
            self.assertTrue(site.run("zip", quiet=True))
        with ZipFile(destination) as archive:
            self.assertIsNone(archive.testzip())
            self.assertNotIn("data.json", archive.namelist())
            self.assertIn(".nojekyll", archive.namelist())
            html = archive.read("index.html").decode()
            self.assertNotIn("Гра </script>", html)
            data = json.loads(re.search(r"const EMBEDDED_DATA = (.*?);\s*/\* DATA_END", html, re.S)[1])
            self.assertEqual(data, json.loads((self.root / "data.json").read_text(encoding="utf-8")))
            self.assertEqual(data[0]["sections"][1]["texture_weight"], 5)
            self.assertEqual(data[0]["sections"][1]["total"], 12)
            self.assertNotIn("texture_count", data[1])
            self.assertTrue(data[1]["has_textures"])
            self.assertNotEqual(data[0]["icon"], data[0]["header"])
            for key in ("icon", "header"):
                self.assertIn(Path(data[0][key]).as_posix(), archive.namelist())
