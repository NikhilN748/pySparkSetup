import os


def read_from_jdbc(spark):
    """Reads and writes data to MySQL using the provided Spark session.

    Credentials come from the environment so they never land in git:
    set MYSQL_USER / MYSQL_PASSWORD (and optionally MYSQL_URL) before running.
    """
    url = os.environ.get("MYSQL_URL", "jdbc:mysql://localhost:3306/employees")

    properties = {
        "user": os.environ.get("MYSQL_USER", "root"),
        "password": os.environ["MYSQL_PASSWORD"],
        "driver": "com.mysql.cj.jdbc.Driver",
    }

    # Read data from MySQL
    df = spark.read.jdbc(url=url, table="employees", properties=properties)
    df.show()

    # Write data to MySQL
    df.write.jdbc(url=url, table="table_name", mode="overwrite", properties=properties)

    print("Data successfully read from and written to MySQL.")
