import os
import sys
from collections import deque
from dataclasses import dataclass, replace
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

from pypdf import PdfReader, PdfWriter
from PySide6.QtCore import QBuffer, QIODevice, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QDrag, QIcon, QKeySequence, QPixmap, QTransform
from PySide6.QtPdf import QPdfDocument, QPdfDocumentRenderOptions
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QFileDialog, QInputDialog, QLabel,
    QListView, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
    QToolBar, QVBoxLayout, QWidget,
)

VERSION = "0.1.0"
AUTHOR = "Juan Luis Palmés Martín"
THUMBNAIL = QSize(150, 182)


class Source:
    def __init__(self, path):
        self.path = Path(path).resolve()
        data = self.path.read_bytes()
        self.reader = PdfReader(BytesIO(data))
        if self.reader.is_encrypted:
            raise ValueError("Este PDF está cifrado. Abre una copia sin contraseña.")
        if not len(self.reader.pages):
            raise ValueError("Este PDF no contiene páginas.")
        self.buffer = QBuffer()
        self.buffer.setData(data)
        self.buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        self.preview = QPdfDocument()
        self.preview.load(self.buffer)
        if (self.preview.status() != QPdfDocument.Status.Ready
                or self.preview.pageCount() != len(self.reader.pages)):
            self.preview.close()
            raise ValueError("No se pudieron leer todas las páginas del PDF.")

    def pages(self):
        return tuple(Page(self, index) for index in range(len(self.reader.pages)))


@dataclass(frozen=True)
class Page:
    source: Source
    index: int
    rotation: int = 0

    def thumbnail(self, size):
        document = self.source.preview
        dimensions = document.pagePointSize(self.index).toSize()
        if self.rotation % 180:
            dimensions.transpose()
        dimensions.scale(size, Qt.AspectRatioMode.KeepAspectRatio)
        if self.rotation % 180:
            dimensions.transpose()
        options = QPdfDocumentRenderOptions()
        options.setRenderFlags(QPdfDocumentRenderOptions.RenderFlag.Annotations)
        image = document.render(self.index, dimensions, options)
        return QPixmap.fromImage(image).transformed(
            QTransform().rotate(self.rotation), Qt.TransformationMode.SmoothTransformation
        )


def export_pdf(pages, destination):
    writer = PdfWriter()
    for page in pages:
        output_page = writer.add_page(page.source.reader.pages[page.index])
        if page.rotation:
            output_page.rotate(page.rotation)
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="wb", suffix=".pdf.tmp", dir=destination.parent, delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            writer.write(temporary)
        os.replace(temporary_path, destination)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


class PageGrid(QListWidget):
    move_requested = Signal(int)

    def __init__(self):
        super().__init__()
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Snap)
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(True)
        self.setUniformItemSizes(True)
        self.setGridSize(QSize(184, 224))
        self.setIconSize(THUMBNAIL)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDropIndicatorShown(False)
        self.setAccessibleName("Páginas del documento")

    def startDrag(self, supported_actions):
        items = self.selectedItems()
        if not items:
            return
        drag = QDrag(self)
        drag.setMimeData(self.mimeData(items))
        drag.setPixmap(items[0].icon().pixmap(QSize(72, 90)))
        drag.exec(Qt.DropAction.MoveAction)

    def dropEvent(self, event):
        if event.source() is not self:
            event.ignore()
            return
        point = event.position().toPoint()
        destination = self.count()
        for index in range(self.count()):
            rect = self.visualItemRect(self.item(index))
            if point.y() < rect.top() or (
                point.y() <= rect.bottom() and point.x() < rect.center().x()
            ):
                destination = index
                break
        event.acceptProposedAction()
        self.move_requested.emit(destination)


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.pages = ()
        self.saved = ()
        self.history = []
        self.redo_history = []
        self.original = None
        self.last_saved_path = None
        self.grid = PageGrid()
        self.pending = deque()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.render_next)
        self.placeholder = QIcon(self.blank_thumbnail())
        self.resize(1100, 750)
        self.setMinimumSize(740, 450)
        toolbar = QToolBar("Edición", self)
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        menu = self.menuBar()
        file_menu = menu.addMenu("&Archivo")
        edit_menu = menu.addMenu("&Edición")
        help_menu = menu.addMenu("A&yuda")

        def action(parent, title, callback, shortcut=None, show=True):
            item = parent.addAction(title)
            item.triggered.connect(callback)
            if shortcut:
                item.setShortcut(shortcut)
            if show:
                toolbar.addAction(item)
            return item

        action(file_menu, "Abrir PDF…", self.open_pdf, QKeySequence.StandardKey.Open)
        self.insert = action(file_menu, "Insertar PDF…", self.insert_pdf)
        self.save = action(file_menu, "Guardar PDF…", self.save_pdf, QKeySequence.StandardKey.Save)
        action(file_menu, "Cerrar ventana", self.close, QKeySequence.StandardKey.Close, False)
        toolbar.addSeparator()
        self.move = action(edit_menu, "Mover a…", self.move_dialog)
        self.left = action(edit_menu, "Girar ↶", lambda: self.rotate(-90))
        self.right = action(edit_menu, "Girar ↷", lambda: self.rotate(90))
        self.left.setToolTip("Girar 90° a la izquierda")
        self.right.setToolTip("Girar 90° a la derecha")
        self.delete = action(edit_menu, "Eliminar", self.delete_selected, QKeySequence("Delete"))
        toolbar.addSeparator()
        self.undo = action(edit_menu, "Deshacer", self.undo_edit, QKeySequence.StandardKey.Undo)
        self.redo = action(edit_menu, "Rehacer", self.redo_edit, QKeySequence.StandardKey.Redo)
        self.select_all = action(
            edit_menu, "Seleccionar todo", self.grid.selectAll, QKeySequence.StandardKey.SelectAll, False
        )
        action(help_menu, "Acerca de", self.about, show=False)
        self.empty = QLabel("Abre un PDF para ver y organizar sus páginas.")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.addWidget(self.empty, 1)
        layout.addWidget(self.grid, 1)
        self.setCentralWidget(body)
        self.grid.itemSelectionChanged.connect(self.update_actions)
        self.grid.move_requested.connect(self.move_pages)
        self.grid.itemDoubleClicked.connect(self.show_page)
        self.refresh()

    @staticmethod
    def blank_thumbnail():
        pixmap = QPixmap(116, 154)
        pixmap.fill(Qt.GlobalColor.white)
        return pixmap

    def selected(self):
        return sorted(self.grid.row(item) for item in self.grid.selectedItems())

    def update_actions(self):
        count = len(self.pages)
        selected = len(self.grid.selectedItems())
        for action in (self.left, self.right, self.delete):
            action.setEnabled(bool(selected))
        self.move.setEnabled(0 < selected < count)
        self.insert.setEnabled(self.original is not None)
        self.save.setEnabled(bool(count))
        self.select_all.setEnabled(bool(count))
        self.undo.setEnabled(bool(self.history))
        self.redo.setEnabled(bool(self.redo_history))
        name = f"{self.original.name} · " if self.original else ""
        changed = " *" if self.pages != self.saved else ""
        self.setWindowTitle(f"{name}Manejador de PDF{changed}")
        if self.original:
            self.statusBar().showMessage(f"Páginas: {count}   ·   Seleccionadas: {selected}")
        else:
            self.statusBar().clearMessage()

    def refresh(self, selected=()):
        self.timer.stop()
        self.pending.clear()
        old_icons = {}
        self.grid.blockSignals(True)
        try:
            for index in range(self.grid.count()):
                item = self.grid.item(index)
                if item.icon().cacheKey() != self.placeholder.cacheKey():
                    old_icons[item.data(Qt.ItemDataRole.UserRole)] = item.icon()
            self.grid.clear()
            for index, page in enumerate(self.pages):
                icon = old_icons.get(page, self.placeholder)
                item = QListWidgetItem(icon, f"Página {index + 1}")
                item.setData(Qt.ItemDataRole.UserRole, page)
                item.setToolTip(f"{page.source.path.name} · Página original {page.index + 1}")
                self.grid.addItem(item)
                if page not in old_icons:
                    self.pending.append(item)
            if selected:
                self.grid.setCurrentRow(selected[0])
                for index in selected:
                    self.grid.item(index).setSelected(True)
                self.grid.scrollToItem(self.grid.item(selected[0]))
        finally:
            self.grid.blockSignals(False)
        self.empty.setText(
            "Inserta un PDF para volver a añadir páginas." if self.original
            else "Abre un PDF para ver y organizar sus páginas."
        )
        self.grid.setVisible(bool(self.pages))
        self.empty.setVisible(not self.pages)
        if self.pending:
            self.timer.start(0)
        self.update_actions()

    def render_next(self):
        item = self.pending.popleft()
        thumbnail = item.data(Qt.ItemDataRole.UserRole).thumbnail(THUMBNAIL)
        if not thumbnail.isNull():
            item.setIcon(QIcon(thumbnail))
        else:
            item.setToolTip(f"{item.toolTip()} · Vista previa no disponible")
        if not self.pending:
            self.timer.stop()

    def show_page(self, item):
        page = item.data(Qt.ItemDataRole.UserRole)
        thumbnail = page.thumbnail(QSize(640, 680).boundedTo(
            self.screen().availableGeometry().size() - QSize(100, 140)
        ))
        dialog = QMessageBox(self)
        dialog.setWindowTitle(item.text())
        dialog.setIconPixmap(thumbnail)
        dialog.setStandardButtons(QMessageBox.StandardButton.Close)
        dialog.button(QMessageBox.StandardButton.Close).setText("Cerrar")
        dialog.exec()

    def ask_to_discard(self):
        if self.pages == self.saved:
            return True
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Cambios pendientes")
        dialog.setText("Hay cambios pendientes de guardar.")
        save = dialog.addButton("Guardar…", QMessageBox.ButtonRole.AcceptRole)
        save.setEnabled(bool(self.pages))
        discard = dialog.addButton("Descartar", QMessageBox.ButtonRole.DestructiveRole)
        cancel = dialog.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        dialog.setDefaultButton(cancel)
        dialog.exec()
        return dialog.clickedButton() is discard or (
            dialog.clickedButton() is save and self.save_pdf()
        )

    def load_source(self, title):
        name, _ = QFileDialog.getOpenFileName(self, title, "", "Archivos PDF (*.pdf)")
        if not name:
            return None
        try:
            return Source(name)
        except Exception as error:
            QMessageBox.warning(self, "No se pudo abrir el PDF", str(error))
            return None

    def open_pdf(self):
        if not self.ask_to_discard():
            return
        source = self.load_source("Abrir PDF")
        if source is not None:
            self.original = source.path
            self.pages = self.saved = source.pages()
            self.last_saved_path = None
            self.history.clear()
            self.redo_history.clear()
            self.refresh()

    def position(self, title, label, default, maximum):
        value, accepted = QInputDialog.getInt(self, title, label, default, 1, maximum)
        return value - 1 if accepted else None

    def insert_pdf(self):
        source = self.load_source("Seleccionar PDF para insertar")
        if source is None:
            return
        selected = self.selected()
        maximum = len(self.pages) + 1
        index = self.position(
            "Insertar PDF", f"Posición de la primera página insertada (1–{maximum})",
            selected[0] + 1 if selected else maximum, maximum
        )
        if index is not None:
            new_pages = source.pages()
            self.edit(self.pages[:index] + new_pages + self.pages[index:],
                      range(index, index + len(new_pages)))

    def edit(self, pages, selection=()):
        if pages == self.pages:
            return
        self.history.append(self.pages)
        self.redo_history.clear()
        self.pages = pages
        self.refresh(tuple(selection))

    def undo_edit(self):
        self.redo_history.append(self.pages)
        self.pages = self.history.pop()
        self.refresh()

    def redo_edit(self):
        self.history.append(self.pages)
        self.pages = self.redo_history.pop()
        self.refresh()

    def delete_selected(self):
        selected = set(self.selected())
        self.edit(tuple(page for index, page in enumerate(self.pages) if index not in selected))

    def rotate(self, degrees):
        selected = set(self.selected())
        self.edit(tuple(
            replace(page, rotation=(page.rotation + degrees) % 360) if index in selected else page
            for index, page in enumerate(self.pages)
        ), sorted(selected))

    def move_dialog(self):
        selected = self.selected()
        maximum = len(self.pages) - len(selected) + 1
        index = self.position(
            "Mover páginas", f"Posición final de la primera página seleccionada (1–{maximum})",
            selected[0] + 1, maximum
        )
        if index is not None:
            self.move_selection(selected, index)

    def move_pages(self, destination):
        selected = self.selected()
        self.move_selection(selected, destination - sum(index < destination for index in selected))

    def move_selection(self, selected, index):
        selected_indices = set(selected)
        moved = tuple(self.pages[position] for position in selected)
        remaining = tuple(
            page for position, page in enumerate(self.pages) if position not in selected_indices
        )
        self.edit(remaining[:index] + moved + remaining[index:],
                  range(index, index + len(moved)))

    def save_pdf(self):
        suggested = self.last_saved_path or self.original.with_name(f"{self.original.stem} - editado.pdf")
        destination, _ = QFileDialog.getSaveFileName(
            self, "Guardar PDF editado", str(suggested), "Archivos PDF (*.pdf)"
        )
        if not destination:
            return False
        path = Path(destination)
        if path.suffix.lower() != ".pdf":
            path = path.with_name(path.name + ".pdf")
            if path.exists() and QMessageBox.question(
                self, "Reemplazar archivo", f"¿Quieres reemplazar «{path.name}»?"
            ) != QMessageBox.StandardButton.Yes:
                return False
        try:
            path = path.resolve()
            if path == self.original or any(path == page.source.path for page in self.pages):
                raise ValueError("Elige otro nombre para conservar el PDF de origen.")
            export_pdf(self.pages, path)
        except Exception as error:
            QMessageBox.warning(self, "No se pudo guardar el PDF", str(error))
            return False
        self.saved = self.pages
        self.last_saved_path = path
        self.update_actions()
        self.statusBar().showMessage(f"PDF guardado en {path}", 8000)
        return True

    def closeEvent(self, event):
        if self.ask_to_discard():
            event.accept()
        else:
            event.ignore()

    def about(self):
        QMessageBox.about(self, "Acerca de Manejador de PDF", f"Manejador de PDF {VERSION}\n\n{AUTHOR}")


if __name__ == "__main__":
    application = QApplication(sys.argv)
    application.setApplicationName("Manejador de PDF")
    window = Window()
    window.show()
    sys.exit(application.exec())
