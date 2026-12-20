"""Site settings and publishing actions for the current project."""
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QPixmap
from PyQt6.QtWidgets import (
    QColorDialog, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

import update_index as sites
from data_manager import ValidationError
from theme_manager import theme_manager


def pick_image(parent, root, folder):
    name, _ = QFileDialog.getOpenFileName(
        parent, "Виберіть зображення", str(root / "icons" / folder),
        "Зображення (*.png *.jpg *.jpeg *.bmp *.webp)")
    if name:
        try:
            return sites.import_image(root, name, folder)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(parent, "Зображення", str(exc))


def button(layout, text, action):
    widget = QPushButton(text)
    widget.clicked.connect(action)
    layout.addWidget(widget)
    return widget


class SiteEditor(QScrollArea):
    project_changed = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("siteBody")
        self.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(28, 20, 28, 20)
        layout.setSpacing(18)
        top = QHBoxLayout()
        layout.addLayout(top)
        self.path = QLabel()
        self.path.setWordWrap(True)
        self.path.setTextFormat(Qt.TextFormat.PlainText)
        self.path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        top.addWidget(self.path, 1)
        button(top, "Новий сайт", lambda: self.choose(True))
        button(top, "Відкрити теку сайту", lambda: self.choose(False))
        button(top, "Початковий сайт", lambda: self.open_project(sites.APP))

        columns = QHBoxLayout()
        layout.addLayout(columns)
        info = QGroupBox("Сторінка спілки")
        columns.addWidget(info, 1)
        form = QFormLayout(info)
        form.setVerticalSpacing(14)
        self.team = QLineEdit()
        self.title = QLineEdit()
        self.title.setPlaceholderText("Автоматично з назви спілки")
        self.description = QPlainTextEdit()
        self.description.setFixedHeight(72)
        form.addRow("Спілка", self.team)
        form.addRow("Заголовок", self.title)
        form.addRow("Опис", self.description)
        logo = QHBoxLayout()
        logo.setSpacing(8)
        self.thumbnail = QLabel()
        self.thumbnail.setFixedSize(72, 48)
        logo.addWidget(self.thumbnail)
        button(logo, "Вибрати", self.pick_logo)
        button(logo, "Прибрати", lambda: self.set_logo(""))
        form.addRow("Логотип", logo)
        self.theme = QComboBox()
        for key, palette in sites.THEMES.items():
            self.theme.addItem(palette[0], key)
        form.addRow("Тема сайту", self.theme)
        color = QHBoxLayout()
        color.setSpacing(8)
        self.accent = QLineEdit()
        color.addWidget(self.accent)
        self.swatch = button(color, "Вибрати колір", self.pick_color)
        self.accent.textChanged.connect(self.show_color)
        form.addRow("Акцент", color)

        links = QGroupBox("Посилання в шапці")
        columns.addWidget(links, 1)
        right = QVBoxLayout(links)
        self.links = QTableWidget(0, 2)
        self.links.verticalHeader().hide()
        self.links.setHorizontalHeaderLabels(["Назва", "Адреса https://…"])
        self.links.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.links.setColumnWidth(0, 155)
        right.addWidget(self.links)
        row = QHBoxLayout()
        right.addLayout(row)
        button(row, "+ Посилання", lambda: self.add_link("", ""))
        button(row, "Вилучити", lambda: self.links.removeRow(self.links.currentRow()))
        layout.addWidget(QLabel("Збірка й перегляд зберігають налаштування. Для публікації завантажте вміст теки build або розпакованого ZIP."))
        actions = QHBoxLayout()
        layout.addLayout(actions)
        button(actions, "Зберегти", lambda: self.run("save"))
        button(actions, "Переглянути", lambda: self.run("preview"))
        actions.addStretch()
        button(actions, "Зібрати сайт", lambda: self.run("build")).setObjectName("primary")
        button(actions, "Експортувати ZIP", lambda: self.run("zip"))
        layout.addStretch()
        self.apply_theme()
        theme_manager.theme_changed.connect(self.apply_theme)
        self.load(sites.APP, sites.read_site(sites.APP))

    def apply_theme(self):
        c = theme_manager.get_theme()
        self.setStyleSheet(f"""
            QWidget#siteBody {{ background: {c['background']}; }}
            QLabel {{ color: {c['text']}; }}
            QTableWidget {{ gridline-color: {c['border']}; }}
            QGroupBox {{ border: 1px solid {c['border']}; border-radius: 12px;
                padding: 26px 15px 15px; margin-top: 10px; font-weight: bold; }}
            QGroupBox::title {{ left: 16px; color: {c['accent']}; }}
            QLineEdit, QPlainTextEdit, QComboBox, QTableWidget, QHeaderView::section {{
                background: {c['surface']}; color: {c['text']}; padding: 7px;
                border: 1px solid {c['border']}; border-radius: 5px; }}
            QPushButton {{ background: {c['overlay']}; color: {c['text']};
                padding: 9px 14px; border-radius: 6px; }}
            QPushButton:hover {{ background: {c['border']}; }}
            QPushButton#primary {{ background: {c['accent']}; color: {c['mantle']}; font-weight: bold; }}
        """)

    def add_link(self, label, url):
        row = self.links.rowCount()
        self.links.insertRow(row)
        for column, value in enumerate((label, url)):
            self.links.setItem(row, column, QTableWidgetItem(value))
        if not label and not url:
            self.links.setCurrentCell(row, 0)
            self.links.editItem(self.links.item(row, 0))

    def show_color(self, text):
        color = QColor(text)
        self.swatch.setStyleSheet(f"border-left: 18px solid {color.name()};" if color.isValid() else "")

    def pick_color(self):
        color = QColorDialog.getColor(QColor(self.accent.text()), self)
        if color.isValid():
            self.accent.setText(color.name())

    def pick_logo(self):
        logo = pick_image(self, self.root, "logos")
        if logo:
            self.set_logo(logo)

    def set_logo(self, logo):
        self.logo = logo
        self.thumbnail.clear()
        if logo:
            pixmap = QPixmap(str(self.root / logo))
            if not pixmap.isNull():
                self.thumbnail.setPixmap(pixmap.scaled(
                    72, 48, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def load(self, root, site):
        self.root = root
        self.path.setText(str(root))
        self.team.setText(site["team"])
        self.title.setText(site["title"])
        self.description.setPlainText(site["description"])
        self.set_logo(site["logo"])
        self.theme.setCurrentIndex(self.theme.findData(site["theme"]))
        self.accent.setText(site["accent"])
        self.links.setRowCount(0)
        self.links.clearSelection()
        for link in site["links"]:
            self.add_link(link["label"], link["url"])
        self.saved = self.settings()

    def settings(self):
        links = []
        for row in range(self.links.rowCount()):
            label, url = (self.links.item(row, col).text().strip() for col in (0, 1))
            if label or url:
                links.append({"label": label, "url": url})
        return dict(team=self.team.text().strip(), title=self.title.text().strip(),
                    description=self.description.toPlainText().strip(), logo=self.logo,
                    theme=self.theme.currentData(), accent=self.accent.text().strip(), links=links)

    def can_leave(self):
        if self.settings() == self.saved:
            return True
        options = QMessageBox.StandardButton
        reply = QMessageBox.question(self, "Мій сайт", "Зберегти зміни налаштувань?",
                                     options.Save | options.Discard | options.Cancel)
        if reply == options.Discard:
            self.load(self.root, self.saved)
            return True
        return reply == options.Save and self.run("save", quiet=True)

    def choose(self, create):
        caption = "Виберіть порожню теку" if create else "Виберіть теку з site.json і data.json"
        folder = QFileDialog.getExistingDirectory(self, caption, str(self.root.parent))
        if folder:
            self.open_project(Path(folder).resolve(), create)

    def open_project(self, root, create=False):
        if not self.can_leave():
            return
        try:
            if create:
                sites.create_project(root)
            site, _ = sites.read_project(root)
            self.load(root, site)
            self.project_changed.emit(root)
        except (OSError, ValueError, ValidationError, KeyError, TypeError, AttributeError) as exc:
            QMessageBox.warning(self, "Не вдалося відкрити сайт", str(exc))

    def run(self, action, quiet=False):
        try:
            destination = None
            if action == "zip":
                name, _ = QFileDialog.getSaveFileName(
                    self, "Експорт сайту", str(self.root / "site.zip"), "ZIP (*.zip)")
                if not name:
                    return False
                destination = Path(name)
            site = self.settings()
            sites.validate_site(site)
            changed = site != self.saved
            if changed:
                sites.write_json(self.root / "site.json", site)
                self.saved = site
            if self.root == sites.APP and (action == "save" or action == "preview" or changed):
                sites.main(self.root)
            if destination:
                sites.export_zip(self.root, destination)
                message = f"Архів збережено у {destination}"
            else:
                folder = sites.build(self.root) if action == "build" or self.root != sites.APP else self.root
                if action == "preview":
                    if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder / "index.html"))):
                        raise ValueError("Не вдалося відкрити браузер.")
                    return True
                message = f"Сайт зібрано у {folder}" if action == "build" else "Налаштування збережено."
            if not quiet:
                QMessageBox.information(self, "Мій сайт", message)
            return True
        except (OSError, ValueError, ValidationError, KeyError, TypeError) as exc:
            QMessageBox.warning(self, "Мій сайт", str(exc))
            return False
