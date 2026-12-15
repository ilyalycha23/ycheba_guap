"""ЛР 9: настройте параметры ниже и запустите файл в IDLE клавишей F5."""
from pathlib import Path
import json
import platform
import shutil
import sys
from importlib.metadata import version


# НАСТРОЙКИ ОПЫТА. Изменяйте значения здесь, затем Ctrl+S и F5.
CHECK_ONLY = True              # True: проверка установки; False: выполнить опыт
RUN_NAME = "val_raw"           # Новое имя папки результатов для каждого запуска
SPLIT = "val"                 # "val" — настройка; "test" — итоговая проверка
MODE = "raw"                  # "raw", "otsu" или "adaptive"
PSM = 7                       # 7 — одна строка; также допустимы 6 и 11
LANG = "eng"                  # Готовые этикетки содержат латиницу и цифры
TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

VIDEO = ""                    # "" — изображения; "data/demo.avi" — видео
STEP = 5                      # Шаг выбора кадров видео
BRIGHTNESS = 1.0              # Множитель яркости всего кадра
BLUR = 0                      # Размытие: 0, 3 или 7
RESOLUTION = 1.0              # Масштаб: 1.0, 0.5, 0.25 и другие значения (0; 1]
JPEG = 0                      # 0 — без сжатия; иначе качество JPEG от 1 до 100
CODE_AREA = "full"            # "full" — весь кадр; "roi" — известная область


ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def configure_tesseract():
    import pytesseract

    configured = Path(TESSERACT_PATH) if TESSERACT_PATH else None
    executable = (str(configured) if configured and configured.is_file()
                  else shutil.which("tesseract"))
    if not executable:
        raise FileNotFoundError(
            "Tesseract не найден. Установите Tesseract OCR для Windows и "
            "укажите полный путь к tesseract.exe в TESSERACT_PATH.")
    pytesseract.pytesseract.tesseract_cmd = executable
    return executable


def check_environment(executable):
    import cv2
    import numpy
    import pytesseract
    import zxingcpp  # Проверяем доступность декодера кодов.

    languages = pytesseract.get_languages(config="")
    missing = set(LANG.split("+")) - set(languages)
    if missing:
        raise RuntimeError("Не установлены языки Tesseract: " + ", ".join(sorted(missing)))
    info = {
        "python": platform.python_version(),
        "python_executable": sys.executable,
        "os": platform.platform(),
        "opencv": cv2.__version__,
        "numpy": numpy.__version__,
        "zxing_cpp": version("zxing-cpp"),
        "pytesseract": version("pytesseract"),
        "tesseract": str(pytesseract.get_tesseract_version()),
        "tesseract_executable": executable,
        "languages": languages,
    }
    print(json.dumps(info, ensure_ascii=False, indent=2))
    print("Проверка пройдена. Для опыта задайте CHECK_ONLY = False.")


def main():
    executable = configure_tesseract()
    if CHECK_ONLY:
        check_environment(executable)
        return

    if not RUN_NAME or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
                           for c in RUN_NAME):
        raise ValueError("RUN_NAME: используйте латинские буквы, цифры, _ и -.")
    manifest = "video_truth.csv" if VIDEO else "ground_truth.csv"
    output = ROOT / "results" / RUN_NAME
    if output.exists():
        raise FileExistsError(
            "Папка результатов уже существует. Задайте новое RUN_NAME: " + str(output))

    from lr9_pc import main as process

    arguments = [
        "--manifest", str(ROOT / "data" / manifest),
        "--split", SPLIT, "--mode", MODE, "--psm", str(PSM),
        "--lang", LANG, "--tesseract", executable,
        "--step", str(STEP), "--brightness", str(BRIGHTNESS),
        "--blur", str(BLUR), "--resolution", str(RESOLUTION),
        "--jpeg", str(JPEG), "--code-area", CODE_AREA, "--out", str(output),
    ]
    if VIDEO:
        arguments += ["--video", str(ROOT / VIDEO)]
    process(arguments)
    print("Опыт завершён. Результаты:", output)


if __name__ == "__main__":
    main()
