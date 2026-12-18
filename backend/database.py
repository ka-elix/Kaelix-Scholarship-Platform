import os
import pymysql
from pymysql.cursors import DictCursor
from dbutils.pooled_db import PooledDB
from dotenv import load_dotenv

load_dotenv()

_ssl = {"ca": os.getenv("DB_SSL_CA")} if os.getenv("DB_SSL_CA") else {"ssl": {}}

POOL = PooledDB(
    creator=pymysql,
    maxconnections=5,
    mincached=1,
    blocking=True,
    ping=1,
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", 3306)),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME"),
    ssl=_ssl,
    cursorclass=DictCursor,
    autocommit=True,
)

def get_connection():
    return POOL.connection()