"""Откройте этот файл в IDLE и нажмите F5 для установки библиотек ЛР 9."""
from pathlib import Path
import os
import subprocess
import sys


def main():
    requirements = Path(__file__).resolve().with_name("requirements.txt")
    environment = dict(os.environ, PYTHONUTF8="1", PIP_DISABLE_PIP_VERSION_CHECK="1")
    print("Python:", sys.executable)
    print("Установка библиотек из", requirements)
    command = [sys.executable, "-m", "pip", "install", "-r", str(requirements)]
    with subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", env=environment,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as process:
        for line in process.stdout:
            print(line, end="", flush=True)
        code = process.wait()
    if code:
        raise RuntimeError(
            "Установка не завершена. Проверьте сообщение выше, подключение "
            "к Интернету и наличие pip в установленном Python.")
    print("Библиотеки установлены. Откройте run_lr9.py для проверки и выполнения работы.")


if __name__ == "__main__":
    main()
