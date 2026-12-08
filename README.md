# News Report Management System (Flask + MySQL)

## Run it (Windows)
1. Install Python 3 (tick "Add Python to PATH") and MySQL (remember the root password).
2. Open `config.py` and type your MySQL password in `DB_PASSWORD = ""`.
3. Open a terminal / Command Prompt in this folder and run:
       pip install -r requirements.txt
       python init_db.py
       python app.py
4. Open http://127.0.0.1:5000        (readers)
   Open http://127.0.0.1:5000/admin/login   (admin: admin / admin123)

## Files
- app.py            all routes (login, news CRUD, categories, reader pages)
- init_db.py        creates database + tables (admin, category, news) + default data
- config.py         database settings
- templates/        HTML pages (Jinja2)    static/style.css   styling
- static/uploads/   uploaded news images
