"""샘플 이커머스 데이터(지역, 고객, 상품, 주문, 주문상세). 시드를 고정해 항상 같은 데이터를 만듭니다."""

import random
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from app.db.identifiers import quote_ident

TABLE_NAMES = ["regions", "customers", "products", "orders", "order_items"]
DROP_ORDER = ["order_items", "orders", "products", "customers", "regions"]

ANCHOR_DATE = date(2026, 12, 1)  # 주문은 이 날짜 이전 365일 안에서 생성
N_CUSTOMERS = 200
N_ORDERS = 1500

REGIONS = ["서울", "경기", "부산", "대구", "제주"]
PRODUCTS_BY_CATEGORY = {
    "전자기기": ["무선 이어폰", "블루투스 스피커", "보조배터리", "스마트워치", "노트북 파우치", "USB 허브"],
    "생활용품": ["텀블러", "무드등", "수납박스", "청소기 필터", "디퓨저", "욕실 매트"],
    "식품": ["원두 1kg", "견과류 세트", "올리브유", "건조 과일", "녹차 티백", "프로틴 바"],
    "패션": ["러닝화", "후드티", "백팩", "양말 세트", "모자", "머플러"],
    "도서": ["데이터 분석 입문", "SQL 레시피", "파이썬 기본서", "통계학 개론", "AI 시대의 일", "경영 에세이"],
}


def ddl(schema: str) -> list[str]:
    s = quote_ident(schema)
    return [
        f'CREATE TABLE {s}."regions" (id integer PRIMARY KEY, name text NOT NULL)',
        f'CREATE TABLE {s}."customers" (id integer PRIMARY KEY, name text NOT NULL, '
        f'email text NOT NULL, region_id integer NOT NULL REFERENCES {s}."regions"(id), '
        f"signup_date date NOT NULL)",
        f'CREATE TABLE {s}."products" (id integer PRIMARY KEY, name text NOT NULL, '
        f"category text NOT NULL, unit_price numeric(10,2) NOT NULL)",
        f'CREATE TABLE {s}."orders" (id integer PRIMARY KEY, '
        f'customer_id integer NOT NULL REFERENCES {s}."customers"(id), '
        f"order_date date NOT NULL, status text NOT NULL)",
        f'CREATE TABLE {s}."order_items" (id integer PRIMARY KEY, '
        f'order_id integer NOT NULL REFERENCES {s}."orders"(id), '
        f'product_id integer NOT NULL REFERENCES {s}."products"(id), '
        f"quantity integer NOT NULL, unit_price numeric(10,2) NOT NULL)",
    ]


def generate() -> dict[str, list[dict[str, Any]]]:
    rng = random.Random(42)

    regions = [{"id": i + 1, "name": n} for i, n in enumerate(REGIONS)]

    customers = [
        {
            "id": i,
            "name": f"고객 {i:04d}",
            "email": f"customer{i:04d}@example.com",
            "region_id": rng.randint(1, len(REGIONS)),
            "signup_date": ANCHOR_DATE - timedelta(days=rng.randint(30, 700)),
        }
        for i in range(1, N_CUSTOMERS + 1)
    ]

    products: list[dict[str, Any]] = []
    for category, names in PRODUCTS_BY_CATEGORY.items():
        for name in names:
            products.append(
                {
                    "id": len(products) + 1,
                    "name": name,
                    "category": category,
                    "unit_price": Decimal(rng.randrange(5000, 150000, 500)),
                }
            )

    orders: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []
    for oid in range(1, N_ORDERS + 1):
        orders.append(
            {
                "id": oid,
                "customer_id": rng.randint(1, N_CUSTOMERS),
                "order_date": ANCHOR_DATE - timedelta(days=rng.randint(1, 365)),
                "status": rng.choices(["completed", "cancelled", "refunded"], weights=[90, 6, 4])[0],
            }
        )
        for _ in range(rng.randint(1, 4)):
            product = rng.choice(products)
            items.append(
                {
                    "id": len(items) + 1,
                    "order_id": oid,
                    "product_id": product["id"],
                    "quantity": rng.randint(1, 5),
                    "unit_price": product["unit_price"],
                }
            )

    return {
        "regions": regions,
        "customers": customers,
        "products": products,
        "orders": orders,
        "order_items": items,
    }


def create_and_load(conn: Connection, schema: str) -> None:
    for stmt in ddl(schema):
        conn.execute(text(stmt))
    data = generate()
    s = quote_ident(schema)
    for table in TABLE_NAMES:
        rows = data[table]
        cols = list(rows[0].keys())
        col_sql = ", ".join(quote_ident(c) for c in cols)
        val_sql = ", ".join(f":{c}" for c in cols)
        conn.execute(
            text(f"INSERT INTO {s}.{quote_ident(table)} ({col_sql}) VALUES ({val_sql})"), rows
        )


def drop_tables(engine: Engine, schema: str) -> None:
    s = quote_ident(schema)
    with engine.begin() as conn:
        for table in DROP_ORDER:
            conn.execute(text(f"DROP TABLE IF EXISTS {s}.{quote_ident(table)}"))
