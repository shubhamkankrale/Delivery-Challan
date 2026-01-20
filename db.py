import pandas as pd
import pymysql

# ---------------- CONFIG ----------------
CSV_FILE = "Delivery_List.csv"   # 🔁 change to your CSV filename

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "Sam@130201",
    "database": "Delivery_challan",
    "charset": "utf8mb4",
    "autocommit": False
}
# ---------------------------------------


# -------- SAFE VALUE HANDLERS ----------
def safe_str(value):
    if pd.isna(value):
        return None
    return str(value).strip()

def safe_int(value):
    if pd.isna(value) or value == "":
        return None
    return int(float(value))
# ---------------------------------------


print("📂 Reading CSV...")
df = pd.read_csv(CSV_FILE)

print(f"✅ Rows in CSV: {len(df)}")

# MySQL connection
conn = pymysql.connect(**DB_CONFIG)
cursor = conn.cursor()

# ⚠️ srno is AUTO_INCREMENT → do not insert it
insert_sql = """
INSERT INTO list (Commidity, HSN_code, GST_Rate, Rate, UOM)
VALUES (%s, %s, %s, %s, %s)
"""

batch_size = 500
data_batch = []
inserted = 0

try:
    for _, row in df.iterrows():
        data_batch.append((
            safe_str(row.get("Commodity")),
            safe_str(row.get("HSN code")),
            safe_int(row.get("GST rate")),
            safe_int(row.get("Rate/Unit in Rs")),
            safe_str(row.get("UOM"))
        ))

        if len(data_batch) == batch_size:
            cursor.executemany(insert_sql, data_batch)
            conn.commit()
            inserted += len(data_batch)
            print(f"🟢 Inserted {inserted} rows")
            data_batch.clear()

    # Insert remaining rows
    if data_batch:
        cursor.executemany(insert_sql, data_batch)
        conn.commit()
        inserted += len(data_batch)

    print(f"\n✅ DONE. Total rows inserted: {inserted}")

except Exception as e:
    conn.rollback()
    print("\n❌ ERROR:", e)

finally:
    cursor.close()
    conn.close()
