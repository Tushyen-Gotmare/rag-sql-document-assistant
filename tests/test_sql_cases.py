"""Regression tests for SQL test cases against the real Northstar database."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

DB_PATH = Path("data/database/sql.db")


@pytest.fixture(scope="module")
def conn():
    if not DB_PATH.exists():
        pytest.skip("Database not found")
    c = sqlite3.connect(str(DB_PATH))
    c.row_factory = sqlite3.Row
    yield c
    c.close()


def test_easy_customers_and_orders(conn):
    customers = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
    orders_2025 = conn.execute(
        "SELECT COUNT(*) FROM sales_orders WHERE strftime('%Y', order_date) = '2025'"
    ).fetchone()[0]
    assert customers == 40
    assert orders_2025 == 339


def test_medium_region_net_delivered_sales(conn):
    rows = conn.execute(
        """SELECT region, SUM(quantity * unit_price_inr * (1 - discount_pct / 100.0)) AS net_sales
           FROM sales_orders
           WHERE strftime('%Y', order_date) = '2025' AND status = 'Delivered'
           GROUP BY region
           ORDER BY net_sales DESC"""
    ).fetchall()
    assert rows[0]["region"] == "North"
    # all five regions present
    assert len(rows) == 5
    # highest net sales value
    assert round(rows[0]["net_sales"], 2) == 8125942.5


def test_medium_annual_target_aggregation(conn):
    rows = conn.execute(
        "SELECT region, SUM(target_revenue_inr) AS annual_target FROM monthly_targets WHERE year = 2025 GROUP BY region"
    ).fetchall()
    assert len(rows) == 5


def test_hard_top5_customers(conn):
    rows = conn.execute(
        """SELECT c.customer_name,
                  SUM(CASE WHEN s.status='Delivered' THEN s.quantity*s.unit_price_inr*(1-s.discount_pct/100.0) ELSE 0 END) AS net_delivered_sales,
                  SUM(CASE WHEN s.status='Delivered' THEN s.quantity ELSE 0 END) AS delivered_units,
                  COUNT(DISTINCT CASE WHEN s.status='Delivered' THEN s.order_id END) AS delivered_orders,
                  SUM(CASE WHEN s.status='Cancelled' THEN 1 ELSE 0 END) AS cancelled_orders
           FROM sales_orders s JOIN customers c ON s.customer_id = c.customer_id
           WHERE strftime('%Y', s.order_date) = '2025'
           GROUP BY c.customer_id
           ORDER BY net_delivered_sales DESC LIMIT 5"""
    ).fetchall()
    expected = [
        ("SummitCare Clinics 2", 2404887.5, 66, 9, 0),
        ("Eastgate Services", 1600780.0, 43, 5, 3),
        ("Cedarline Hospitals 2", 1586241.5, 51, 6, 0),
        ("Crownstone Textiles 2", 1572070.0, 45, 7, 4),
        ("Redwood Engineering", 1525356.25, 47, 6, 1),
    ]
    assert len(rows) == 5
    for r, (name, sales, units, do, co) in zip(rows, expected):
        assert r["customer_name"] == name
        assert round(r["net_delivered_sales"], 2) == round(sales, 2)
        assert r["delivered_units"] == units
        assert r["delivered_orders"] == do
        assert r["cancelled_orders"] == co