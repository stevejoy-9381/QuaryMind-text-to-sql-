"""Reproducible data generator for Charminar Mart demo retail database.

Populates realistic retail data across 12 South Indian branches with intentional
messiness and 3 documented planted facts for evaluation ground truth.
"""

import os
import random
from datetime import date, datetime, timedelta, timezone
from typing import Any

from faker import Faker
import psycopg

# Seed for absolute reproducibility
RANDOM_SEED: int = 42
fake = Faker("en_IN")
Faker.seed(RANDOM_SEED)
random.seed(RANDOM_SEED)

START_DATE: date = date(2024, 1, 1)
END_DATE: date = date(2025, 6, 30)
TOTAL_DAYS: int = (END_DATE - START_DATE).days + 1


def get_connection_url() -> str:
    """Retrieve and format PostgreSQL connection string from environment or .env."""
    env_file = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
    if os.path.exists(env_file):
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                if "=" in line and not line.strip().startswith("#"):
                    k, v = line.strip().split("=", 1)
                    os.environ.setdefault(k, v)

    raw_url = os.getenv(
        "DATABASE_URL_DEMO",
        os.getenv(
            "DATABASE_URL_DEMO_READONLY",
            "postgresql://postgres:steve%40123joy@localhost:5433/retail_demo",
        ),
    )
    return raw_url.replace("postgresql+psycopg://", "postgresql://")


def generate_branches() -> list[dict[str, Any]]:
    """Generate 12 Charminar Mart branch locations in 4 South Indian cities."""
    # WHY: Regional distribution matches specification: Hyderabad x4, Bengaluru x3, Chennai x3, Vizag x2
    return [
        {"branch_id": 1, "name": "Charminar Mart - Banjara Hills", "city": "Hyderabad", "region": "Telangana", "opened_on": "2020-01-15", "manager_name": "Kiran Reddy"},
        {"branch_id": 2, "name": "Charminar Mart - Hitec City", "city": "Hyderabad", "region": "Telangana", "opened_on": "2020-06-20", "manager_name": "Ananya Rao"},
        {"branch_id": 3, "name": "Charminar Mart - Jubilee Hills", "city": "Hyderabad", "region": "Telangana", "opened_on": "2021-03-10", "manager_name": "Suresh Varma"},
        {"branch_id": 4, "name": "Charminar Mart - Kukatpally", "city": "Hyderabad", "region": "Telangana", "opened_on": "2021-11-05", "manager_name": "Priya Nair"},
        {"branch_id": 5, "name": "Charminar Mart - Indiranagar", "city": "Bengaluru", "region": "Karnataka", "opened_on": "2020-02-18", "manager_name": "Rajesh Hegde"},
        {"branch_id": 6, "name": "Charminar Mart - Koramangala", "city": "Bengaluru", "region": "Karnataka", "opened_on": "2020-08-14", "manager_name": "Deepa Bhat"},
        {"branch_id": 7, "name": "Charminar Mart - Whitefield", "city": "Bengaluru", "region": "Karnataka", "opened_on": "2022-01-22", "manager_name": "Vinay Kumar"},
        {"branch_id": 8, "name": "Charminar Mart - T. Nagar", "city": "Chennai", "region": "Tamil Nadu", "opened_on": "2020-04-12", "manager_name": "Karthik Subramanian"},
        {"branch_id": 9, "name": "Charminar Mart - Adyar", "city": "Chennai", "region": "Tamil Nadu", "opened_on": "2021-07-19", "manager_name": "Meenakshi Sundaram"},
        {"branch_id": 10, "name": "Charminar Mart - Anna Nagar", "city": "Chennai", "region": "Tamil Nadu", "opened_on": "2022-05-30", "manager_name": "Siddharth Raman"},
        {"branch_id": 11, "name": "Charminar Mart - MVP Colony", "city": "Vizag", "region": "Andhra Pradesh", "opened_on": "2021-09-08", "manager_name": "Venkatesh Naidu"},
        {"branch_id": 12, "name": "Charminar Mart - Gajuwaka", "city": "Vizag", "region": "Andhra Pradesh", "opened_on": "2022-08-15", "manager_name": "Lavanya Chowdary"},
    ]


def generate_categories() -> list[dict[str, Any]]:
    """Generate 8 hierarchical merchandise categories with parent relationships."""
    return [
        {"category_id": 1, "name": "Groceries & Staples", "parent_category_id": None},
        {"category_id": 2, "name": "Fresh Produce", "parent_category_id": 1},
        {"category_id": 3, "name": "Dairy & Bakery", "parent_category_id": 1},
        {"category_id": 4, "name": "Beverages & Snacks", "parent_category_id": 1},
        {"category_id": 5, "name": "Personal Care", "parent_category_id": None},
        {"category_id": 6, "name": "Home & Cleaning", "parent_category_id": None},
        {"category_id": 7, "name": "Apparel", "parent_category_id": None},
        {"category_id": 8, "name": "Electronics", "parent_category_id": None},
    ]


def generate_customers(count: int = 5000) -> list[dict[str, Any]]:
    """Generate customer profiles including intentional duplicates and nullable contacts."""
    cities = ["Hyderabad", "Bengaluru", "Chennai", "Vizag"]
    city_weights = [0.40, 0.30, 0.20, 0.10]
    segments = ["regular", "premium", "new"]
    segment_weights = [0.60, 0.20, 0.20]

    customers: list[dict[str, Any]] = []
    generated_emails: list[str] = []

    # Target 3% duplicate emails (150 customers share an email with earlier customer)
    dup_target = int(count * 0.03)

    for i in range(1, count + 1):
        full_name = fake.name()
        city = random.choices(cities, weights=city_weights)[0]
        segment = random.choices(segments, weights=segment_weights)[0]

        days_offset = random.randint(-700, TOTAL_DAYS - 30)
        signup_date = (START_DATE + timedelta(days=days_offset)).isoformat()

        # Email messiness: duplicates and nulls
        if i <= dup_target and generated_emails:
            email = random.choice(generated_emails)
        elif random.random() < 0.02:
            email = None
        else:
            domain = random.choice(["gmail.com", "yahoo.co.in", "outlook.com", "icloud.com", "charminarmart.in"])
            clean_name = full_name.lower().replace(" ", ".").replace("'", "")
            email = f"{clean_name}.{i}@{domain}"
            generated_emails.append(email)

        # 1% NULL phone numbers
        phone = None if random.random() < 0.01 else f"+91 {random.randint(60000, 99999)} {random.randint(10000, 99999)}"

        customers.append({
            "customer_id": i,
            "full_name": full_name,
            "email": email,
            "phone": phone,
            "city": city,
            "signup_date": signup_date,
            "segment": segment,
        })

    return customers


def generate_products(count: int = 300) -> list[dict[str, Any]]:
    """Generate product master catalog with prices, brands, and the Planted Fact 2 product."""
    products: list[dict[str, Any]] = []

    brands_by_cat = {
        1: ["Aashirvaad", "Fortune", "Tata Sampann", "India Gate", "Daawat"],
        2: ["FarmFresh", "Nilgiris Local", "Organic India", "Hyderabadi Harvest"],
        3: ["Amul", "Nandini", "Milky Mist", "Modern Bakery", "Britannia"],
        4: ["Tata Tea", "Bru", "Cadbury", "Haldiram", "Paper Boat"],
        5: ["Himalaya", "Patanjali", "Biotique", "Dabur", "Medimix"],
        6: ["Vim", "Surf Excel", "Lizol", "Godrej Protekt", "Comfort"],
        7: ["FabIndia", "Peter England", "Ramraj Cotton", "Zudio", "Max"],
        8: ["SoundWave", "boAt", "Noise", "Xiaomi", "Realme", "Philips"],
    }

    cat_distribution = [1] * 50 + [2] * 35 + [3] * 35 + [4] * 35 + [5] * 35 + [6] * 35 + [7] * 35 + [8] * 40

    for i in range(1, count + 1):
        cat_id = cat_distribution[i - 1]
        brand = random.choice(brands_by_cat[cat_id])
        sku = f"CM-{cat_id:02d}-{i:04d}"

        if cat_id == 8:
            unit_price = round(random.uniform(999.0, 9999.0), 2)
            cost_price = round(unit_price * random.uniform(0.65, 0.82), 2)
            name = f"{brand} {random.choice(['True Wireless Earbuds', 'Smart Fitness Band', 'Power Bank 20000mAh', 'Bluetooth Speaker', 'USB-C Fast Charger', 'Gaming Headset', '4K Streaming Stick'])}"
        elif cat_id == 7:
            unit_price = round(random.uniform(499.0, 2499.0), 2)
            cost_price = round(unit_price * random.uniform(0.50, 0.70), 2)
            name = f"{brand} {random.choice(['Cotton Kurta', 'Linen Casual Shirt', 'Slim Fit Trousers', 'Traditional Dhotis', 'Printed T-Shirt'])}"
        elif cat_id in (1, 2, 3, 4):
            unit_price = round(random.uniform(40.0, 650.0), 2)
            cost_price = round(unit_price * random.uniform(0.70, 0.88), 2)
            name = f"{brand} {random.choice(['Premium Basmati Rice 5kg', 'Whole Wheat Atta 10kg', 'Refined Sunflower Oil 1L', 'Filter Coffee Blend 500g', 'Pure Cow Ghee 500ml', 'Alphonso Mango Pack', 'Full Cream Milk 1L'])}"
        else:
            unit_price = round(random.uniform(80.0, 890.0), 2)
            cost_price = round(unit_price * random.uniform(0.55, 0.75), 2)
            name = f"{brand} {random.choice(['Herbal Face Wash', 'Neem Antiseptic Soap 4x', 'Disinfectant Surface Cleaner', 'Liquid Detergent 2L', 'Coconut Hair Oil 200ml'])}"

        # Planted Fact 2: Product ID 280 has a return rate above 30% with reason 'defective'
        if i == 280:
            sku = "ELEC-DEF-0280"
            name = "SoundWave Pulse Wireless Earbuds (Gen 1)"
            brand = "SoundWave"
            cat_id = 8
            unit_price = 1999.00
            cost_price = 1100.00

        products.append({
            "product_id": i,
            "sku": sku,
            "name": name,
            "category_id": cat_id,
            "brand": brand,
            "unit_price": unit_price,
            "cost_price": cost_price,
            "is_active": True,
        })

    return products


def generate_orders_and_related(
    customers: list[dict[str, Any]],
    products: list[dict[str, Any]],
    target_order_count: int = 40000,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Generate orders, order items, payments, and returns covering full 18-month timeline."""
    orders: list[dict[str, Any]] = []
    order_items: list[dict[str, Any]] = []
    payments: list[dict[str, Any]] = []
    returns: list[dict[str, Any]] = []

    customers_by_segment: dict[str, list[int]] = {"premium": [], "regular": [], "new": []}
    for c in customers:
        customers_by_segment[c["segment"]].append(c["customer_id"])

    electronics_product_ids = [p["product_id"] for p in products if p["category_id"] == 8]
    non_electronics_product_ids = [p["product_id"] for p in products if p["category_id"] != 8]
    products_by_id = {p["product_id"]: p for p in products}

    seg_weights = {"premium": 0.45, "regular": 0.45, "new": 0.10}

    # Pre-calculate normalized daily orders across all 547 days to guarantee exact coverage
    daily_weights: list[float] = []
    for day_idx in range(TOTAL_DAYS):
        cur_date = START_DATE + timedelta(days=day_idx)
        w = 1.0
        # Weekend peak: 1.35x
        if cur_date.weekday() in (5, 6):
            w *= 1.35
        # Diwali spike in October and November 2024: 1.50x
        if cur_date.year == 2024 and cur_date.month in (10, 11):
            w *= 1.50
        daily_weights.append(w)

    w_total = sum(daily_weights)
    daily_orders_plan = [int(round(w / w_total * target_order_count)) for w in daily_weights]

    item_id_counter = 1
    payment_id_counter = 1
    return_id_counter = 1
    order_id_counter = 1

    for day_idx, daily_count in enumerate(daily_orders_plan):
        current_date = START_DATE + timedelta(days=day_idx)
        month_str = current_date.strftime("%Y-%m")

        # Web & App channel growth over time
        progress = day_idx / TOTAL_DAYS
        store_prob = max(0.38, 0.65 - 0.27 * progress)
        app_prob = min(0.42, 0.22 + 0.20 * progress)
        web_prob = 1.0 - store_prob - app_prob

        for _ in range(daily_count):
            chosen_seg = random.choices(
                ["premium", "regular", "new"],
                weights=[seg_weights["premium"], seg_weights["regular"], seg_weights["new"]],
            )[0]
            customer_id = random.choice(customers_by_segment[chosen_seg])

            branch_id = random.choices(
                range(1, 13),
                weights=[0.11, 0.11, 0.10, 0.08, 0.10, 0.10, 0.08, 0.09, 0.08, 0.07, 0.04, 0.04],
            )[0]

            channel = random.choices(["store", "app", "web"], weights=[store_prob, app_prob, web_prob])[0]

            order_hour = random.randint(9, 21)
            order_min = random.randint(0, 59)
            order_sec = random.randint(0, 59)
            order_dt = datetime(
                current_date.year, current_date.month, current_date.day,
                order_hour, order_min, order_sec, tzinfo=timezone.utc,
            )

            # Planted Fact 3: In Bengaluru (branches 5, 6, 7), App channel has ~18% cancellation vs Store ~3%
            is_bengaluru = branch_id in (5, 6, 7)
            if is_bengaluru and channel == "app":
                status_weights = [0.03, 0.05, 0.74, 0.18]
            elif is_bengaluru and channel == "store":
                status_weights = [0.03, 0.05, 0.89, 0.03]
            else:
                status_weights = [0.04, 0.06, 0.82, 0.08]

            order_status = random.choices(
                ["placed", "shipped", "delivered", "cancelled"],
                weights=status_weights,
            )[0]

            discount_amt = round(random.choice([0.0, 0.0, 0.0, 50.0, 100.0, 150.0, 250.0]), 2)

            orders.append({
                "order_id": order_id_counter,
                "customer_id": customer_id,
                "branch_id": branch_id,
                "order_ts": order_dt.isoformat(),
                "status": order_status,
                "channel": channel,
                "discount_amt": discount_amt,
            })

            # Line items per order: average 2.25 items to achieve ~90,000 order_items
            num_items = random.choices([1, 2, 3, 4], weights=[0.25, 0.40, 0.20, 0.15])[0]

            # Planted Fact 1: In August 2024 (2024-08), Electronics is out of stock at Branches 1 & 2 in Hyderabad
            # Restricting Electronics orders there causes ~25% revenue dip for Hyderabad in 2024-08
            is_hyd_august_stockout = (month_str == "2024-08" and branch_id in (1, 2))

            order_total_gross = 0.0
            order_delivered_items: list[tuple[int, int]] = []

            for _ in range(num_items):
                if is_hyd_august_stockout:
                    chosen_prod_id = random.choice(non_electronics_product_ids)
                else:
                    chosen_prod_id = random.randint(1, len(products))

                prod = products_by_id[chosen_prod_id]
                qty = random.choices([1, 2, 3, 4, 5], weights=[0.70, 0.20, 0.05, 0.03, 0.02])[0]

                if random.random() < 0.10:
                    unit_price_at_sale = round(prod["unit_price"] * random.uniform(0.85, 0.95), 2)
                else:
                    unit_price_at_sale = prod["unit_price"]

                order_items.append({
                    "item_id": item_id_counter,
                    "order_id": order_id_counter,
                    "product_id": chosen_prod_id,
                    "qty": qty,
                    "unit_price_at_sale": unit_price_at_sale,
                })

                order_total_gross += qty * unit_price_at_sale

                if order_status == "delivered":
                    order_delivered_items.append((item_id_counter, chosen_prod_id))

                item_id_counter += 1

            # Payments Generation (2% orders have no payment row)
            has_payment = random.random() >= 0.02
            final_charge = max(0.0, order_total_gross - discount_amt)

            if has_payment and final_charge > 0:
                pay_method = random.choice(["UPI", "Credit Card", "Debit Card", "Net Banking", "Cash"])
                pay_dt = order_dt + timedelta(minutes=random.randint(1, 45))

                if order_status == "cancelled":
                    pay_status = "refunded" if random.random() < 0.60 else "failed"
                elif order_status in ("delivered", "shipped"):
                    pay_status = "paid"
                else:
                    pay_status = "paid" if random.random() < 0.90 else "failed"

                payments.append({
                    "payment_id": payment_id_counter,
                    "order_id": order_id_counter,
                    "method": pay_method,
                    "amt": round(final_charge, 2),
                    "paid_ts": pay_dt.isoformat(),
                    "status": pay_status,
                })
                payment_id_counter += 1

            # Returns Generation (Returns on ~6% of delivered items; Planted Fact 2 >30% on Product 280)
            for itm_id, prd_id in order_delivered_items:
                is_prod_280 = (prd_id == 280)

                if is_prod_280:
                    should_return = random.random() < 0.35
                    return_reason = "defective"
                else:
                    should_return = random.random() < 0.055
                    return_reason = random.choice([
                        "unwanted", "wrong_size", "quality_issue", "not_as_described", "damaged_packaging"
                    ])

                if should_return:
                    return_days = random.randint(1, 14)
                    returned_on = (order_dt.date() + timedelta(days=return_days)).isoformat()
                    item_sale_price = products_by_id[prd_id]["unit_price"]
                    returns.append({
                        "return_id": return_id_counter,
                        "order_id": order_id_counter,
                        "item_id": itm_id,
                        "reason": return_reason,
                        "returned_on": returned_on,
                        "refund_amt": round(item_sale_price, 2),
                    })
                    return_id_counter += 1

            order_id_counter += 1

    return orders, order_items, payments, returns


def bulk_insert(cursor: psycopg.Cursor, table_name: str, columns: list[str], rows: list[dict[str, Any]]) -> None:
    """Insert records in bulk into PostgreSQL table using COPY for high throughput."""
    if not rows:
        return

    cols_str = ", ".join(columns)
    sql = f"COPY {table_name} ({cols_str}) FROM STDIN"

    with cursor.copy(sql) as copy:
        for row in rows:
            formatted_vals: list[str] = []
            for col in columns:
                val = row[col]
                if val is None:
                    formatted_vals.append(r"\N")
                elif isinstance(val, (int, float)):
                    formatted_vals.append(str(val))
                elif isinstance(val, bool):
                    formatted_vals.append("t" if val else "f")
                else:
                    cleaned = str(val).replace("\\", "\\\\").replace("\t", " ").replace("\n", " ").replace("\r", " ")
                    formatted_vals.append(cleaned)
            copy.write("\t".join(formatted_vals) + "\n")


def main() -> None:
    """Main execution function resetting and populating Charminar Mart demo tables."""
    print("=" * 60)
    print("Charminar Mart Demo Data Generator")
    print(f"Random Seed: {RANDOM_SEED}")
    print(f"Date Range: {START_DATE} to {END_DATE} ({TOTAL_DAYS} days)")
    print("=" * 60)

    db_url = get_connection_url()
    print("Connecting to PostgreSQL...")

    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            print("Truncating tables with RESTART IDENTITY CASCADE...")
            cur.execute("""
                TRUNCATE TABLE 
                    branches, customers, categories, products, orders, order_items, payments, returns 
                RESTART IDENTITY CASCADE;
            """)

            print("Generating branches (12)...")
            branches = generate_branches()
            bulk_insert(cur, "branches", ["branch_id", "name", "city", "region", "opened_on", "manager_name"], branches)

            print("Generating categories (8)...")
            categories = generate_categories()
            bulk_insert(cur, "categories", ["category_id", "name", "parent_category_id"], categories)

            print("Generating customers (5,000)...")
            customers = generate_customers(5000)
            bulk_insert(cur, "customers", ["customer_id", "full_name", "email", "phone", "city", "signup_date", "segment"], customers)

            print("Generating products (300)...")
            products = generate_products(300)
            bulk_insert(cur, "products", ["product_id", "sku", "name", "category_id", "brand", "unit_price", "cost_price", "is_active"], products)

            print("Generating orders, order items, payments, and returns (~40,000 orders)...")
            orders, order_items, payments, returns = generate_orders_and_related(customers, products, target_order_count=40000)

            print(f"Inserting {len(orders)} orders...")
            bulk_insert(cur, "orders", ["order_id", "customer_id", "branch_id", "order_ts", "status", "channel", "discount_amt"], orders)

            print(f"Inserting {len(order_items)} order items...")
            bulk_insert(cur, "order_items", ["item_id", "order_id", "product_id", "qty", "unit_price_at_sale"], order_items)

            print(f"Inserting {len(payments)} payments...")
            bulk_insert(cur, "payments", ["payment_id", "order_id", "method", "amt", "paid_ts", "status"], payments)

            print(f"Inserting {len(returns)} returns...")
            bulk_insert(cur, "returns", ["return_id", "order_id", "item_id", "reason", "returned_on", "refund_amt"], returns)

            conn.commit()

            print("\n" + "=" * 60)
            print("DATA GENERATION COMPLETE - FINAL ROW COUNTS:")
            print("=" * 60)
            tables = ["branches", "categories", "customers", "products", "orders", "order_items", "payments", "returns"]
            for tbl in tables:
                cur.execute(f"SELECT count(*) FROM {tbl};")
                count = cur.fetchone()[0]
                print(f"  {tbl:15}: {count:,}")
            print("=" * 60)


if __name__ == "__main__":
    main()
