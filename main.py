#!/usr/bin/env python3
"""
Progress Visualizer - Modern GUI Application
Combines visualization and editing in a single modern interface
"""

import sys
import os
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QStackedWidget, QTabBar
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))

from visualizer import VisualizerWidget
from old_visualizer import OldVisualizerWidget
from editor import EditorWidget
from released_editor import ReleasedEditorWidget
from site_editor import SiteEditor
from theme_manager import theme_manager

COLORS = theme_manager.get_theme()


class MainWindow(QMainWindow):
    """Main application window with modern design"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Візуалізатор поступу")
        self.visualizer = VisualizerWidget(self)
        self.old_visualizer = OldVisualizerWidget()
        self.editor = EditorWidget()
        self.released_editor = ReleasedEditorWidget()
        self.site = SiteEditor()
        self.site.project_changed.connect(self.change_project)
        
        # Connect to theme changes
        theme_manager.theme_changed.connect(self.on_theme_changed)
        
        # Connect editor to visualizers
        self.editor.data_changed.connect(self.on_data_changed)
        self.released_editor.data_changed.connect(self.on_data_changed)
        
        # Initial window size based on project count
        # If we have few projects, we don't need a huge window
        project_count = len(self.editor.data_manager.data)
        if project_count < 3:
            self.resize(1400, 500)
        else:
            self.resize(1400, 800)
        
        # Create main widget and layout
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QVBoxLayout(main_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        self.preview = self.create_preview()

        # Create navigation bar
        nav_bar = self.create_nav_bar()
        layout.addWidget(nav_bar)
        
        # Create stacked widget for views
        self.stacked_widget = QStackedWidget()
        self.stacked_widget.addWidget(self.preview)
        self.stacked_widget.addWidget(self.editor)
        self.stacked_widget.addWidget(self.released_editor)
        self.stacked_widget.addWidget(self.site)
        layout.addWidget(self.stacked_widget)
        
        # Apply custom styling
        self.apply_custom_style()
    
    def on_data_changed(self):
        """Handle data changes from editors and refresh visualizers."""
        self.visualizer.refresh()
        self.old_visualizer.refresh()

    def create_nav_bar(self) -> QWidget:
        """Create navigation bar"""
        self.nav_widget = QWidget()
        self.nav_widget.setFixedHeight(50)
        self.update_nav_bar_style()
        
        layout = QHBoxLayout(self.nav_widget)
        layout.setContentsMargins(10, 5, 10, 5)
        
        layout.addStretch()
        
        self.preview_btn = QPushButton("Локальні вигляди")
        self.edit_btn = QPushButton("Редагувати")
        self.released_btn = QPushButton("Релізи 📦")
        self.site_btn = QPushButton("Мій сайт")
        self.nav_pages = {
            self.preview_btn: self.preview,
            self.edit_btn: self.editor,
            self.released_btn: self.released_editor,
            self.site_btn: self.site,
        }
        for button, page in self.nav_pages.items():
            button.setCheckable(True)
            button.setChecked(page is self.preview)
            button.clicked.connect(lambda checked, page=page: self.switch_view(page))
            layout.addWidget(button)

        self.browser_btn = QPushButton("Відкрити в браузері")
        self.browser_btn.setToolTip("Відкрити локальний файл index.html")
        self.browser_btn.clicked.connect(lambda: self.site.run("preview"))
        layout.addWidget(self.browser_btn)
        
        layout.addStretch()
        
        self.update_button_styles()
        
        return self.nav_widget
    
    def change_project(self, root):
        for widget in (self.editor, self.released_editor, self.visualizer, self.old_visualizer):
            widget.data_manager.data_file = root / "data.json"
        self.editor.load_projects()
        self.released_editor.clear_form()
        self.released_editor.load_released_projects()
        self.on_data_changed()
        self.setWindowTitle(f"Візуалізатор поступу — {root.name}")

    def closeEvent(self, event):
        if not self.site.can_leave():
            event.ignore()
            return
        super().closeEvent(event)

    def create_preview(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 6, 0, 0)
        self.view_tabs = QTabBar()
        self.view_tabs.setAccessibleName("Вигляд поступу")
        self.view_tabs.setDrawBase(False)
        for label, theme in [
            ("Механічний", "mechanical"),
            ("Класичний", "catppuccin"),
            ("Аврора", "aurora"),
            ("Старий", None),
        ]:
            index = self.view_tabs.addTab(label)
            self.view_tabs.setTabData(index, theme)
            if theme == theme_manager.current_theme_name:
                self.view_tabs.setCurrentIndex(index)
        layout.addWidget(self.view_tabs, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.preview_stack = QStackedWidget()
        self.preview_stack.addWidget(self.visualizer)
        self.preview_stack.addWidget(self.old_visualizer)
        layout.addWidget(self.preview_stack)
        self.view_tabs.currentChanged.connect(self.switch_preview)
        return page

    def switch_preview(self, index):
        theme = self.view_tabs.tabData(index)
        if theme is None:
            self.preview_stack.setCurrentWidget(self.old_visualizer)
            self.old_visualizer.refresh()
        else:
            self.preview_stack.setCurrentWidget(self.visualizer)
            theme_manager.set_theme(theme)

    def update_nav_bar_style(self):
        self.view_tabs.setStyleSheet(f"""
            QTabBar::tab {{
                color: {COLORS['subtext']};
                padding: 6px 16px;
                border-bottom: 2px solid transparent;
            }}
            QTabBar::tab:hover {{ background: {COLORS['hover']}; }}
            QTabBar::tab:selected {{
                color: {COLORS['text']};
                border-bottom-color: {COLORS['accent']};
            }}
        """)
        self.nav_widget.setStyleSheet(f"""
            QWidget {{
                background-color: {COLORS['mantle']};
                border-bottom: 1px solid {COLORS['border']};
            }}
        """)

    def update_button_styles(self):
        self.browser_btn.setStyleSheet(self.get_nav_button_style(False))
        for btn in self.nav_pages:
            btn.setStyleSheet(self.get_nav_button_style(btn.isChecked()))
    
    def get_nav_button_style(self, active: bool) -> str:
        """Get navigation button style"""
        if active:
            return f"""
                QPushButton {{
                    background-color: {COLORS['accent']};
                    color: {COLORS['mantle']};
                    border: none;
                    border-radius: 6px;
                    padding: 8px 16px;
                    font-weight: bold;
                    text-align: center;
                }}
                QPushButton:hover {{
                    background-color: #7aa4f0;
                }}
            """
        else:
            return f"""
                QPushButton {{
                    background-color: transparent;
                    color: {COLORS['text']};
                    border: none;
                    border-radius: 6px;
                    padding: 8px 16px;
                    text-align: center;
                }}
                QPushButton:hover {{
                    background-color: {COLORS['hover']};
                }}
            """
    
    def switch_view(self, page):
        if self.stacked_widget.currentWidget() is self.site and page is not self.site:
            if not self.site.can_leave():
                page = self.site
        for button, target in self.nav_pages.items():
            button.setChecked(target is page)
        self.update_button_styles()
        if self.stacked_widget.currentWidget() is page:
            return

        self.stacked_widget.setCurrentWidget(page)
        if page is self.editor:
            self.editor.load_projects()
        elif page is self.released_editor:
            self.released_editor.load_released_projects()
        elif page is self.preview:
            self.preview_stack.currentWidget().refresh()

    def on_theme_changed(self, theme_name):
        """Handle global theme change"""
        global COLORS
        COLORS = theme_manager.get_theme()
        self.update_nav_bar_style()
        self.update_button_styles()
        self.apply_custom_style()
        # Re-apply global theme styles
        apply_global_theme(QApplication.instance())
    
    def apply_custom_style(self):
        """Apply custom Catppuccin Mocha colors"""
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {COLORS['background']};
            }}
        """)


def apply_global_theme(app: QApplication):
    """Apply global dark theme to the application"""
    app.setStyle("Fusion")
    
    # Set global stylesheet for consistency
    app.setStyleSheet(f"""
        * {{
            font-family: 'Segoe UI', 'Inter', sans-serif;
        }}
        
        QToolTip {{
            background-color: {COLORS['overlay']};
            color: {COLORS['text']};
            border: 1px solid {COLORS['border']};
            border-radius: 4px;
            padding: 4px;
        }}
        
        QMessageBox {{
            background-color: {COLORS['surface']};
            color: {COLORS['text']};
        }}
        
        QMessageBox QPushButton {{
            background-color: {COLORS['accent']};
            color: white;
            border: none;
            border-radius: 4px;
            padding: 6px 16px;
            min-width: 60px;
        }}
        
        QMessageBox QPushButton:hover {{
            background-color: {COLORS['hover']};
        }}
    """)


def main():
    """Main entry point"""
    # Enable high DPI scaling
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    
    app = QApplication(sys.argv)
    if sys.platform.startswith("linux"):
        app.setDesktopFileName("Візуалізатор поступу")
    app.setWindowIcon(QIcon(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons", "postup.svg")))
    
    # Apply global theme
    apply_global_theme(app)
    
    # Create and show main window
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
