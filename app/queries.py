from app.config import setting

CATALOG = setting.DATABRICKS_CATALOG or "workspace"
SCHEMA = setting.DATABRICKS_SCHEMA_NAME or "ontology_poc"


class DataBricksSQL:
    def __init__(self) -> None:

        # Tables and views in the POC schema (includes the ontology_closure view).
        self.tables_sql = f"""
            SELECT table_name, table_type, created
            FROM {CATALOG}.information_schema.tables
            WHERE table_schema = '{SCHEMA}'
            ORDER BY table_type, table_name;
        """

        self.revenue_metrics_sql = f"""
            SELECT
                customer_segment,
                product_category,
                MEASURE(total_revenue) AS total_revenue,
                MEASURE(units_sold)    AS units_sold,
                MEASURE(order_count)   AS order_count
            FROM {CATALOG}.{SCHEMA}.revenue_metrics
            GROUP BY customer_segment, product_category
            ORDER BY customer_segment, total_revenue DESC;
        """
