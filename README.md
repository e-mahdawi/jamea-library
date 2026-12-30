# Jamea Library

A Persian, local-first library management application built with Django and SQLite. It can run from Python on Windows or be packaged as a standalone executable.

**AI contribution:** The frontend and user interface were built by AI based on the project owner's requirements.

## Features

- Manage book titles and individual copies, including total and available inventory.
- Register temporary and permanent members.
- Issue and return books, with searchable book and member records.
- Track member deposits; the default deposit is 500 AFN.
- Use a Persian, right-to-left interface and Django's protected administration panel.
- Store application data locally in SQLite.

## Run from source (Windows)

Python must be installed. From the project folder, run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe launcher.py
```

The launcher applies database migrations and opens the application in a browser on the local computer. On first run, it creates an administrator account and writes its initial password to `FIRST_RUN_ADMIN.txt`. Change that password after signing in, then delete the file. Do not publish that file or any local database.

Run the tests with:

```powershell
.\.venv\Scripts\python.exe manage.py test
```

To build a Windows executable, run `build_exe.bat` from the project folder. The generated executable and runtime data are intentionally excluded from this source repository.

## فارسی

این پروژه یک سیستم مدیریت کتابخانه با رابط فارسی و راست‌چین است که با Django و SQLite ساخته شده و روی رایانهٔ محلی اجرا می‌شود.

**سهم هوش مصنوعی:** فرانت‌اند و رابط کاربری پروژه توسط هوش مصنوعی و بر اساس نیازمندی‌های صاحب پروژه ساخته شده است.

امکانات اصلی شامل مدیریت کتاب‌ها و نسخه‌های فیزیکی، عضویت موقت و دایمی، امانت و برگشت کتاب، جستجوی کتاب و عضو و ثبت ودیعه است. اطلاعات هر نصب به‌صورت محلی در SQLite نگهداری می‌شود.

در اولین اجرا، رمز تصادفی ادمین در فایل `FIRST_RUN_ADMIN.txt` ساخته می‌شود. پس از ورود، رمز را تغییر دهید و آن فایل را حذف کنید. دیتابیس، رمزها و فایل‌های اجرایی جزو مخزن عمومی نیستند.
