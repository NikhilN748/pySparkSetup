"""Entry point for the PySpark practice jobs.

Pick a job with a subcommand instead of commenting code in and out:

    python main.py etl              # extract -> transform -> show
    python main.py skewness         # data-skew handling demo
    python main.py interview-prep   # interview practice query
    python main.py jdbc             # MySQL round-trip (needs MYSQL_* env vars)

The MySQL connector jar is only needed for `jdbc`; point MYSQL_JDBC_JAR at it,
e.g. MYSQL_JDBC_JAR=C:/spark/jars/mysql-connector-j-8.2.0.jar
"""
import argparse
import os
import sys

# Spark workers must spawn the same interpreter as the driver (the venv one).
# Old IDE run configurations may still inject interpreter paths from another
# machine (e.g. a macOS miniconda path), so only honor PYSPARK_PYTHON /
# PYSPARK_DRIVER_PYTHON if they point at a real executable here.
for _var in ("PYSPARK_PYTHON", "PYSPARK_DRIVER_PYTHON"):
    if not os.path.isfile(os.environ.get(_var, "")):
        os.environ[_var] = sys.executable

from pyspark.sql import SparkSession


def build_spark(app_name: str) -> SparkSession:
    builder = (SparkSession.builder.appName(app_name)
               # Pin the driver to loopback so workers don't stall on
               # hostname resolution (common on Windows + VPN/firewall).
               .config("spark.driver.host", "127.0.0.1")
               .config("spark.driver.bindAddress", "127.0.0.1"))
    jar = os.environ.get("MYSQL_JDBC_JAR")
    if jar:
        builder = builder.config("spark.jars", jar)
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def run_etl(spark: SparkSession) -> None:
    from extractor import extract_data
    from transformer import apply_transformations

    transformed = apply_transformations(extract_data(spark))
    for name, df in transformed.items():
        print(f"\n====== Transformed {name} DataFrame ======")
        df.show(truncate=False)


def run_skewness(spark: SparkSession) -> None:
    from handling_data_skewness import HandlingDataSkewness

    HandlingDataSkewness(spark)


def run_interview_prep(spark: SparkSession) -> None:
    from interview_prep import total_sales_per_product

    total_sales_per_product(spark)


def run_jdbc(spark: SparkSession) -> None:
    from read_from_jdbc import read_from_jdbc

    read_from_jdbc(spark)


JOBS = {
    "etl": run_etl,
    "skewness": run_skewness,
    "interview-prep": run_interview_prep,
    "jdbc": run_jdbc,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("job", choices=JOBS, nargs="?", default="interview-prep",
                        help="which practice job to run (default: %(default)s)")
    args = parser.parse_args()

    spark = build_spark(f"pyspark-practice:{args.job}")
    try:
        JOBS[args.job](spark)
    finally:
        spark.stop()
        # Plain ASCII: the default Windows console codepage (cp1252)
        # cannot print emoji and would crash the run at the finish line.
        print("Spark session stopped successfully.")


if __name__ == "__main__":
    main()
