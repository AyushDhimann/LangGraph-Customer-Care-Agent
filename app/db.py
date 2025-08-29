from __future__ import annotations

import os
import random
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.getenv("DB_PATH", "data/app.db")

SCHEMA_SQL = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number TEXT UNIQUE NOT NULL,
    customer_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'NEW',
    item TEXT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id TEXT UNIQUE NOT NULL,
    order_number TEXT,
    customer_id INTEGER,
    status TEXT NOT NULL DEFAULT 'OPEN',
    priority TEXT NOT NULL DEFAULT 'medium',
    remarks TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id TEXT NOT NULL,
    channel TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
"""


SEED_ITEMS = [
    "Wireless Headphones",
    "USB-C Charger",
    "Gaming Mouse",
    "Mechanical Keyboard",
    "4K Monitor",
    "External SSD 1TB",
    "Bluetooth Speaker",
    "Webcam 1080p",
    "Smartwatch",
    "Noise Cancelling Earbuds",
]


def get_conn() -> sqlite3.Connection:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


def seed_if_empty() -> None:
    conn = get_conn()
    try:
        cur = conn.execute("SELECT COUNT(1) AS c FROM customers")
        count = cur.fetchone()[0]
        if count >= 20:
            return

        # Seed 20 customers
        customers: List[Tuple[str, str]] = []
        for i in range(1, 21):
            name = f"Customer {i:02d}"
            email = f"customer{i:02d}@example.com"
            customers.append((name, email))
        conn.executemany("INSERT INTO customers(name, email) VALUES (?, ?)", customers)

        # Fetch inserted customer ids
        cur = conn.execute("SELECT id, email FROM customers")
        id_by_email = {row[1]: row[0] for row in cur.fetchall()}

        # Seed ~2 orders per customer
        orders: List[Tuple[str, int, str, str]] = []
        for email, cid in id_by_email.items():
            num_orders = 2
            for _ in range(num_orders):
                order_number = str(random.randint(10000, 99999))
                item = random.choice(SEED_ITEMS)
                status = random.choice(["NEW", "PROCESSING", "SHIPPED", "DELIVERED"])
                orders.append((order_number, cid, status, item))
        conn.executemany(
            "INSERT INTO orders(order_number, customer_id, status, item) VALUES (?, ?, ?, ?)",
            orders,
        )

        # Seed a few tickets linked to orders
        cur = conn.execute("SELECT order_number, customer_id FROM orders ORDER BY RANDOM() LIMIT 15")
        tickets_data: List[Tuple[str, str, int, str]] = []
        for idx, row in enumerate(cur.fetchall(), start=1):
            ticket_id = f"TCK-SEED-{idx:04d}"
            priority = random.choice(["low", "medium", "high"])
            tickets_data.append((ticket_id, row[0], row[1], priority))
        conn.executemany(
            "INSERT INTO tickets(ticket_id, order_number, customer_id, status, priority) VALUES (?, ?, ?, 'OPEN', ?)",
            tickets_data,
        )
        conn.commit()
    finally:
        conn.close()


# --- Query Helpers ---

def find_customer_by_email(email: str) -> Optional[Dict[str, Any]]:
    conn = get_conn()
    try:
        cur = conn.execute("SELECT * FROM customers WHERE email = ?", (email,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def find_order_by_number(order_number: str) -> Optional[Dict[str, Any]]:
    conn = get_conn()
    try:
        cur = conn.execute(
            "SELECT o.*, c.name AS customer_name, c.email AS customer_email FROM orders o JOIN customers c ON c.id = o.customer_id WHERE o.order_number = ?",
            (order_number,),
        )
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def count_tickets_for_customer(customer_id: int) -> int:
    conn = get_conn()
    try:
        cur = conn.execute("SELECT COUNT(1) FROM tickets WHERE customer_id = ?", (customer_id,))
        return int(cur.fetchone()[0])
    finally:
        conn.close()


def upsert_ticket(ticket_id: str, order_number: Optional[str], customer_id: Optional[int], status: str, priority: str, remarks: Optional[str] = None) -> None:
    conn = get_conn()
    try:
        cur = conn.execute("SELECT id FROM tickets WHERE ticket_id = ?", (ticket_id,))
        exists = cur.fetchone()
        if exists:
            conn.execute(
                "UPDATE tickets SET order_number = COALESCE(?, order_number), customer_id = COALESCE(?, customer_id), status = ?, priority = ?, remarks = COALESCE(?, remarks), updated_at = CURRENT_TIMESTAMP WHERE ticket_id = ?",
                (order_number, customer_id, status, priority, remarks, ticket_id),
            )
        else:
            conn.execute(
                "INSERT INTO tickets(ticket_id, order_number, customer_id, status, priority, remarks) VALUES (?, ?, ?, ?, ?, ?)",
                (ticket_id, order_number, customer_id, status, priority, remarks),
            )
        conn.commit()
    finally:
        conn.close()


def close_ticket(ticket_id: str) -> None:
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE tickets SET status = 'CLOSED', updated_at = CURRENT_TIMESTAMP WHERE ticket_id = ?",
            (ticket_id,),
        )
        conn.commit()
    finally:
        conn.close()


def create_notification(ticket_id: str, channel: str, message: str) -> None:
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO notifications(ticket_id, channel, message, status) VALUES (?, ?, ?, 'sent')",
            (ticket_id, channel, message),
        )
        conn.commit()
    finally:
        conn.close()
