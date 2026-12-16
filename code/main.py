import os
from core.agro_service import AgroService
from core.database import Database
from ui_mobile.main_app import run_mobile_app

if __name__ == "__main__":
    # На Android Flet предоставляет безопасную директорию для хранения данных приложения
    storage_dir = os.getenv("FLET_APP_STORAGE_DATA")
    db_path = os.path.join(storage_dir, "agro_tracker.db") if storage_dir else "agro_tracker.db"

    db = Database(db_path)
    db.seed_demo_data()
    service = AgroService(db)

    run_mobile_app(service)
