import sqlite3
from pathlib import Path
import pandas as pd
import numpy as np


PROD_DB = Path("./prod.db").resolve()


def create_tables(conn: sqlite3.Connection):
    cur = conn.cursor()

    # Enforce foreign key constraints
    cur.execute("PRAGMA foreign_keys = ON;")

    # Drop if exists (for repeatability)
    cur.execute("DROP TABLE IF EXISTS `order`")
    cur.execute("DROP TABLE IF EXISTS customer")
    cur.execute("DROP TABLE IF EXISTS store")

    # STORE (15 columns)
    cur.execute("""
    CREATE TABLE store (
        store_id INTEGER PRIMARY KEY,
        store_name TEXT NOT NULL,
        region TEXT,
        city TEXT,
        state TEXT,
        country TEXT,
        open_date TEXT,
        store_type TEXT,
        is_active INTEGER,
        area_sqft REAL,
        num_employees INTEGER,
        avg_monthly_sales REAL,
        rating REAL,
        timezone TEXT,
        created_at TEXT
    )
    """)

    # CUSTOMER (15 columns, FK to store)
    cur.execute("""
    CREATE TABLE customer (
        customer_id INTEGER PRIMARY KEY,
        first_name TEXT,
        last_name TEXT,
        email TEXT,
        phone TEXT,
        gender TEXT,
        birth_date TEXT,
        signup_date TEXT,
        is_active INTEGER,
        segment TEXT,
        city TEXT,
        state TEXT,
        country TEXT,
        lifetime_value REAL,
        preferred_store_id INTEGER,
        FOREIGN KEY (preferred_store_id) REFERENCES store(store_id)
    )
    """)

    # ORDER (15 columns, FK to customer & store)
    cur.execute("""
    CREATE TABLE `order` (
        order_id INTEGER PRIMARY KEY,
        customer_id INTEGER,
        store_id INTEGER,
        order_date TEXT,
        shipment_date TEXT,
        status TEXT,
        payment_method TEXT,
        currency TEXT,
        order_amount REAL,
        discount_pct REAL,
        tax_amount REAL,
        total_amount REAL,
        is_fraud INTEGER,
        channel TEXT,
        created_at TEXT,
        FOREIGN KEY (customer_id) REFERENCES customer(customer_id),
        FOREIGN KEY (store_id) REFERENCES store(store_id)
    )
    """)

    conn.commit()


def seed_store(conn: sqlite3.Connection, n: int = 1000):
    rng = np.random.default_rng(123)

    store_id = np.arange(1, n + 1)
    store_name = [f"Store {i}" for i in store_id]
    region = rng.choice(["NORTH", "SOUTH", "EAST", "WEST", "CENTRAL"], size=n)
    city = rng.choice(["Mumbai", "Delhi", "Bangalore", "Hyderabad", "Pune", "Kolkata"], size=n)
    state = rng.choice(["MH", "DL", "KA", "TS", "TN", "WB"], size=n)
    country = ["IN"] * n
    open_date = pd.date_range("2015-01-01", periods=n, freq="7D").astype(str)
    store_type = rng.choice(["MALL", "STANDALONE", "FRANCHISE"], size=n, p=[0.3, 0.5, 0.2])
    is_active = rng.choice([1, 0], size=n, p=[0.85, 0.15])
    area_sqft = rng.normal(5000, 1500, n)
    num_employees = rng.integers(5, 200, size=n)
    avg_monthly_sales = rng.normal(250000, 90000, n)
    rating = np.clip(rng.normal(4.0, 0.5, n), 1.0, 5.0)
    timezone = rng.choice(["Asia/Kolkata", "Asia/Dubai", "Asia/Singapore"], size=n, p=[0.8, 0.1, 0.1])
    created_at = pd.date_range("2024-01-01", periods=n, freq="15D").astype(str)

    df = pd.DataFrame({
        "store_id": store_id,
        "store_name": store_name,
        "region": region,
        "city": city,
        "state": state,
        "country": country,
        "open_date": open_date,
        "store_type": store_type,
        "is_active": is_active,
        "area_sqft": area_sqft,
        "num_employees": num_employees,
        "avg_monthly_sales": avg_monthly_sales,
        "rating": rating,
        "timezone": timezone,
        "created_at": created_at,
    })

    # Dirty data & outliers (no FK issues)
    df.loc[::60, "rating"] = 7.5                 # impossible rating
    df.loc[::70, "avg_monthly_sales"] = -50000   # negative sales
    df.loc[::80, "num_employees"] = -10          # negative employees
    df.loc[::90, "region"] = None                # null region
    df.loc[::50, "area_sqft"] = 100000           # huge area outlier
    df.loc[::50, "avg_monthly_sales"] = 5000000  # huge sales outlier
    df.loc[::55, "timezone"] = "INVALID_TZ"      # invalid timezone

    df.to_sql("store", conn, if_exists="append", index=False)
    print(f"Seeded store with {len(df)} rows.")


def seed_customer(conn: sqlite3.Connection, n: int = 1000):
    rng = np.random.default_rng(42)

    customer_id = np.arange(1, n + 1)
    first_name = [f"First{i}" for i in customer_id]
    last_name = [f"Last{i}" for i in customer_id]
    email = [f"user{i}@example.com" for i in customer_id]
    phone = [f"+91-9{str(i).zfill(9)}" for i in customer_id]
    gender = rng.choice(["M", "F", "O"], size=n, p=[0.48, 0.48, 0.04])
    birth_date = pd.date_range("1970-01-01", periods=n, freq="30D").astype(str)
    signup_date = pd.date_range("2022-01-01", periods=n, freq="D").astype(str)
    is_active = rng.choice([1, 0], size=n, p=[0.8, 0.2])
    segment = rng.choice(["BRONZE", "SILVER", "GOLD", "PLATINUM"], size=n, p=[0.4, 0.35, 0.2, 0.05])
    city = rng.choice(["Mumbai", "Delhi", "Bangalore", "Chennai", "Pune"], size=n)
    state = rng.choice(["MH", "DL", "KA", "TN"], size=n)
    country = ["IN"] * n
    lifetime_value = np.abs(rng.normal(50000, 20000, n))
    preferred_store_id = rng.integers(1, 1000 + 1, size=n)

    df = pd.DataFrame({
        "customer_id": customer_id,
        "first_name": first_name,
        "last_name": last_name,
        "email": email,
        "phone": phone,
        "gender": gender,
        "birth_date": birth_date,
        "signup_date": signup_date,
        "is_active": is_active,
        "segment": segment,
        "city": city,
        "state": state,
        "country": country,
        "lifetime_value": lifetime_value,
        "preferred_store_id": preferred_store_id,
    })

    # Dirty data & outliers (FK kept valid or nullable)
    df.loc[::40, "email"] = "not-an-email"
    df.loc[::55, "phone"] = "12345"
    df.loc[::60, "gender"] = "UNKNOWN"
    df.loc[::70, "segment"] = "UNKNOWN_SEGMENT"
    df.loc[::50, "lifetime_value"] = -9999
    df.loc[::45, "preferred_store_id"] = None   # allowed, no FK violation

    df.to_sql("customer", conn, if_exists="append", index=False)
    print(f"Seeded customer with {len(df)} rows.")


def seed_order(conn: sqlite3.Connection, n: int = 1000):
    rng = np.random.default_rng(999)

    max_customer_id = 1000
    max_store_id = 1000

    order_id = np.arange(1, n + 1)
    customer_id = rng.integers(1, max_customer_id + 1, size=n)
    store_id = rng.integers(1, max_store_id + 1, size=n)

    order_date = pd.date_range("2024-01-01", periods=n, freq="h").astype(str)
    shipment_date = pd.date_range("2024-01-02", periods=n, freq="h").astype(str)
    status = rng.choice(
        ["CREATED", "CONFIRMED", "SHIPPED", "DELIVERED", "CANCELLED"],
        size=n,
        p=[0.15, 0.2, 0.25, 0.3, 0.1],
    )
    payment_method = rng.choice(
        ["CARD", "UPI", "NETBANKING", "COD"],
        size=n,
        p=[0.4, 0.3, 0.15, 0.15],
    )
    currency = ["INR"] * n
    order_amount = rng.normal(2000, 700, n)
    discount_pct = np.clip(rng.normal(10, 5, n), 0, 80)
    tax_amount = order_amount * 0.18
    total_amount = order_amount + tax_amount
    is_fraud = rng.choice([0, 1], size=n, p=[0.97, 0.03])
    channel = rng.choice(["ONLINE", "STORE", "MOBILE_APP"], size=n, p=[0.5, 0.3, 0.2])
    created_at = pd.date_range("2024-02-01", periods=n, freq="h").astype(str)

    df = pd.DataFrame({
        "order_id": order_id,
        "customer_id": customer_id,
        "store_id": store_id,
        "order_date": order_date,
        "shipment_date": shipment_date,
        "status": status,
        "payment_method": payment_method,
        "currency": currency,
        "order_amount": order_amount,
        "discount_pct": discount_pct,
        "tax_amount": tax_amount,
        "total_amount": total_amount,
        "is_fraud": is_fraud,
        "channel": channel,
        "created_at": created_at,
    })

    # Dirty data & outliers (but keep FK ranges valid)
    df.loc[::40, "currency"] = "XXX"
    df.loc[::50, "order_amount"] = -9999
    df.loc[::60, "status"] = "UNKNOWN_STATUS"
    df.loc[::70, "discount_pct"] = 150
    df.loc[::80, "is_fraud"] = 2

    df.loc[::30, "order_amount"] = 1000000
    df.loc[::30, "tax_amount"] = df.loc[::30, "order_amount"] * 0.5
    df.loc[::30, "total_amount"] = (
        df.loc[::30, "order_amount"]
        + df.loc[::30, "tax_amount"]
    )

    df.to_sql("order", conn, if_exists="append", index=False)
    print(f"Seeded order with {len(df)} rows.")


def main():
    conn = sqlite3.connect(str(PROD_DB))
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        create_tables(conn)
        seed_store(conn, 1000)
        seed_customer(conn, 1000)
        seed_order(conn, 1000)
        conn.commit()
        print(f"Prod DB created at: {PROD_DB}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
