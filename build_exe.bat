@echo off
REM ============================================================
REM  ساخت نسخهٔ مستقل (EXE) — کتابخانه جامعه‌الاسلام
REM  خروجی:  dist\LibraryManager\LibraryManager.exe
REM  این EXE پایتون را داخل خودش دارد؛ روی رایانهٔ ادمین
REM  نیازی به نصب پایتون یا دیتابیس نیست. فقط کل پوشهٔ
REM  dist\LibraryManager را به مشتری بدهید.
REM ============================================================
cd /d "%~dp0"

set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo [خطا] Python venv یافت نشد. این اسکریپت را داخل پوشهٔ پروژه اجرا کنید.
  pause
  exit /b 1
)

echo.
echo [1/3] بررسی PyInstaller...
"%PY%" -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
  echo PyInstaller وجود ندارد؛ در حال نصب در محیط مجازی...
  "%PY%" -m pip install --quiet --upgrade pyinstaller
  if errorlevel 1 (
    echo [خطا] نصب PyInstaller ناکام بود (احتمالاً به اینترنت نیاز است).
    pause
    exit /b 1
  )
) else (
  echo PyInstaller از قبل نصب است؛ ادامه می‌دهیم.
)

echo.
echo [2/3] ساخت EXE (ممکن است چند دقیقه طول بکشد)...
"%PY%" -m PyInstaller ^
  --name LibraryManager ^
  --clean --noconfirm ^
  --noconsole ^
  --collect-all django ^
  --collect-all books ^
  --hidden-import library_project ^
  --hidden-import library_project.settings ^
  --hidden-import library_project.urls ^
  --exclude-module tkinter ^
  --exclude-module matplotlib ^
  launcher.py

if errorlevel 1 (
  echo.
  echo [خطا] ساخت EXE ناکام بود. جزئیات در بالای خروجی.
  pause
  exit /b 1
)

echo.
echo [3/3] آماده شد!
echo.
echo ============================================================
echo   خروجی:   dist\LibraryManager\LibraryManager.exe
echo   تحویل:   کل پوشهٔ dist\LibraryManager را کپی/فشرده کنید
echo   اجرا:    مشتری فقط LibraryManager.exe را دابل‌کلیک کند
echo             (مرورگر خودکار باز می‌شود؛ پایتون لازم نیست)
echo ============================================================
pause
