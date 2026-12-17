import pytest

from app.db.identifiers import quote_ident
from app.services import sample_data
from app.services.profiling import is_sensitive_column, logical_type


@pytest.mark.parametrize(
    "name", ["email", "user_email", "phone_number", "tel_no", "card_no", "birth_date", "Address"]
)
def test_sensitive_columns_detected(name):
    assert is_sensitive_column(name)


@pytest.mark.parametrize("name", ["status", "order_date", "quantity", "hotel", "name"])
def test_normal_columns_not_sensitive(name):
    assert not is_sensitive_column(name)


def test_logical_type_mapping():
    assert logical_type("integer") == "integer"
    assert logical_type("numeric") == "numeric"
    assert logical_type("timestamp with time zone") == "timestamp"
    assert logical_type("character varying") == "text"


def test_quote_ident_rejects_injection():
    assert quote_ident("ws_abc") == '"ws_abc"'
    assert quote_ident("매출_합계") == '"매출_합계"'
    for bad in ['a"; DROP TABLE x;--', "Upper", "a b", "", "1abc", "x" * 64, "매" * 22, "a\x00b", "a-b"]:
        with pytest.raises(ValueError):
            quote_ident(bad)


def test_sample_data_is_deterministic_and_consistent():
    a, b = sample_data.generate(), sample_data.generate()
    assert a == b
    assert len(a["orders"]) == sample_data.N_ORDERS
    assert len(a["customers"]) == sample_data.N_CUSTOMERS
    order_ids = {o["id"] for o in a["orders"]}
    product_ids = {p["id"] for p in a["products"]}
    assert all(i["order_id"] in order_ids and i["product_id"] in product_ids for i in a["order_items"])
    assert {c["region_id"] for c in a["customers"]} <= {r["id"] for r in a["regions"]}
