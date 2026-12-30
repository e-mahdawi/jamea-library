@echo off
REM ============================================================
REM  اجرای کتابخانه در حالت توسعه (بدون ساخت EXE)
REM  از طریق خودِ launcher.py اجرا می‌شود:
REM   - مرورگر خودکار باز می‌شود
REM   - دیتابیس و مایگریشن‌ها خودکار آماده می‌شوند
REM  ترجیحاً با pythonw اجرا می‌شود تا پنجرهٔ کنسول باز نشود.
REM  اگر pythonw در دسترس نبود، نسخهٔ کنسولی:
REM     %~dp0.venv\Scripts\python.exe launcher.py
REM ============================================================
cd /d "%~dp0"

if exist "%~dp0.venv\Scripts\pythonw.exe" (
  start "" "%~dp0.venv\Scripts\pythonw.exe" launcher.py
) else (
  echo [هشدار] pythonw.exe یافت نشد؛ با کنسول اجرا می‌شود.
  "%~dp0.venv\Scripts\python.exe" launcher.py
)
