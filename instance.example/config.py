from sqlalchemy.engine import URL

SECRET_KEY = "change-me"
SQLALCHEMY_DATABASE_URI = URL.create(
    "mysql+pymysql",
    username="USER",
    password="PASSWORD",
    host="localhost",
    database="DBNAME",
    query={"charset": "utf8mb4", "unix_socket": "/var/run/mysqld/mysqld-127.33.0.2.sock"},
)
SESSION_COOKIE_SECURE = True
REMEMBER_COOKIE_SECURE = True
