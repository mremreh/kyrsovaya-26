import sys
from PySide6.QtWidgets import QApplication
from core.agro_service import AgroService
from core.database import Database
from ui_desktop.main_window import DesktopMainWindow, apply_light_theme

if __name__ == "__main__":
    db = Database("agro_tracker.db")
    db.seed_demo_data()
    service = AgroService(db)

    app = QApplication(sys.argv)
    apply_light_theme(app)
    window = DesktopMainWindow(service)
    window.show()
    sys.exit(app.exec())
