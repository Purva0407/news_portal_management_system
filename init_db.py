"""Run once:  python init_db.py
Creates the database, the 3 tables from the SRS (admin, category, news),
a default admin user and 5 default categories."""
import pymysql
from werkzeug.security import generate_password_hash
import config

conn = pymysql.connect(host=config.DB_HOST, user=config.DB_USER,
                       password=config.DB_PASSWORD, charset="utf8mb4")
cur = conn.cursor()
cur.execute(f"CREATE DATABASE IF NOT EXISTS {config.DB_NAME} CHARACTER SET utf8mb4")
cur.execute(f"USE {config.DB_NAME}")

cur.execute("""
CREATE TABLE IF NOT EXISTS admin (
    admin_id  INT AUTO_INCREMENT PRIMARY KEY,
    username  VARCHAR(50)  NOT NULL UNIQUE,
    password  VARCHAR(255) NOT NULL
)""")

cur.execute("""
CREATE TABLE IF NOT EXISTS category (
    category_id   INT AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL UNIQUE
)""")

cur.execute("""
CREATE TABLE IF NOT EXISTS news (
    news_id          INT AUTO_INCREMENT PRIMARY KEY,
    title            VARCHAR(255) NOT NULL,
    content          TEXT NOT NULL,
    category_id      INT NULL,
    publication_date DATETIME NOT NULL,
    status           VARCHAR(20) NOT NULL DEFAULT 'published',
    image_path       VARCHAR(255) NULL,
    FOREIGN KEY (category_id) REFERENCES category(category_id) ON DELETE SET NULL
)""")

cur.execute("SELECT COUNT(*) FROM admin WHERE username=%s", (config.ADMIN_USERNAME,))
if cur.fetchone()[0] == 0:
    cur.execute("INSERT INTO admin (username, password) VALUES (%s, %s)",
                (config.ADMIN_USERNAME, generate_password_hash(config.ADMIN_PASSWORD)))

for name in ["Politics", "Sports", "Technology", "Entertainment", "Business"]:
    cur.execute("INSERT IGNORE INTO category (category_name) VALUES (%s)", (name,))

conn.commit()
conn.close()
print("Database ready!  Admin login ->", config.ADMIN_USERNAME, "/", config.ADMIN_PASSWORD)
