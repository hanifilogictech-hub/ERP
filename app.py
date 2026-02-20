import os
import random
import sqlite3
import sys
import math
from datetime import date, timedelta

from django.conf import settings
from django.core.management import execute_from_command_line
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import path

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "erp.db")

if not settings.configured:
    settings.configure(
        DEBUG=True,
        SECRET_KEY="dev-only-secret-key-change-me",
        ROOT_URLCONF=__name__,
        ALLOWED_HOSTS=["*"],
        INSTALLED_APPS=[
            "django.contrib.contenttypes",
            "django.contrib.staticfiles",
        ],
        MIDDLEWARE=[],
        TEMPLATES=[
            {
                "BACKEND": "django.template.backends.django.DjangoTemplates",
                "DIRS": [os.path.join(BASE_DIR, "template")],
                "APP_DIRS": True,
                "OPTIONS": {
                    "context_processors": [
                        "django.template.context_processors.request",
                    ]
                },
            }
        ],
        STATIC_URL="/static/",
        STATICFILES_DIRS=[os.path.join(BASE_DIR, "static")],
    )


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def scalar(conn, query, params=()):
    row = conn.execute(query, params).fetchone()
    if not row:
        return 0
    val = row[0]
    return 0 if val is None else val


def row_dicts(rows):
    return [dict(r) for r in rows]


def create_schema(conn):
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS purchase_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_no TEXT NOT NULL,
            order_date TEXT NOT NULL,
            invoice_no TEXT NOT NULL,
            supplier TEXT NOT NULL,
            amount REAL NOT NULL,
            paid_amount REAL NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS sales_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_no TEXT NOT NULL,
            order_date TEXT NOT NULL,
            invoice_no TEXT NOT NULL,
            customer TEXT NOT NULL,
            amount REAL NOT NULL,
            paid_amount REAL NOT NULL DEFAULT 0,
            salesman TEXT NOT NULL DEFAULT 'Salesman 1'
        );

        CREATE TABLE IF NOT EXISTS purchase_invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_no TEXT NOT NULL,
            invoice_date TEXT NOT NULL,
            supplier TEXT NOT NULL,
            total_amount REAL NOT NULL,
            paid_amount REAL NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS sales_invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_no TEXT NOT NULL,
            invoice_date TEXT NOT NULL,
            customer TEXT NOT NULL,
            total_amount REAL NOT NULL,
            paid_amount REAL NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT NOT NULL,
            department TEXT NOT NULL,
            category TEXT NOT NULL,
            cost_price REAL NOT NULL,
            sell_price REAL NOT NULL,
            stock_qty INTEGER NOT NULL,
            reorder_qty INTEGER NOT NULL DEFAULT 10
        );

        CREATE TABLE IF NOT EXISTS sales_order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sales_order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            qty INTEGER NOT NULL,
            amount REAL NOT NULL,
            FOREIGN KEY (sales_order_id) REFERENCES sales_orders(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        );
        """
    )


def seed_data(conn):
    if scalar(conn, "SELECT COUNT(*) FROM sales_orders") > 0:
        return

    random.seed(42)
    suppliers = ["Royal Fabric", "Metro Stitch", "Fine Cotton", "Premium Threads"]
    customers = ["Customer A", "Customer B", "Customer C", "Customer D", "CASH"]
    salesmen = ["Arun", "Maya", "Ravi", "Nisha"]

    product_seed = [
        ("Formal Shirt", "Shirts", "Formal", 450, 850, 90, 20),
        ("Casual Shirt", "Shirts", "Casual", 380, 760, 120, 25),
        ("Denim Pant", "Pants", "Denim", 520, 980, 75, 18),
        ("Cotton Pant", "Pants", "Cotton", 460, 920, 65, 18),
        ("Leather Belt", "Accessories", "Belts", 180, 420, 40, 15),
        ("Tie", "Accessories", "Ties", 90, 240, 55, 15),
        ("Kurta", "Ethnic", "Men Ethnic", 500, 1100, 45, 12),
        ("Jacket", "Outerwear", "Winter", 900, 1800, 30, 10),
    ]
    conn.executemany(
        """
        INSERT INTO products(product_name, department, category, cost_price, sell_price, stock_qty, reorder_qty)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        product_seed,
    )

    product_rows = row_dicts(conn.execute("SELECT id, sell_price, cost_price FROM products").fetchall())
    today = date.today()

    for day_offset in range(120):
        d = today - timedelta(days=119 - day_offset)
        day_str = d.isoformat()

        sales_count = random.randint(1, 3) if d.weekday() < 6 else random.randint(0, 1)
        for i in range(sales_count):
            amount = random.randint(1200, 16000)
            invoice_no = f"SI{d.strftime('%Y%m%d')}{i + 1:02d}"
            order_no = f"SO-{d.strftime('%m%d')}-{i + 1:02d}"
            customer = random.choice(customers)
            paid = round(amount * random.uniform(0.55, 1.0), 2)
            salesman = random.choice(salesmen)

            cur = conn.execute(
                """
                INSERT INTO sales_orders(order_no, order_date, invoice_no, customer, amount, paid_amount, salesman)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (order_no, day_str, invoice_no, customer, amount, paid, salesman),
            )
            order_id = cur.lastrowid

            conn.execute(
                """
                INSERT INTO sales_invoices(invoice_no, invoice_date, customer, total_amount, paid_amount)
                VALUES (?, ?, ?, ?, ?)
                """,
                (invoice_no, day_str, customer, amount, paid),
            )

            for _ in range(random.randint(1, 3)):
                p = random.choice(product_rows)
                qty = random.randint(1, 5)
                item_amount = round(qty * p["sell_price"], 2)
                conn.execute(
                    """
                    INSERT INTO sales_order_items(sales_order_id, product_id, qty, amount)
                    VALUES (?, ?, ?, ?)
                    """,
                    (order_id, p["id"], qty, item_amount),
                )

        purchase_count = random.randint(0, 2)
        for i in range(purchase_count):
            amount = random.randint(900, 14000)
            invoice_no = f"PI{d.strftime('%Y%m%d')}{i + 1:02d}"
            order_no = f"PO-{d.strftime('%m%d')}-{i + 1:02d}"
            supplier = random.choice(suppliers)
            paid = round(amount * random.uniform(0.5, 1.0), 2)

            conn.execute(
                """
                INSERT INTO purchase_orders(order_no, order_date, invoice_no, supplier, amount, paid_amount)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (order_no, day_str, invoice_no, supplier, amount, paid),
            )

            conn.execute(
                """
                INSERT INTO purchase_invoices(invoice_no, invoice_date, supplier, total_amount, paid_amount)
                VALUES (?, ?, ?, ?, ?)
                """,
                (invoice_no, day_str, supplier, amount, paid),
            )

    conn.commit()


def init_db():
    with get_conn() as conn:
        create_schema(conn)
        seed_data(conn)


def month_range(today, offset):
    total_month = (today.year * 12 + today.month - 1) - offset
    year = total_month // 12
    month = total_month % 12 + 1
    start = date(year, month, 1)
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    return start, next_month - timedelta(days=1)


def _fmt_tick(value):
    if value >= 100000:
        return f"{value/100000:.1f}L"
    if value >= 1000:
        return f"{value/1000:.0f}K"
    return str(int(round(value)))


def build_chart(labels, values, steps=6):
    max_val = max(values) if values else 0
    if max_val <= 0:
        y_max = float(steps)
    else:
        step_value = max(1, math.ceil(max_val / steps))
        y_max = step_value * steps

    points = []
    for label, value in zip(labels, values):
        points.append(
            {
                "label": label,
                "value": value,
                "height": round((value / y_max) * 100, 2),
            }
        )

    y_ticks = []
    for i in range(steps, -1, -1):
        y_ticks.append(_fmt_tick((y_max / steps) * i))

    return {"points": points, "y_ticks": y_ticks}


def dashboard_data():
    init_db()
    today = date.today()
    yesterday = today - timedelta(days=1)
    start_week = today - timedelta(days=today.weekday())

    with get_conn() as conn:
        total_sales_today = scalar(conn, "SELECT SUM(total_amount) FROM sales_invoices WHERE invoice_date=?", (today.isoformat(),))
        sold_yesterday = scalar(conn, "SELECT SUM(total_amount) FROM sales_invoices WHERE invoice_date=?", (yesterday.isoformat(),))
        purchases_today = scalar(conn, "SELECT SUM(total_amount) FROM purchase_invoices WHERE invoice_date=?", (today.isoformat(),))
        due_amount = scalar(conn, "SELECT SUM(total_amount - paid_amount) FROM sales_invoices")
        stock_value = scalar(conn, "SELECT SUM(stock_qty * cost_price) FROM products")
        total_sales = scalar(conn, "SELECT SUM(total_amount) FROM sales_invoices")
        total_purchase = scalar(conn, "SELECT SUM(total_amount) FROM purchase_invoices")
        profit_total = total_sales - total_purchase

        this_month_start, this_month_end = month_range(today, 0)
        prev_month_start, prev_month_end = month_range(today, 1)
        this_month_sales = scalar(
            conn,
            "SELECT SUM(total_amount) FROM sales_invoices WHERE invoice_date BETWEEN ? AND ?",
            (this_month_start.isoformat(), this_month_end.isoformat()),
        )
        prev_month_sales = scalar(
            conn,
            "SELECT SUM(total_amount) FROM sales_invoices WHERE invoice_date BETWEEN ? AND ?",
            (prev_month_start.isoformat(), prev_month_end.isoformat()),
        )
        growth_note = "Business is growing" if this_month_sales >= prev_month_sales else "Watch revenue trend"

        recent_purchase_orders = row_dicts(
            conn.execute(
                """
                SELECT order_no, strftime('%d-%m-%Y', order_date) AS order_date, invoice_no, supplier, amount
                FROM purchase_orders
                ORDER BY order_date DESC, id DESC
                LIMIT 5
                """
            ).fetchall()
        )
        recent_sales_orders = row_dicts(
            conn.execute(
                """
                SELECT order_no, strftime('%d-%m-%Y', order_date) AS order_date, invoice_no, customer, amount
                FROM sales_orders
                ORDER BY order_date DESC, id DESC
                LIMIT 5
                """
            ).fetchall()
        )
        recent_purchase_invoices = row_dicts(
            conn.execute(
                """
                SELECT invoice_no, strftime('%d-%m-%Y', invoice_date) AS invoice_date, supplier, total_amount
                FROM purchase_invoices
                ORDER BY invoice_date DESC, id DESC
                LIMIT 5
                """
            ).fetchall()
        )
        recent_sales_invoices = row_dicts(
            conn.execute(
                """
                SELECT invoice_no, strftime('%d-%m-%Y', invoice_date) AS invoice_date, customer, total_amount
                FROM sales_invoices
                ORDER BY invoice_date DESC, id DESC
                LIMIT 5
                """
            ).fetchall()
        )

        purchase_total = scalar(conn, "SELECT SUM(total_amount) FROM purchase_invoices")
        purchase_paid = scalar(conn, "SELECT SUM(paid_amount) FROM purchase_invoices")
        sales_total = scalar(conn, "SELECT SUM(total_amount) FROM sales_invoices")
        sales_paid = scalar(conn, "SELECT SUM(paid_amount) FROM sales_invoices")

        weekly_sales = []
        for i in range(7):
            d = start_week + timedelta(days=i)
            d_prev = d - timedelta(days=7)
            cur_val = scalar(conn, "SELECT SUM(total_amount) FROM sales_invoices WHERE invoice_date=?", (d.isoformat(),))
            prev_val = scalar(conn, "SELECT SUM(total_amount) FROM sales_invoices WHERE invoice_date=?", (d_prev.isoformat(),))
            weekly_sales.append(
                {
                    "day": d.strftime("%A"),
                    "current": cur_val,
                    "last": prev_val,
                    "diff": cur_val - prev_val,
                }
            )

        week_labels, week_values = [], []
        for i in range(11, -1, -1):
            ws = start_week - timedelta(weeks=i)
            we = ws + timedelta(days=6)
            val = scalar(
                conn,
                "SELECT SUM(total_amount) FROM sales_invoices WHERE invoice_date BETWEEN ? AND ?",
                (ws.isoformat(), we.isoformat()),
            )
            week_labels.append(f"W{ws.isocalendar().week}")
            week_values.append(val)

        month_labels, month_values = [], []
        for i in range(11, -1, -1):
            ms, me = month_range(today, i)
            val = scalar(
                conn,
                "SELECT SUM(total_amount) FROM sales_invoices WHERE invoice_date BETWEEN ? AND ?",
                (ms.isoformat(), me.isoformat()),
            )
            month_labels.append(ms.strftime("%b %Y"))
            month_values.append(val)

        day_labels, day_values, profit_labels, profit_values = [], [], [], []
        for i in range(29, -1, -1):
            d = today - timedelta(days=i)
            sales_val = scalar(conn, "SELECT SUM(total_amount) FROM sales_invoices WHERE invoice_date=?", (d.isoformat(),))
            purch_val = scalar(conn, "SELECT SUM(total_amount) FROM purchase_invoices WHERE invoice_date=?", (d.isoformat(),))
            day_labels.append(d.strftime("%a %m/%d"))
            day_values.append(sales_val)
            profit_labels.append(d.strftime("%a %m/%d"))
            profit_values.append(max(sales_val - purch_val, 0))

        total_bills = scalar(conn, "SELECT COUNT(*) FROM sales_invoices")
        total_items = scalar(conn, "SELECT SUM(qty) FROM sales_order_items")
        total_cost = scalar(
            conn,
            """
            SELECT SUM(soi.qty * p.cost_price)
            FROM sales_order_items soi
            JOIN products p ON p.id = soi.product_id
            """,
        )
        analysis_profit = sales_total - total_cost
        avg_bill = sales_total / total_bills if total_bills else 0
        margin = (analysis_profit / sales_total * 100) if sales_total else 0

        department_sales = row_dicts(
            conn.execute(
                """
                SELECT p.department AS name, SUM(soi.amount) AS amount
                FROM sales_order_items soi
                JOIN products p ON p.id = soi.product_id
                GROUP BY p.department
                ORDER BY amount DESC
                """
            ).fetchall()
        )
        category_sales = row_dicts(
            conn.execute(
                """
                SELECT p.category AS name, SUM(soi.amount) AS amount
                FROM sales_order_items soi
                JOIN products p ON p.id = soi.product_id
                GROUP BY p.category
                ORDER BY amount DESC
                """
            ).fetchall()
        )
        popular_products = row_dicts(
            conn.execute(
                """
                SELECT p.product_name, SUM(soi.qty) AS sold_qty, SUM(soi.amount) AS amount
                FROM sales_order_items soi
                JOIN products p ON p.id = soi.product_id
                GROUP BY p.product_name
                ORDER BY sold_qty DESC
                LIMIT 8
                """
            ).fetchall()
        )
        minimum_qty = row_dicts(
            conn.execute(
                """
                SELECT product_name, stock_qty, reorder_qty, (stock_qty * cost_price) AS balance_value
                FROM products
                WHERE stock_qty <= reorder_qty
                ORDER BY stock_qty ASC
                """
            ).fetchall()
        )
        salesman_performance = row_dicts(
            conn.execute(
                """
                SELECT salesman, SUM(amount) AS amount
                FROM sales_orders
                GROUP BY salesman
                ORDER BY amount DESC
                """
            ).fetchall()
        )

    return {
        "today_display": today.strftime("%d/%m/%Y"),
        "total_sales_today": total_sales_today,
        "sold_yesterday": sold_yesterday,
        "purchases_today": purchases_today,
        "due_amount": due_amount,
        "stock_value": stock_value,
        "profit_total": profit_total,
        "growth_note": growth_note,
        "recent_purchase_orders": recent_purchase_orders,
        "recent_sales_orders": recent_sales_orders,
        "recent_purchase_invoices": recent_purchase_invoices,
        "recent_sales_invoices": recent_sales_invoices,
        "purchase_status": {
            "total": purchase_total,
            "paid": purchase_paid,
            "due": max(purchase_total - purchase_paid, 0),
        },
        "sales_status": {
            "total": sales_total,
            "paid": sales_paid,
            "due": max(sales_total - sales_paid, 0),
        },
        "weekly_sales": weekly_sales,
        "sales_30d": build_chart(day_labels, day_values),
        "sales_12w": build_chart(week_labels, week_values),
        "sales_12m": build_chart(month_labels, month_values),
        "profit_30d": build_chart(profit_labels, profit_values),
        "sales_analysis": {
            "total_sales": sales_total,
            "total_bills": total_bills,
            "total_items": total_items,
            "avg_bill": avg_bill,
            "total_cost": total_cost,
            "profit": analysis_profit,
            "margin": margin,
        },
        "department_sales": department_sales,
        "category_sales": category_sales,
        "popular_products": popular_products,
        "minimum_qty": minimum_qty,
        "salesman_performance": salesman_performance,
    }


def render_page(request, template_name, page_title, active_page, inventory_open=False, extra=None):
    context = {
        "page_title": page_title,
        "active_page": active_page,
        "inventory_open": inventory_open,
    }
    if extra:
        context.update(extra)
    return render(request, template_name, context)


def dashboard_view(request):
    return render_page(request, "dashboard.html", "Dashboard", "dashboard", extra=dashboard_data())


def inventory_view(request):
    return render_page(request, "inventory.html", "Inventory", "inventory", inventory_open=True)


def master_view(request):
    return render_page(request, "master.html", "Master", "master", inventory_open=True)


def product_view(request):
    return render_page(request, "product.html", "Product", "product", inventory_open=True)


def purchase_view(request):
    return render_page(request, "purchase.html", "Purchase", "purchase", inventory_open=True)


def sales_view(request):
    return render_page(request, "sales.html", "Sales", "sales", inventory_open=True)


def stock_view(request):
    return render_page(request, "stock.html", "Stock", "stock", inventory_open=True)


def analysis_view(request):
    return render_page(request, "analysis.html", "Analysis", "analysis", inventory_open=True)


def finance_view(request):
    return render_page(request, "finance.html", "Finance", "finance")


def settings_view(request):
    return render_page(request, "setting.html", "Settings", "dashboard")


def health_view(request):
    return HttpResponse("ok")


urlpatterns = [
    path("", dashboard_view, name="dashboard"),
    path("inventory/", inventory_view, name="inventory"),
    path("inventory/master/", master_view, name="master"),
    path("inventory/product/", product_view, name="product"),
    path("inventory/purchase/", purchase_view, name="purchase"),
    path("inventory/sales/", sales_view, name="sales"),
    path("inventory/stock/", stock_view, name="stock"),
    path("inventory/analysis/", analysis_view, name="analysis"),
    path("finance/", finance_view, name="finance"),
    path("settings/", settings_view, name="settings"),
    path("health/", health_view, name="health"),
]


if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "app")

    if len(sys.argv) == 1:
        sys.argv.append("runserver")

    execute_from_command_line(sys.argv)
