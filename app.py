import os
import sys
from bisect import bisect_left
from collections import deque
from dataclasses import dataclass, replace
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

from pypdf import PdfReader, PdfWriter
from PySide6.QtCore import QBuffer, QIODevice, QSettings, QSize, QStandardPaths, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPainter, QPen, QPixmap, QTransform
from PySide6.QtPdf import QPdfDocument, QPdfDocumentRenderOptions
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QFileDialog, QInputDialog, QLabel,
    QListView, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
    QPushButton, QStackedLayout, QToolBar, QVBoxLayout, QWidget,
)

VERSION = "0.3.2"
AUTHOR = "Juan Luis Palmés Martín"
THUMBNAIL = QSize(150, 182)
ICON_PATH = Path(__file__).with_name("assets") / "icon.png"
WINDOWS_APP_ID = "JLPalmes.ManejadorPDF"


def dropped_pdf(mime_data):
    urls = mime_data.urls()
    if len(urls) != 1 or not urls[0].isLocalFile():
        return None
    path = Path(urls[0].toLocalFile())
    return path if path.suffix.casefold() == ".pdf" and path.is_file() else None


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
    arrow_requested = Signal(int)
    separator_changed = Signal()

    arrows = {
        Qt.Key.Key_Left: -1,
        Qt.Key.Key_Right: 1,
        Qt.Key.Key_Up: -2,
        Qt.Key.Key_Down: 2,
    }

    def __init__(self):
        super().__init__()
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(True)
        self.setUniformItemSizes(True)
        self.setGridSize(QSize(184, 224))
        self.setIconSize(THUMBNAIL)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setAccessibleName("Páginas del documento")
        self.separator = None
        self.drag_separator = None
        self.press_point = None
        self.drag_point = None
        self.scroll_timer = QTimer(self)
        self.scroll_timer.setInterval(35)
        self.scroll_timer.timeout.connect(self.scroll_drag)

    def item_rect(self, index):
        return self.visualItemRect(self.item(index))

    def columns(self):
        if not self.count():
            return 1
        return bisect_left(range(1, self.count()), self.item_rect(0).top() + 1,
                           key=lambda index: self.item_rect(index).top()) + 1

    def gap_at(self, point):
        columns = self.columns()
        rows = (self.count() + columns - 1) // columns
        row = bisect_left(range(rows), point.y(),
                          key=lambda index: self.item_rect(index * columns).top()
                          + self.gridSize().height() - 1)
        if row == rows:
            return self.count(), True
        first = row * columns
        end = min(first + columns, self.count())
        offset = bisect_left(range(first, end), point.x(),
                             key=lambda index: self.item_rect(index).center().x())
        return first + offset, first + offset == end

    def set_separator(self, separator):
        self.separator = separator
        self.viewport().update()
        self.separator_changed.emit()

    def paintEvent(self, event):
        super().paintEvent(event)
        separator = self.drag_separator if self.drag_separator is not None else self.separator
        if separator is None or not self.count():
            return
        index, after = separator
        rect = self.item_rect(index - 1 if after else index)
        offset = self.gridSize().width() // 2
        x = rect.center().x() + (offset if after else -offset) + 1
        x = min(max(x, 4), self.viewport().width() - 5)
        top = rect.top() + 4
        bottom = rect.top() + self.gridSize().height() - 13
        painter = QPainter(self.viewport())
        painter.setPen(QPen(QColor("#0078d4"), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(x, top, x, bottom)
        painter.drawLine(x - 4, top, x + 4, top)
        painter.drawLine(x - 4, bottom, x + 4, bottom)
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            point = event.position().toPoint()
            if self.count() and self.itemAt(point) is None:
                self.setFocus()
                self.set_separator(self.gap_at(point))
                event.accept()
                return
            self.press_point = point
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.drag_point is not None and self.press_point is None:
            event.accept()
            return
        if self.press_point is None or not event.buttons() & Qt.MouseButton.LeftButton:
            super().mouseMoveEvent(event)
            return
        point = event.position().toPoint()
        if (self.drag_point is not None
                or (point - self.press_point).manhattanLength() >= QApplication.startDragDistance()):
            self.drag_point = point
            self.update_drag_separator()
            if not self.scroll_timer.isActive():
                self.scroll_timer.start()
        event.accept()

    def update_drag_separator(self):
        self.drag_separator = (
            self.gap_at(self.drag_point)
            if self.count() and self.viewport().rect().contains(self.drag_point) else None
        )
        self.viewport().update()

    def scroll_drag(self):
        if self.drag_separator is None:
            return
        edge = 24
        y = self.drag_point.y()
        bar = self.verticalScrollBar()
        if y < edge:
            bar.setValue(bar.value() - edge)
        elif y >= self.viewport().height() - edge:
            bar.setValue(bar.value() + edge)
        else:
            return
        self.update_drag_separator()

    def finish_page_drag(self):
        self.press_point = None
        self.drag_point = None
        self.drag_separator = None
        self.scroll_timer.stop()
        self.viewport().update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return
        active = self.drag_point is not None
        point = event.position().toPoint()
        destination = (self.gap_at(point)[0] if active and self.press_point is not None
                       and self.viewport().rect().contains(point) else None)
        if active:
            self.setState(QAbstractItemView.State.NoState)
            event.accept()
        else:
            super().mouseReleaseEvent(event)
        self.finish_page_drag()
        if destination is not None:
            self.move_requested.emit(destination)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.drag_point is not None:
            self.press_point = None
            self.drag_separator = None
            self.scroll_timer.stop()
            self.viewport().update()
            event.accept()
            return
        if event.key() in self.arrows and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            self.arrow_requested.emit(self.arrows[event.key()])
            event.accept()
            return
        if event.key() == Qt.Key.Key_Escape and self.separator is not None:
            self.set_separator(None)
            event.accept()
            return
        super().keyPressEvent(event)

    def dragMoveEvent(self, event):
        self.window().dragMoveEvent(event)

    def dragLeaveEvent(self, event):
        self.window().set_file_hover(False)
        super().dragLeaveEvent(event)

    def dragEnterEvent(self, event):
        self.window().dragEnterEvent(event)

    def dropEvent(self, event):
        self.window().dropEvent(event)


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.pages = ()
        self.saved = ()
        self.history = []
        self.redo_history = []
        self.original = None
        self.last_saved_path = None
        self.settings = QSettings("JLPalmes", "ManejadorPDF")
        self.grid = PageGrid()
        self.pending = deque()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.render_next)
        self.placeholder = QIcon(self.blank_thumbnail())
        self.setAcceptDrops(True)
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
        self.move = action(edit_menu, "Mover a…", self.move_dialog, show=False)
        self.arrow_actions = []
        for label, direction, tooltip in (
            ("←", -1, "Mover a la izquierda"),
            ("→", 1, "Mover a la derecha"),
            ("↑", -2, "Mover hacia arriba"),
            ("↓", 2, "Mover hacia abajo"),
        ):
            button = toolbar.addAction(label)
            button.setToolTip(tooltip)
            button.triggered.connect(lambda checked=False, step=direction: self.move_by_arrow(step))
            self.arrow_actions.append(button)
        self.left = action(edit_menu, "Girar ↶", lambda: self.rotate(-90))
        self.right = action(edit_menu, "Girar ↷", lambda: self.rotate(90))
        self.left.setToolTip("Girar 90° a la izquierda")
        self.right.setToolTip("Girar 90° a la derecha")
        toolbar.addSeparator()
        self.delete = action(edit_menu, "Eliminar", self.delete_selected, QKeySequence("Delete"))
        toolbar.addSeparator()
        self.undo = action(edit_menu, "Deshacer", self.undo_edit, QKeySequence.StandardKey.Undo)
        self.redo = action(edit_menu, "Rehacer", self.redo_edit, QKeySequence.StandardKey.Redo)
        self.select_all = action(
            edit_menu, "Seleccionar todo", self.grid.selectAll, QKeySequence.StandardKey.SelectAll, False
        )
        action(help_menu, "Acerca de", self.about, show=False)
        body = QWidget()
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(12, 12, 12, 12)
        self.welcome = QWidget()
        welcome_layout = QVBoxLayout(self.welcome)
        welcome_layout.setSpacing(12)
        welcome_layout.addStretch()
        icon = QLabel()
        icon.setPixmap(QIcon(str(ICON_PATH)).pixmap(76, 76))
        welcome_layout.addWidget(icon, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.empty = QLabel()
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading = self.empty.font()
        heading.setPointSize(heading.pointSize() + 6)
        heading.setBold(True)
        self.empty.setFont(heading)
        welcome_layout.addWidget(self.empty)
        self.empty_button = QPushButton("Abrir PDF…")
        self.empty_button.clicked.connect(self.open_pdf)
        welcome_layout.addWidget(self.empty_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        welcome_layout.addStretch()
        layout.addWidget(self.welcome, 1)
        layout.addWidget(self.grid, 1)
        stack = QStackedLayout(body)
        stack.setStackingMode(QStackedLayout.StackingMode.StackAll)
        stack.addWidget(content)
        self.drop_hint = QLabel("Suelta para abrir el PDF")
        self.drop_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.drop_hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.drop_hint.setFont(heading)
        self.drop_hint.setStyleSheet(
            "QLabel { background: palette(base); color: palette(text);"
            "border: 3px dashed #0078d4; border-radius: 12px; margin: 16px; }"
        )
        stack.addWidget(self.drop_hint)
        stack.setCurrentWidget(self.drop_hint)
        self.drop_hint.hide()
        self.setCentralWidget(body)
        self.grid.itemSelectionChanged.connect(self.update_actions)
        self.grid.move_requested.connect(self.move_pages)
        self.grid.arrow_requested.connect(self.move_by_arrow)
        self.grid.separator_changed.connect(self.update_actions)
        self.grid.itemDoubleClicked.connect(self.show_page)
        self.refresh()

    @staticmethod
    def blank_thumbnail():
        pixmap = QPixmap(116, 154)
        pixmap.fill(Qt.GlobalColor.white)
        return pixmap

    def set_file_hover(self, visible):
        self.drop_hint.setVisible(visible)

    def dragEnterEvent(self, event):
        self.dragMoveEvent(event)

    def dragMoveEvent(self, event):
        accepted = dropped_pdf(event.mimeData()) is not None
        self.set_file_hover(accepted)
        if accepted:
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self.set_file_hover(False)
        event.accept()

    def dropEvent(self, event):
        self.set_file_hover(False)
        path = dropped_pdf(event.mimeData())
        if path is None:
            event.ignore()
            return
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        source = self.read_source(path)
        if source is not None and self.ask_to_discard():
            self.show_source(source)

    def selected(self):
        return sorted(self.grid.row(item) for item in self.grid.selectedItems())

    def update_actions(self):
        count = len(self.pages)
        selected = len(self.grid.selectedItems())
        for action in (self.left, self.right, self.delete):
            action.setEnabled(bool(selected))
        self.move.setEnabled(0 < selected < count)
        for action in self.arrow_actions:
            action.setEnabled(0 < selected < count)
        self.insert.setEnabled(self.original is not None)
        self.save.setEnabled(bool(count))
        self.select_all.setEnabled(bool(count))
        self.undo.setEnabled(bool(self.history))
        self.redo.setEnabled(bool(self.redo_history))
        name = f"{self.original.name} · " if self.original else ""
        changed = " *" if self.pages != self.saved else ""
        self.setWindowTitle(f"{name}Manejador de PDF{changed}")
        if self.original:
            separator = self.grid.separator
            insertion = (f"Inserción: posición {separator[0] + 1}" if separator is not None
                         else "Haz clic entre miniaturas para marcar dónde insertar")
            self.statusBar().showMessage(
                f"Páginas: {count}   ·   Seleccionadas: {selected}   ·   {insertion}"
            )
        else:
            self.statusBar().clearMessage()

    def refresh(self, selected=()):
        self.timer.stop()
        self.pending.clear()
        old_icons = {}
        scroll = self.grid.verticalScrollBar().value()
        self.grid.blockSignals(True)
        try:
            self.grid.set_separator(None)
            self.grid.drag_separator = None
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
                self.grid.doItemsLayout()
                self.grid.verticalScrollBar().setValue(scroll)
                self.grid.scrollToItem(self.grid.item(selected[0]))
        finally:
            self.grid.blockSignals(False)
        self.empty.setText(
            "El documento se ha quedado sin páginas" if self.original
            else "Arrastra un PDF aquí"
        )
        self.grid.setVisible(bool(self.pages))
        self.welcome.setVisible(not self.pages)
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
        name, _ = QFileDialog.getOpenFileName(
            self, title, str(self.last_folder()), "Archivos PDF (*.pdf)"
        )
        return self.read_source(name) if name else None

    def last_folder(self):
        stored = self.settings.value("lastFolder", "", type=str)
        if stored and Path(stored).is_dir():
            return Path(stored)
        documents = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        return documents if documents.is_absolute() and documents.is_dir() else Path.home()

    def remember_folder(self, path):
        self.settings.setValue("lastFolder", str(path.parent))
        self.settings.sync()

    def read_source(self, path):
        try:
            return Source(path)
        except Exception as error:
            QMessageBox.warning(self, "No se pudo abrir el PDF", str(error))
            return None

    def open_pdf(self):
        source = self.load_source("Abrir PDF")
        if source is not None and self.ask_to_discard():
            self.show_source(source)

    def show_source(self, source):
        self.original = source.path
        self.remember_folder(source.path)
        self.pages = self.saved = source.pages()
        self.last_saved_path = None
        self.history.clear()
        self.redo_history.clear()
        self.refresh()
        self.grid.setFocus()

    def position(self, title, label, default, maximum):
        value, accepted = QInputDialog.getInt(self, title, label, default, 1, maximum)
        return value - 1 if accepted else None

    def insert_pdf(self):
        source = self.load_source("Seleccionar PDF para insertar")
        if source is None:
            return
        if self.grid.separator is not None:
            index = self.grid.separator[0]
        else:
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
            self.remember_folder(source.path)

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

    def move_by_arrow(self, direction):
        selected = self.selected()
        if not selected or len(selected) == len(self.pages):
            return
        step = direction if abs(direction) == 1 else direction // 2 * self.grid.columns()
        index = min(max(selected[0] + step, 0), len(self.pages) - len(selected))
        if index != selected[0]:
            self.move_selection(selected, index)
            self.grid.setFocus()

    def move_selection(self, selected, index):
        selected_indices = set(selected)
        moved = tuple(self.pages[position] for position in selected)
        remaining = tuple(
            page for position, page in enumerate(self.pages) if position not in selected_indices
        )
        self.edit(remaining[:index] + moved + remaining[index:],
                  range(index, index + len(moved)))

    def save_pdf(self):
        filename = self.last_saved_path.name if self.last_saved_path else f"{self.original.stem} - editado.pdf"
        suggested = self.last_folder() / filename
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
        self.remember_folder(path)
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
    if sys.platform == "win32":
        from ctypes import windll

        windll.shell32.SetCurrentProcessExplicitAppUserModelID(WINDOWS_APP_ID)
    application = QApplication(sys.argv)
    application.setApplicationName("Manejador de PDF")
    application.setApplicationVersion(VERSION)
    application.setWindowIcon(QIcon(str(ICON_PATH)))
    window = Window()
    window.show()
    sys.exit(application.exec())
