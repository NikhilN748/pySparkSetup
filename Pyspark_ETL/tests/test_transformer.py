import pytest

from Pyspark_ETL.transformer import (
    transform_ECT_data,
    transform_customer_data,
    transform_employee_data,
    transform_measurement_data,
    transform_student_data,
    transform_transaction_data,
)


def test_employee_filter_and_bonus(spark):
    source = spark.createDataFrame(
        [(1, "Ada", "IT", 80_000), (2, "Bob", "HR", 70_000)],
        ["emp_id", "name", "department", "salary"],
    )
    rows = transform_employee_data(source).collect()
    assert [(row.name, row.bonus) for row in rows] == [("Ada", 8_000.0)]


def test_customer_fills_average_and_marks_vip(spark):
    source = spark.createDataFrame(
        [(1, 1_000.0), (2, None), (3, 2_000.0)],
        "cust_id long, purchase_amount double",
    )
    rows = {row.cust_id: row for row in transform_customer_data(source).collect()}
    assert rows[2].purchase_amount == pytest.approx(1_500.0)
    assert rows[2].VIP == "No"
    assert rows[3].VIP == "Yes"


def test_student_classification(spark):
    source = spark.createDataFrame([(1, 90), (2, 75), (3, 74)], ["id", "score"])
    classes = [row["class"] for row in transform_student_data(source).orderBy("id").collect()]
    assert classes == ["A", "B", "C"]


def test_transaction_aggregation(spark):
    source = spark.createDataFrame(
        [
            ("u1", 10.0, "2024-01-01"),
            ("u1", 5.5, "2024-01-02"),
            ("u2", 3.0, "2024-01-01"),
        ],
        ["UserID", "TransactionAmount", "TransactionDate"],
    )
    totals = {
        row.UserID: row.TotalSpent
        for row in transform_transaction_data(source).collect()
    }
    assert totals == {"u1": 15.5, "u2": 3.0}


def test_measurement_filter_and_rank(spark):
    source = spark.createDataFrame(
        [
            (1, 10.0, "2022-07-10 12:00:00"),
            (2, 20.0, "2022-07-11 12:00:00"),
        ],
        ["measurement_id", "measurement_value", "measurement_time"],
    )
    rows = transform_measurement_data(source).collect()
    assert [(row.measurement_id, row.row_num) for row in rows] == [(2, 1)]


def test_electronics_cleanup(spark):
    source = spark.createDataFrame(
        [
            (1, "Laptop", None, 100.0, None),
            (2, "Phone", 2, None, None),
            (3, None, None, None, None),
        ],
        "Sales_ID long, Product string, Quantity long, Price double, Sales_Date string",
    )
    rows = {row.Sales_ID: row for row in transform_ECT_data(source).collect()}
    assert set(rows) == {1, 2}
    assert rows[1].Quantity == 0
    assert rows[2].Price == pytest.approx(100.0)
    assert rows[2].Sales_Date == "2025-01-01"
