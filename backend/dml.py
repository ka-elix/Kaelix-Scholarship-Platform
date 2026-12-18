import bcrypt
from database import get_connection


def insert_row(table_name: str, **data) -> dict:
    if "password" in data:
        pw = data.pop("password")
        data["password_hash"] = bcrypt.hashpw(
            pw.encode(), bcrypt.gensalt()
        ).decode()

    columns = list(data.keys())
    placeholders = ["%s"] * len(columns)
    sql = (
        f"INSERT INTO {table_name} ({', '.join(columns)}) "
        f"VALUES ({', '.join(placeholders)})"
    )
    values = [data[c] for c in columns]

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, values)
            return {"inserted_id": cur.lastrowid}
    finally:
        conn.close()


def select_rows(table_name: str, **filters) -> list[dict]:
    sql = f"SELECT * FROM {table_name}"
    values = []
    if filters:
        clauses = [f"{col} = %s" for col in filters]
        sql += " WHERE " + " AND ".join(clauses)
        values = list(filters.values())

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, values)
            return cur.fetchall()
    finally:
        conn.close()


def update_row(table_name: str, id: int, **updates) -> dict:
    if not updates:
        return {"updated_rows": 0}

    set_clause = ", ".join(f"{col} = %s" for col in updates)
    sql = f"UPDATE {table_name} SET {set_clause} WHERE id = %s"
    values = list(updates.values()) + [id]

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, values)
            return {"updated_rows": cur.rowcount}
    finally:
        conn.close()


def delete_rows(table_name: str, **filters) -> dict:
    if not filters:
        raise ValueError("delete_rows requires at least one filter")

    clauses = [f"{col} = %s" for col in filters]
    sql = f"DELETE FROM {table_name} WHERE " + " AND ".join(clauses)
    values = list(filters.values())

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, values)
            return {"deleted_rows": cur.rowcount}
    finally:
        conn.close()


def verify_login(email: str, password: str) -> dict | None:
    rows = select_rows("users", email=email)
    if not rows:
        return None
    user = rows[0]
    if bcrypt.checkpw(password.encode(), user["password_hash"].encode()):
        return {"id": user["id"], "name": user["name"], "email": user["email"]}
    return None