# Ontology vs Foreign Keys: Revenue POC on Databricks

This proof of concept shows that **foreign keys alone give the wrong revenue number** when product
categories are stored at different levels of a hierarchy or under old (legacy) names. Adding a small
**ontology layer** fixes the number without changing the tables.

On top of the tables, the revenue logic is defined once as a Unity Catalog **metric view**
(`revenue_metrics`). A local **FastAPI** server, the Python layer, queries that view and returns
JSON.

The business question:

> **What is the total Electronics revenue for each customer segment?**

- **Foreign keys only:** the query joins the tables correctly but only counts products tagged
  exactly `Electronics`. It misses laptops, phones, tablets, earbuds and the legacy categories.
- **With the ontology:** the same query plus one extra join. Every product that rolls up to
  Electronics is counted, at any depth and under any old name.

---

## Current status

| Part | Status |
|---|---|
| Tables, PK/FK constraints, ontology triples, closure view (`workspace.ontology_poc`) | ✅ Built in Databricks |
| Metric view `workspace.ontology_poc.revenue_metrics` | ✅ Built in Databricks (by the `ontology_poc_revenue_metric_view` notebook) |
| FastAPI server with `GET /revenue` (reads the metric view) | ✅ Working |
| `GET /api/compare`, `/api/gap`, `/api/ontology` | ⏳ Planned |
| Front end (`static/index.html`) | ⏳ Planned (file is empty) |
| Response models (`app/models.py`) | ⏳ Planned (file has only a docstring) |
| Setup script in the repo (`sql/setup.sql`) | ⏳ Placeholder; the script is run in the Databricks SQL editor |

---

## Quick start

Run these from the project root, after the Databricks objects from Section 1 exist:

```bash
uv sync                                            # install Python 3.12 + dependencies into .venv
cp .env.example .env                               # then fill in hostname, HTTP path and token
uv run uvicorn app.main:app --reload --port 8000   # start the API
curl http://localhost:8000/revenue                 # revenue by segment × category
```

See [Run](#run) for other ways to start the server.

---

## Contents

1. [Quick start](#quick-start)
2. [Key concepts](#key-concepts)
3. [Architecture](#architecture)
4. [Section 1: Data model (Databricks)](#section-1-data-model-databricks)
5. [Section 1b: Metric view `revenue_metrics`](#section-1b-metric-view-revenue_metrics)
6. [Section 2: Python layer (FastAPI)](#section-2-python-layer-fastapi)
7. [Section 3: Front end (planned)](#section-3-front-end-planned)
8. [Project structure](#project-structure)
9. [Extending the ontology](#extending-the-ontology)
10. [Troubleshooting](#troubleshooting)

---

## Key concepts

| Term | Meaning in this project |
|---|---|
| **Foreign key** | Tells Databricks *how tables join* (an order belongs to a customer). In Unity Catalog it is informational and not enforced. It knows nothing about what a category *means*. |
| **Ontology** | Tells Databricks *what things mean*. For example, a Laptop is a kind of Computer, a Computer is a kind of Electronics, and "Cell Phone" is an old name for "Smartphone". |
| **Triple** | One ontology fact stored as a row: `subject, predicate, object`, for example `Laptop, is_a, Computer`. |
| **Closure** | Every ancestor of every concept, at any depth, worked out with a recursive query. For example, `Cell Phone > Smartphone > Mobile Device > Electronics`. |
| **Metric view** | A saved, governed definition of business metrics: dimensions to slice by and measures to compute. It stores no data. Every query recalculates from the live tables. |

---

## Architecture

```mermaid
flowchart LR
    subgraph S1["Section 1: Databricks (Unity Catalog) · workspace.ontology_poc"]
        T1[customers] --- T2[orders] --- T3[order_items] --- T4[products]
        O1[ontology_triples] --> O2[ontology_closure view]
        T3 --> MV["revenue_metrics<br/>(metric view)"]
        T2 --> MV
        T1 -. join .-> MV
        T4 -. join .-> MV
        WH[SQL warehouse]
        MV --- WH
        O2 --- WH
    end
    subgraph S2["Section 2: Local Python server (FastAPI)"]
        API["GET /revenue ✅<br/>/api/compare · /api/gap · /api/ontology ⏳"]
    end
    subgraph S3["Section 3: Front end ⏳"]
        UI[Comparison page]
    end
    WH -- "databricks-sql-connector" --> API
    API -- JSON over HTTP --> UI
```

| Section | What it does | Where it runs |
|---|---|---|
| 1. Data | Revenue tables (with PK/FK), ontology triples, closure view, and the `revenue_metrics` metric view | Databricks SQL editor and notebook |
| 2. Server | Runs SQL against the warehouse and returns the results as JSON | Locally (Python 3.12, FastAPI) |
| 3. Front end | Shows both answers side by side and explains the gap | Browser, served by the local server |

---

## Section 1: Data model (Databricks)

All objects live in **`workspace.ontology_poc`** (catalog `workspace`, schema `ontology_poc`).

> Check your catalog name first with `SELECT current_catalog();`. If it is not `workspace`, replace
> `workspace.` everywhere with your catalog name.

### Tables

| Table | Columns | Keys |
|---|---|---|
| `customers` | `customer_id`, `customer_name`, `segment`, `city` | PK `customer_id` |
| `products` | `product_id`, `product_name`, `category`, `list_price` | PK `product_id` |
| `orders` | `order_id`, `customer_id`, `order_date` | PK `order_id`, FK `customer_id` → `customers` |
| `order_items` | `order_item_id`, `order_id`, `product_id`, `quantity`, `unit_price` | PK `order_item_id`, FK `order_id` → `orders`, FK `product_id` → `products` |
| `ontology_triples` | `subject`, `predicate`, `object` | none |
| `ontology_closure` (view) | `child`, `ancestor`, `depth`, `path` | none |

Revenue for a line is `quantity * unit_price`.

### Sample data

- **30 customers**: 10 each in `Consumer`, `SMB` and `Enterprise`.
- **200 orders** across 2026 with 1 to 3 lines each (**384 order items**). The data is generated
  deterministically with `pmod(hash(...))`, so every run gives the same numbers.
- **15 ontology triples**, which expand to **43 closure rows**.
- **16 products.** The category values are deliberately at *different levels*:

| IDs | Products | Category stored | Really Electronics? |
|---|---|---|---|
| 1 to 2 | Laptop Pro 14, Laptop Air 13 | `Laptop` | Yes |
| 3 | Notebook PC 15 | `Notebook PC` (legacy name) | Yes |
| 4 | Desktop Tower | `Desktop` | Yes |
| 5 to 6 | Phone X, Phone Lite | `Smartphone` | Yes |
| 7 | Phone Classic | `Cell Phone` (legacy name) | Yes |
| 8 | Tablet 11 | `Tablet` | Yes |
| 9 | Wireless Earbuds | `Earbuds` | Yes |
| 10 | Bluetooth Speaker | `Speaker` | Yes |
| 11 to 12 | USB-C Charger, HDMI Cable | `Electronics` | Yes, and **the only ones the FK query sees** |
| 13 to 16 | Office Chair, Standing Desk, Printer Paper, Gel Pen Pack | `Chair`, `Desk`, `Paper`, `Pen` | No, and both queries must exclude them |

### Ontology

```mermaid
flowchart BT
    Laptop --> Computer
    Desktop --> Computer
    NotebookPC["Notebook PC"] -. same_as .-> Laptop
    Computer --> Electronics
    Smartphone --> MobileDevice["Mobile Device"]
    Tablet --> MobileDevice
    CellPhone["Cell Phone"] -. same_as .-> Smartphone
    MobileDevice --> Electronics
    Earbuds --> Audio
    Speaker --> Audio
    Audio --> Electronics
    Chair --> Furniture
    Desk --> Furniture
    Paper --> Stationery
    Pen --> Stationery
```

Solid arrows are `is_a`. Dotted arrows are `same_as` (a legacy name pointing to the current one).

### Closure view (the inference step)

A recursive CTE walks up the hierarchy until there are no more parents. Each round takes only the
rows found in the previous round and goes up one level.

```sql
CREATE OR REPLACE VIEW workspace.ontology_poc.ontology_closure AS
WITH RECURSIVE closure (child, ancestor, depth, path) AS (
  SELECT subject, object, 1, concat(subject, ' > ', object)
  FROM workspace.ontology_poc.ontology_triples
  WHERE predicate IN ('is_a', 'same_as')
  UNION ALL
  SELECT c.child, t.object, c.depth + 1, concat(c.path, ' > ', t.object)
  FROM closure c
  JOIN workspace.ontology_poc.ontology_triples t
    ON t.subject = c.ancestor AND t.predicate IN ('is_a', 'same_as')
  WHERE c.depth < 20                                   -- guard against cycles
)
SELECT child, ancestor, MIN(depth) AS depth, MIN_BY(path, depth) AS path
FROM closure GROUP BY child, ancestor                  -- one row per pair, no double counting
UNION ALL
SELECT x, x, 0, x                                      -- every concept also counts as itself
FROM (SELECT subject AS x FROM workspace.ontology_poc.ontology_triples
      UNION
      SELECT object FROM workspace.ontology_poc.ontology_triples) AS concepts;
```

A view is used instead of a table so the closure is always current. A new triple is picked up on
the next query, with no rebuild step.

### How to set it up

1. Open the Databricks SQL editor on a SQL warehouse (Unity Catalog enabled).
2. Paste the Section 1 prompt (`ontology_poc_prompt.txt`) into the Databricks Assistant to
   generate the setup script. The prompt file is not committed to this repo yet.
3. Run the script top to bottom.
4. Check the validation output at the end of the script:

| Check | Expected |
|---|---|
| Row counts | 30 customers, 16 products, 200 orders, 384 order items, 15 triples |
| `fk_only` | 126,100 (much smaller than the other two) |
| `ontology` | 21,876,100, **equal to `ground_truth`** |
| `ground_truth` (products 1 to 12, counted by hand) | 21,876,100, equal to `ontology` |

`ground_truth` is the independent proof: products 1 to 12 really are all electronics, so the
correct answer must match it.

---

## Section 1b: Metric view `revenue_metrics`

> *Revenue metrics for the ontology POC. Grain is one order line; revenue = quantity x unit_price.*

`workspace.ontology_poc.revenue_metrics` defines every revenue number once, so the SQL editor,
dashboards, Genie and the Python server all get identical results.

### How we created it

The view is created by the PySpark notebook **`ontology_poc_revenue_metric_view`** in the
Databricks workspace. Run it on serverless compute, or on a cluster with Databricks Runtime 17.2+
(needed for metric view YAML spec `1.1`). The notebook runs six steps:

| Step | What it does |
|---|---|
| 1. Read | Loads `customers`, `orders`, `order_items`, `products` and `ontology_triples` and prints row counts. |
| 2. Check | Looks for problems that would make revenue wrong: duplicate keys (inflate joins), orphan order lines (silently dropped) and bad prices. It warns but does not stop. |
| 3. Create | Builds the YAML definition (below) and runs `CREATE OR REPLACE VIEW … WITH METRICS LANGUAGE YAML`. |
| 4. Read back | A `read_metrics()` helper builds `SELECT … MEASURE(…) … GROUP BY …` queries for KPIs, monthly trend, segment × category, top products and cities. |
| 5. Reconcile | Compares the metric view totals with the same sums computed directly in PySpark. |
| 6. Ontology rollup | Rolls category revenue up to parent concepts with `ontology_closure`. |

The create step boils down to one statement:

```python
CATALOG, SCHEMA = "workspace", "ontology_poc"
METRIC_VIEW = f"{CATALOG}.{SCHEMA}.revenue_metrics"
CURRENCY_CODE = "INR"   # used in the currency format of every revenue measure

spark.sql(f"""
CREATE OR REPLACE VIEW {METRIC_VIEW}
WITH METRICS
LANGUAGE YAML
AS $$
{METRIC_VIEW_YAML}
$$
""")
display(spark.sql(f"DESCRIBE TABLE {METRIC_VIEW}"))
```

The same statement works in the SQL editor if you paste the YAML between the `$$` markers.
`CREATE OR REPLACE` makes the notebook safe to re-run after any change to the definition.

<details>
<summary><b>Full YAML definition</b> (the definition stored in Unity Catalog, with formats written in compact form)</summary>

```yaml
version: 1.1

source: |-
  SELECT
    oi.order_item_id,
    oi.order_id,
    oi.product_id,
    oi.quantity,
    oi.unit_price,
    o.customer_id,
    o.order_date
  FROM workspace.ontology_poc.order_items AS oi
  INNER JOIN workspace.ontology_poc.orders AS o
    ON oi.order_id = o.order_id

joins:
  - name: customer
    source: workspace.ontology_poc.customers
    "on": source.customer_id = customer.customer_id
  - name: product
    source: workspace.ontology_poc.products
    "on": source.product_id = product.product_id

comment: Revenue metrics for the ontology POC. Grain is one order line; revenue =
  quantity x unit_price.

dimensions:
  - name: order_date
    expr: order_date
    comment: Date the order was placed.
    display_name: Order Date
    format:
      type: date
      date_format: year_month_day
      leading_zeros: true
  - name: order_month
    expr: "TRUNC(order_date, 'MONTH')"
    comment: First day of the month the order was placed.
    display_name: Order Month
    synonyms: [month]
  - name: order_quarter
    expr: "CONCAT(CAST(YEAR(order_date) AS STRING), '-Q', CAST(QUARTER(order_date) AS STRING))"
    display_name: Order Quarter
    synonyms: [quarter]
  - name: order_year
    expr: YEAR(order_date)
    display_name: Order Year
    synonyms: [year]
  - name: order_day_of_week
    expr: "DATE_FORMAT(order_date, 'EEEE')"
    display_name: Order Day of Week
  - name: customer_name
    expr: customer.customer_name
    display_name: Customer
    synonyms: [client, buyer]
  - name: customer_segment
    expr: customer.segment
    display_name: Customer Segment
    synonyms: [segment]
  - name: customer_city
    expr: customer.city
    display_name: Customer City
    synonyms: [city, location]
  - name: product_name
    expr: product.product_name
    display_name: Product
    synonyms: [item, sku]
  - name: product_category
    expr: product.category
    display_name: Product Category
    synonyms: [category]

measures:
  - name: total_revenue
    expr: SUM(quantity * unit_price)
    comment: "Net revenue: sum of quantity x unit_price over order lines."
    display_name: Total Revenue
    format: {type: currency, currency_code: INR, decimal_places: {type: exact, places: 2}}
    synonyms: [revenue, sales, net sales, turnover]
  - name: list_price_revenue
    expr: SUM(quantity * product.list_price)
    comment: What the same units would have earned at the product list price.
    display_name: Revenue at List Price
    format: {type: currency, currency_code: INR, decimal_places: {type: exact, places: 2}}
    synonyms: [gross revenue, list revenue]
  - name: discount_amount
    expr: MEASURE(list_price_revenue) - MEASURE(total_revenue)
    comment: List-price revenue minus net revenue.
    display_name: Discount Amount
    format: {type: currency, currency_code: INR, decimal_places: {type: exact, places: 2}}
    synonyms: [discount, price reduction]
  - name: discount_rate
    expr: "(MEASURE(list_price_revenue) - MEASURE(total_revenue)) / NULLIF(MEASURE(list_price_revenue), 0)"
    comment: Discount amount as a share of list-price revenue.
    display_name: Discount Rate
    format: {type: percentage, decimal_places: {type: max, places: 1}}
    synonyms: ["discount %"]
  - name: units_sold
    expr: SUM(quantity)
    display_name: Units Sold
    format: {type: number, decimal_places: {type: max, places: 2}}
    synonyms: [quantity, volume]
  - name: order_count
    expr: COUNT(DISTINCT order_id)
    display_name: Orders
    format: {type: number, decimal_places: {type: max, places: 2}}
    synonyms: [number of orders, order volume]
  - name: order_line_count
    expr: COUNT(order_item_id)
    display_name: Order Lines
    format: {type: number, decimal_places: {type: max, places: 2}}
  - name: customer_count
    expr: COUNT(DISTINCT source.customer_id)
    display_name: Active Customers
    format: {type: number, decimal_places: {type: max, places: 2}}
    synonyms: [buyers, unique customers]
  - name: product_count
    expr: COUNT(DISTINCT source.product_id)
    display_name: Products Sold
    format: {type: number, decimal_places: {type: max, places: 2}}
  - name: avg_order_value
    expr: "MEASURE(total_revenue) / NULLIF(MEASURE(order_count), 0)"
    display_name: Average Order Value
    format: {type: currency, currency_code: INR, decimal_places: {type: exact, places: 2}}
    synonyms: [AOV, basket value]
  - name: avg_selling_price
    expr: "MEASURE(total_revenue) / NULLIF(MEASURE(units_sold), 0)"
    display_name: Average Selling Price
    format: {type: currency, currency_code: INR, decimal_places: {type: exact, places: 2}}
    synonyms: [ASP, average unit price]
  - name: revenue_per_customer
    expr: "MEASURE(total_revenue) / NULLIF(MEASURE(customer_count), 0)"
    display_name: Revenue per Customer
    format: {type: currency, currency_code: INR, decimal_places: {type: exact, places: 2}}
    synonyms: [ARPC, average revenue per customer]
  - name: avg_units_per_order
    expr: "MEASURE(units_sold) / NULLIF(MEASURE(order_count), 0)"
    display_name: Units per Order
    format: {type: number, decimal_places: {type: max, places: 2}}
    synonyms: [basket size]
```

</details>

> **Tip:** the notebook and this YAML live only in the workspace today. Committing them (for
> example as `notebooks/ontology_poc_revenue_metric_view.py` and `sql/revenue_metrics.yaml`) puts
> the metric definitions under version control with the rest of the project.

### Source and joins

```sql
-- source: one row per order line
SELECT oi.order_item_id, oi.order_id, oi.product_id, oi.quantity, oi.unit_price,
       o.customer_id, o.order_date
FROM workspace.ontology_poc.order_items AS oi
INNER JOIN workspace.ontology_poc.orders AS o ON oi.order_id = o.order_id
```

| Join name | Table | Condition |
|---|---|---|
| `customer` | `workspace.ontology_poc.customers` | `source.customer_id = customer.customer_id` |
| `product` | `workspace.ontology_poc.products` | `source.product_id = product.product_id` |

### Dimensions (slice and filter by these)

| Name | Expression | Display name | Synonyms |
|---|---|---|---|
| `order_date` | `order_date` | Order Date | – |
| `order_month` | `TRUNC(order_date, 'MONTH')` | Order Month | month |
| `order_quarter` | `CONCAT(YEAR(order_date), '-Q', QUARTER(order_date))`, e.g. `2026-Q3` | Order Quarter | quarter |
| `order_year` | `YEAR(order_date)` | Order Year | year |
| `order_day_of_week` | `DATE_FORMAT(order_date, 'EEEE')` | Order Day of Week | – |
| `customer_name` | `customer.customer_name` | Customer | client, buyer |
| `customer_segment` | `customer.segment` | Customer Segment | segment |
| `customer_city` | `customer.city` | Customer City | city, location |
| `product_name` | `product.product_name` | Product | item, sku |
| `product_category` | `product.category` | Product Category | category |

### Measures (the numbers)

| Name | Expression | Format | Synonyms |
|---|---|---|---|
| `total_revenue` | `SUM(quantity * unit_price)` | INR, 2 dp | revenue, sales, net sales, turnover |
| `list_price_revenue` | `SUM(quantity * product.list_price)` | INR, 2 dp | gross revenue, list revenue |
| `discount_amount` | `MEASURE(list_price_revenue) - MEASURE(total_revenue)` | INR, 2 dp | discount, price reduction |
| `discount_rate` | `(list_price_revenue − total_revenue) / NULLIF(list_price_revenue, 0)` | %, ≤1 dp | discount % |
| `units_sold` | `SUM(quantity)` | number | quantity, volume |
| `order_count` | `COUNT(DISTINCT order_id)` | number | number of orders, order volume |
| `order_line_count` | `COUNT(order_item_id)` | number | – |
| `customer_count` | `COUNT(DISTINCT source.customer_id)` | number | buyers, unique customers |
| `product_count` | `COUNT(DISTINCT source.product_id)` | number | – |
| `avg_order_value` | `MEASURE(total_revenue) / NULLIF(MEASURE(order_count), 0)` | INR, 2 dp | AOV, basket value |
| `avg_selling_price` | `MEASURE(total_revenue) / NULLIF(MEASURE(units_sold), 0)` | INR, 2 dp | ASP, average unit price |
| `revenue_per_customer` | `MEASURE(total_revenue) / NULLIF(MEASURE(customer_count), 0)` | INR, 2 dp | ARPC |
| `avg_units_per_order` | `MEASURE(units_sold) / NULLIF(MEASURE(order_count), 0)` | number | basket size |

**Design notes**

- **Composed measures.** `discount_amount`, `discount_rate` and the four averages are built from
  other measures with `MEASURE(...)`. They are recalculated at whatever level you group by, so
  ratios are always correct. The view never averages averages.
- **Divide-by-zero safety.** Every ratio uses `NULLIF(..., 0)`.
- **Synonyms and display names** let Genie and BI tools map words such as "AOV by city" to
  `avg_order_value` grouped by `customer_city`.
- **Distinct counts don't add up across rows.** `order_count`, `customer_count` and
  `product_count` are distinct counts, so the per-row values can't be summed into a total. Query
  the view without that dimension instead.

### How the metric view relates to the ontology

The metric view groups by the **stored** `product_category`, just like the FK-only query. To get
the ontology answer, either sum the categories that roll up to Electronics (as in the
reconciliation in Section 2) or join `ontology_closure` on `product_category` in a query built on
the tables.

### Querying the metric view

1. **No `SELECT *`.** List the dimensions you want.
2. **Wrap every measure** in `MEASURE()` and give it an alias.
3. **`GROUP BY` every dimension** you select. With no dimensions you get one grand-total row.
4. **Filter on dimensions** in `WHERE`. Bind values as parameters from Python.
5. **`ORDER BY`** can use the measure aliases directly. `app/queries.py` sorts by `total_revenue DESC`.

```sql
SELECT customer_segment,
       product_category,
       MEASURE(total_revenue) AS total_revenue,
       MEASURE(units_sold)    AS units_sold,
       MEASURE(order_count)   AS order_count
FROM workspace.ontology_poc.revenue_metrics
GROUP BY customer_segment, product_category
ORDER BY customer_segment, total_revenue DESC;
```

To see or edit the definition, open **Catalog → workspace → ontology_poc → revenue_metrics →
Details → Definition (YAML)**, or run
`DESCRIBE TABLE EXTENDED workspace.ontology_poc.revenue_metrics AS JSON;`.

---

## Section 2: Python layer (FastAPI)

### How a request flows

```mermaid
sequenceDiagram
    participant C as Client (browser / curl)
    participant A as FastAPI · app/main.py
    participant Q as app/queries.py
    participant D as app/db.py
    participant W as SQL warehouse
    participant M as revenue_metrics (metric view)
    C->>A: GET /revenue
    A->>Q: DataBricksSQL().revenue_metrics_sql
    A->>D: fetch_records(sql)
    D->>W: sql.connect(hostname, http_path, token) → cursor.execute(sql)
    W->>M: evaluate MEASURE() over the live tables
    W-->>D: rows (revenue as Decimal)
    D-->>A: list[dict] keyed by column name
    A-->>C: JSON
```

### Modules

| File | Role |
|---|---|
| `app/config.py` | Pydantic `Settings` loaded from `.env` (and `.env.<APP_ENV>`). Exposes a module-level `setting` object and `BASE_DIR`. |
| `app/db.py` | `get_connection()` opens a `databricks-sql-connector` connection to the SQL warehouse. `fetch_records(query)` runs a query and returns each row as a `dict`. |
| `app/queries.py` | `DataBricksSQL` holds the SQL strings: `revenue_metrics_sql` (metric view query) and `tables_sql` (lists the schema's tables and views from `information_schema`). Catalog and schema come from settings. |
| `app/main.py` | FastAPI app (`title = APP_NAME`) with the `GET /revenue` endpoint, plus a `main()` that starts uvicorn on port 8000 with reload. |
| `app/models.py` | Placeholder for the Pydantic response models. |

### How the Python layer talks to Databricks

Queries go through **`databricks-sql-connector`** (`from databricks import sql`), which connects
to the SQL warehouse over its HTTP path:

```python
# app/db.py
def get_connection():
    hostname = (setting.DATABRICKS_SERVER_HOSTNAME or "").removeprefix("https://").rstrip("/")
    return sql.connect(
        server_hostname=hostname,
        http_path=setting.DATABRICKS_HTTP_PATH,
        access_token=setting.DATABRICKS_TOKEN,
    )

def fetch_records(query: str) -> list[dict[str, Any]]:
    with get_connection() as conn, conn.cursor() as cursor:
        cursor.execute(query)
        if cursor.description is None:          # statement returned no result set
            return []
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
```

```python
# app/main.py
@app.get('/revenue')
def get_revenue() -> list[dict]:
    connectionSQL = DataBricksSQL()
    return fetch_records(connectionSQL.revenue_metrics_sql)
```

- Each request opens a new connection and closes it when done (`with ... as conn`). That is fine
  for a POC. For heavier traffic, reuse a connection or move to a pool.
- The endpoint is a plain `def`, so FastAPI runs the blocking connector call in its thread pool and
  the event loop is never blocked.
- The hostname may be pasted with or without `https://`. `get_connection()` strips it.

**About `databricks-sdk`:** it is listed in `pyproject.toml` and imported in `app/main.py`
(`WorkspaceClient`), but no endpoint uses it yet. All queries currently go through the SQL
connector. See [Using the Databricks SDK instead](#using-the-databricks-sdk-instead) for the
SDK route.

### Requirements

The project is managed with [uv](https://docs.astral.sh/uv/). Dependencies are declared in
`pyproject.toml` and pinned in `uv.lock`, and the Python version (3.12) is pinned in
`.python-version`.

```bash
uv sync
```

This creates `.venv` and installs `fastapi`, `uvicorn`, `databricks-sql-connector`,
`databricks-sdk`, `pydantic`, `pydantic-settings` and `python-dotenv`. To add a package later, run
`uv add <package>`.

### Configuration

Copy `.env.example` to `.env` in the project root (`cp .env.example .env`) and fill in the values.
**Never commit `.env`.** `.env` and `.env.*` are already in `.gitignore` (only `.env.example` is
tracked).

```env
APP_ENV=Dev
DATABRICKS_SERVER_HOSTNAME=<your-workspace>.cloud.databricks.com
DATABRICKS_HTTP_PATH=/sql/1.0/warehouses/<warehouse-id>
DATABRICKS_TOKEN=<personal-access-token>
DATABRICKS_CATALOG=workspace
DATABRICKS_SCHEMA_NAME=ontology_poc
```

| Variable | Where to find it |
|---|---|
| `DATABRICKS_SERVER_HOSTNAME` | Your workspace URL (with or without `https://`) |
| `DATABRICKS_HTTP_PATH` | SQL Warehouses → your warehouse → **Connection details** |
| `DATABRICKS_TOKEN` | User settings → **Developer** → **Access tokens**. The `sql` scope is enough to query the warehouse. |
| `DATABRICKS_CATALOG` / `DATABRICKS_SCHEMA_NAME` | `workspace` / `ontology_poc` |

How `app/config.py` loads settings:

- Files are read in order: `.env`, then `.env.<APP_ENV>`. Later files override earlier ones,
  missing files are skipped, and real environment variables override both.
- `APP_ENV` is read from the **shell environment** when the module is imported, before any `.env`
  file is parsed. Setting `APP_ENV` inside `.env` therefore does not choose the override file. Use
  `APP_ENV=Dev uv run ...` to load `.env.Dev`. The default is `dev`, which loads `.env.dev`, so
  keeping your values in `.env.dev` instead of `.env` also works.
- Every Databricks field is optional, so a missing value only shows up as an error on the first
  request (a connection error, or `None.None.revenue_metrics` not found if catalog and schema are
  missing), not at startup.
- `DATABRICKS_OAUTH_URL` in `.env.example` is not read by `Settings` yet (`extra="ignore"`).

The token stays on the server. Clients never see it.

### Run

Run every command from the **project root** (the folder with `pyproject.toml`), because the code
imports itself as the `app` package.

| Command | When to use it |
|---|---|
| `uv run uvicorn app.main:app --reload --port 8000` | **Recommended.** Auto-reloads on code changes. Change `--port` if 8000 is taken. |
| `uv run python -m app.main` | Same server through `main()` in `app/main.py`. Reload is on and the port is fixed at 8000. |
| `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` | No reload, reachable from other machines on your network. |
| `APP_ENV=prod uv run uvicorn app.main:app --port 8000` | Also loads `.env.prod` on top of `.env` (see Configuration). |

> `uv run python app/main.py` does **not** work. It fails with `ModuleNotFoundError: No module
> named 'app'`. Use `python -m app.main` instead.

Once it is running:

| URL | What you get |
|---|---|
| <http://localhost:8000/revenue> | The revenue report as JSON |
| <http://localhost:8000/docs> | FastAPI's interactive docs (Swagger UI) |
| <http://localhost:8000/> | `404 Not Found` for now: the front end is not served yet (Section 3) |

The first request may take a while if the serverless warehouse has to start. Stop the server with
`Ctrl+C`.

### API

| Endpoint | Status | Response |
|---|---|---|
| `GET /revenue` | ✅ | Revenue, units and orders for each customer segment × product category, read from the metric view |
| `GET /api/compare` | ⏳ | `{ "segments": [{ "segment", "fk_revenue", "ontology_revenue" }], "totals": { "fk_revenue", "ontology_revenue", "missed", "missed_pct" }, "sql": { "fk", "ontology" } }` |
| `GET /api/gap` | ⏳ | `[{ "category", "path", "counted_by_fk", "revenue" }]` |
| `GET /api/ontology` | ⏳ | `[{ "subject", "predicate", "object" }]` |

**`GET /revenue`: sample response** (39 rows: 3 segments × 13 categories)

```json
[
  {"customer_segment": "Consumer", "product_category": "Laptop",
   "total_revenue": "2643000.00", "units_sold": 30, "order_count": 12},
  {"customer_segment": "Consumer", "product_category": "Notebook PC",
   "total_revenue": "1102000.00", "units_sold": 19, "order_count": 7}
]
```

`total_revenue` comes back as a **string**. The connector returns `DECIMAL` values as Python
`Decimal`, and FastAPI serializes `Decimal` as a JSON string to keep it exact. `units_sold` and
`order_count` are integers. If the front end needs numbers, convert them in a response model in
`app/models.py`, for example a `float` field or a Pydantic serializer.

### Use case: revenue by customer segment × product category

**Question:** *How much does each customer segment spend in each product category, and how much
of that is really Electronics?*

**1. The query** lives in `app/queries.py` as `DataBricksSQL.revenue_metrics_sql`. It asks the
metric view for three measures, split by two dimensions:

```sql
SELECT
    customer_segment,
    product_category,
    MEASURE(total_revenue) AS total_revenue,
    MEASURE(units_sold)    AS units_sold,
    MEASURE(order_count)   AS order_count
FROM workspace.ontology_poc.revenue_metrics
GROUP BY customer_segment, product_category
ORDER BY customer_segment, total_revenue DESC;
```

The query contains no joins and no `quantity * unit_price` formula. The metric view supplies both,
so this query and every dashboard or Genie answer use the same revenue definition.

**2. See the results.** Choose any of these:

```bash
# a) the running API
uv run uvicorn app.main:app --reload --port 8000
curl http://localhost:8000/revenue        # or open it in a browser

# b) straight from Python, without the API
uv run python -c "
from app.db import fetch_records
from app.queries import DataBricksSQL
for row in fetch_records(DataBricksSQL().revenue_metrics_sql):
    print(row)
"
```

**3. Results** (live data from `GET /revenue` on 17 Dec 2026, revenue in INR, pivoted by segment):

| Category | Consumer | Enterprise | SMB | Total | Units |
|---|---:|---:|---:|---:|---:|
| Laptop | 2,643,000 | 3,144,000 | 3,487,000 | 9,274,000 | 109 |
| Desktop | 780,000 | 1,430,000 | 1,755,000 | 3,965,000 | 61 |
| Notebook PC *(legacy)* | 1,102,000 | 1,044,000 | 1,160,000 | 3,306,000 | 57 |
| Smartphone | 819,000 | 774,000 | 1,305,000 | 2,898,000 | 89 |
| Tablet | 512,000 | 512,000 | 512,000 | 1,536,000 | 48 |
| Desk | 392,000 | 420,000 | 644,000 | 1,456,000 | 52 |
| Chair | 192,000 | 60,000 | 252,000 | 504,000 | 42 |
| Cell Phone *(legacy)* | 54,000 | 90,000 | 198,000 | 342,000 | 38 |
| Earbuds | 31,500 | 76,500 | 117,000 | 225,000 | 50 |
| Speaker | 72,000 | 54,000 | 78,000 | 204,000 | 34 |
| Electronics | 38,800 | 40,500 | 46,800 | 126,100 | 106 |
| Paper | 5,400 | 13,050 | 13,050 | 31,500 | 70 |
| Pen | 3,250 | 750 | 1,750 | 5,750 | 23 |
| **Total** | **6,644,950** | **7,658,800** | **9,569,600** | **23,873,350** | **779** |

**4. What it shows.** The table explains the gap between the two approaches. Only the
`Electronics` row has that exact category tag, so a foreign-key-only report sees just that row.
The ontology also counts every category that rolls up to Electronics, which is everything except
Chair, Desk, Paper and Pen:

| Segment | FK only (`category = 'Electronics'`) | With the ontology | Missed by FK |
|---|---:|---:|---:|
| Consumer | 38,800 | 6,052,300 | 6,013,500 |
| Enterprise | 40,500 | 7,165,000 | 7,124,500 |
| SMB | 46,800 | 8,658,800 | 8,612,000 |
| **Total** | **126,100** | **21,876,100** | **21,750,000 (99.4%)** |

The planned `/api/compare` and `/api/gap` endpoints will compute this table on the server with
Queries A, B and C below.

### Reconciliation (checked 17 Dec 2026 against `GET /revenue`)

The endpoint's rows tie out exactly to the metric view and to the ontology results from Section 1:

| Check | From `/revenue` | Matches |
|---|---:|---|
| Total revenue (sum of 39 rows) | 23,873,350.00 | `SUM(quantity * unit_price)` over `order_items JOIN orders` |
| Units sold | 779 | `SUM(quantity)` |
| Consumer / Enterprise / SMB revenue | 6,644,950.00 / 7,658,800.00 / 9,569,600.00 | Adds up to the total |
| Category `Electronics` only | 126,100.00 | Query A (`fk_only`) |
| All categories except Chair, Desk, Paper, Pen | 21,876,100.00 | Query B (`ontology`) and `ground_truth` |

### Queries for the planned `/api/*` endpoints

**Query A: foreign keys only**

```sql
SELECT c.segment, SUM(oi.quantity * oi.unit_price) AS revenue
FROM workspace.ontology_poc.orders o
JOIN workspace.ontology_poc.customers   c  ON c.customer_id = o.customer_id
JOIN workspace.ontology_poc.order_items oi ON oi.order_id   = o.order_id
JOIN workspace.ontology_poc.products    p  ON p.product_id  = oi.product_id
WHERE p.category = 'Electronics'
GROUP BY c.segment;
```

**Query B: with the ontology (the same query plus one join)**

```sql
SELECT c.segment, SUM(oi.quantity * oi.unit_price) AS revenue
FROM workspace.ontology_poc.orders o
JOIN workspace.ontology_poc.customers   c  ON c.customer_id = o.customer_id
JOIN workspace.ontology_poc.order_items oi ON oi.order_id   = o.order_id
JOIN workspace.ontology_poc.products    p  ON p.product_id  = oi.product_id
JOIN workspace.ontology_poc.ontology_closure k ON k.child = p.category   -- meaning layer
WHERE k.ancestor = 'Electronics'
GROUP BY c.segment;
```

**Query C: gap breakdown (why the answers differ)**

```sql
SELECT p.category, k.path,
       p.category = 'Electronics' AS counted_by_fk,
       SUM(oi.quantity * oi.unit_price) AS revenue
FROM workspace.ontology_poc.order_items oi
JOIN workspace.ontology_poc.products p ON p.product_id = oi.product_id
JOIN workspace.ontology_poc.ontology_closure k ON k.child = p.category
WHERE k.ancestor = 'Electronics'
GROUP BY p.category, k.path
ORDER BY revenue DESC;
```

### Using the Databricks SDK instead

`databricks-sdk` can run the same SQL through the **Statement Execution API** (REST) instead of
the connector. This route is useful when you also need other workspace APIs, or want the SDK's
unified authentication (PAT, `databricks auth login` OAuth, or `~/.databrickscfg` profiles):

```python
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import (Disposition, Format,
                                        StatementParameterListItem, StatementState)
import time

from app.config import setting

# Pass the values from .env explicitly: pydantic-settings does not export them to os.environ,
# and the SDK looks for DATABRICKS_HOST, not DATABRICKS_SERVER_HOSTNAME.
# WorkspaceClient() with no arguments uses DATABRICKS_HOST/DATABRICKS_TOKEN, a profile or OAuth.
host = setting.DATABRICKS_SERVER_HOSTNAME.removeprefix("https://").rstrip("/")
w = WorkspaceClient(host=f"https://{host}", token=setting.DATABRICKS_TOKEN)
warehouse_id = setting.DATABRICKS_HTTP_PATH.rstrip("/").rsplit("/", 1)[-1]  # .../warehouses/<id>

resp = w.statement_execution.execute_statement(
    statement="""SELECT product_category, MEASURE(total_revenue) AS total_revenue
                 FROM revenue_metrics
                 WHERE customer_segment = :segment
                 GROUP BY product_category""",
    warehouse_id=warehouse_id,
    catalog=setting.DATABRICKS_CATALOG, schema=setting.DATABRICKS_SCHEMA_NAME,
    parameters=[StatementParameterListItem(name="segment", value="SMB")],
    disposition=Disposition.INLINE, format=Format.JSON_ARRAY, wait_timeout="50s",
)
while resp.status.state in (StatementState.PENDING, StatementState.RUNNING):  # warehouse starting
    time.sleep(3)
    resp = w.statement_execution.get_statement(resp.statement_id)
if resp.status.state != StatementState.SUCCEEDED:
    raise RuntimeError(resp.status.error.message if resp.status.error else resp.status.state)

columns = [c.name for c in resp.manifest.schema.columns]
rows, chunk = [], resp.result
while chunk is not None:                         # results can arrive in several chunks
    rows += chunk.data_array or []
    nxt = chunk.next_chunk_index
    chunk = w.statement_execution.get_statement_result_chunk_n(resp.statement_id, nxt) if nxt else None
```

Things to know about this route:

- `JSON_ARRAY` returns **every value as a string**. Convert using each column's `type_name`.
- Parameters must be **named** (`:segment`). Positional `?` markers aren't supported.
- `wait_timeout` must be 5–50 s (or `"0s"`). Longer waits are handled by polling `get_statement()`.
- `INLINE` results are for small result sets (about 25 MiB at most). Use `EXTERNAL_LINKS` for
  bigger ones.
- The SDK is **synchronous** and `WorkspaceClient` needs no `with`/`close()`. In FastAPI, create it
  once at startup (for example in a `lifespan` handler) and call it from `def` endpoints or with
  `asyncio.to_thread`.
- A token with only the `sql` scope can run statements, but `w.current_user.me()` is rejected. Test
  the connection with `SELECT current_user()` instead.

---

## Section 3: Front end (planned)

A single page that calls the `/api/*` endpoints and shows:

1. **Totals**: the FK-only total, the ontology total, and the revenue the FK query missed (amount
   and %).
2. **Chart**: FK vs ontology revenue for each segment, side by side.
3. **Why table**: each category, its path to Electronics, and whether the FK query counted it.
4. **Queries**: Query A and Query B side by side, with the extra join highlighted.

Serve the page from the same FastAPI app (`StaticFiles` mounted on `static/`) so the page and the
API share one origin and avoid CORS errors. If the page runs on a separate dev server, add
`CORSMiddleware` to FastAPI.

---

## Project structure

```text
.
├── README.md
├── .env                  # not committed
├── .env.example          # copy to .env and fill in
├── .gitignore
├── pyproject.toml        # uv project and dependencies
├── uv.lock               # pinned versions, committed
├── .python-version       # 3.12
├── sql/
│   └── setup.sql         # placeholder for the Section 1 script
├── app/
│   ├── __init__.py
│   ├── config.py         # Pydantic settings from .env / .env.<APP_ENV>
│   ├── db.py             # databricks-sql-connector connection + fetch_records()
│   ├── queries.py        # DataBricksSQL: metric view query, information_schema query
│   ├── main.py           # FastAPI app: GET /revenue; uvicorn entry point
│   └── models.py         # Pydantic response models (to do)
└── static/
    └── index.html        # Section 3 page (to do)
```

Planned additions: an `app/api/` package with one router per endpoint (`compare.py`, `gap.py`,
`ontology.py`), combined into one `/api` router in `app/main.py`.

---

## Extending the ontology

New categories need **one row each and no query changes**:

```sql
INSERT INTO workspace.ontology_poc.ontology_triples VALUES
  ('Smartwatch', 'is_a', 'Wearable'),
  ('Wearable',   'is_a', 'Electronics');
```

Any product tagged `Smartwatch` is counted as Electronics on the next query. With foreign keys
alone, every report would need its category list edited by hand.

The same pattern works for other hierarchies: employee reporting lines, account hierarchies,
regions (city → state → country), or parts inside assemblies.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `WITH RECURSIVE` not recognised | Recursive CTEs need Databricks Runtime 17.0 or later, or a current SQL warehouse. As a fallback, create `ontology_closure` as a table instead of a view and rebuild it whenever the triples change. |
| `RECURSION_LEVEL_LIMIT_EXCEEDED` | There is a cycle in `ontology_triples` (for example A is_a B and B is_a A). Remove it. |
| `Catalog 'workspace' not found` | Run `SELECT current_catalog();` and replace `workspace.` with your catalog name. |
| PK/FK constraint errors | Constraints need Unity Catalog. They do not work in `hive_metastore`. |
| Error mentioning `MEASURE` on the metric view | Every measure must be wrapped in `MEASURE()`, and every selected dimension must be in `GROUP BY`. `SELECT *` is not supported. |
| `ModuleNotFoundError: No module named 'app'` | Run from the project root with `uvicorn app.main:app` or `python -m app.main`, not `python app/main.py`. |
| `[Errno 48] Address already in use` | Another server is already on port 8000. Stop it (`lsof -i :8000` shows its PID), or start with `uvicorn ... --port 8001`. `python -m app.main` always uses 8000. |
| `/revenue` hangs on the first call | The serverless warehouse is starting. Wait and retry. |
| Connection or auth error on `/revenue` | Check `.env`: hostname, HTTP path and token. Settings are optional, so a missing value only fails at query time. Tokens expire, so generate a new one if needed. |
| Wrong `.env.<APP_ENV>` file loaded | `APP_ENV` must be set in the shell, not inside `.env` (see Configuration). |
| `total_revenue` is a string in JSON | Expected: `Decimal` is serialized as a string. Convert it in a response model if you need a number. |
| Browser shows a CORS error | Serve the page from FastAPI, or add `CORSMiddleware`. |
