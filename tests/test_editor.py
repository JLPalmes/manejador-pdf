# SPDX-License-Identifier: AGPL-3.0-only

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pypdf import PdfWriter
from PySide6.QtCore import QMimeData, QPoint, QPointF, QSettings, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from app import Source, Window


class EditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.window = Window()
        self.window.settings = QSettings(str(self.root / "settings.ini"), QSettings.Format.IniFormat)
        self.addCleanup(self.window.hide)
        self.window.show()

    def create_pdf(self, folder, count):
        path = self.root / folder / "documento.pdf"
        path.parent.mkdir()
        writer = PdfWriter()
        for _ in range(count):
            writer.add_blank_page(150, 200)
        writer.write(path)
        return path

    def test_drag_reorders_selection_and_clears_separator(self):
        self.window.show_source(Source(self.create_pdf("original", 4)))
        self.application.processEvents()
        grid = self.window.grid
        start = grid.item_rect(0).center()
        end = grid.item_rect(2).center() + QPoint(grid.gridSize().width() // 2, 0)
        grid.item(0).setSelected(True)
        grid.item(1).setSelected(True)
        QTest.mousePress(grid.viewport(), Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(grid.viewport(), end)
        self.assertEqual(grid.drag_separator, (3, False))
        QTest.mouseRelease(grid.viewport(), Qt.MouseButton.LeftButton, pos=end)
        self.assertEqual([page.index for page in self.window.pages], [2, 0, 1, 3])
        self.assertEqual(self.window.selected(), [1, 2])
        self.assertIsNone(grid.drag_separator)

    def test_file_drop_remembers_folder_for_next_picker(self):
        path = self.create_pdf("arrastrado", 2)
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path))])
        args = (Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier)
        enter = QDragEnterEvent(QPoint(32, 32), *args)
        drop = QDropEvent(QPointF(32, 32), *args)
        QApplication.sendEvent(self.window, enter)
        QApplication.sendEvent(self.window, drop)
        self.assertTrue(drop.isAccepted())
        self.assertEqual(self.window.original, path)
        self.assertFalse(self.window.drop_hint.isVisible())
        second_window = Window()
        second_window.settings = QSettings(
            str(self.root / "settings.ini"), QSettings.Format.IniFormat
        )
        with patch.object(QFileDialog, "getOpenFileName", return_value=("", "")) as dialog:
            second_window.open_pdf()
        self.assertEqual(Path(dialog.call_args.args[2]), path.parent)
