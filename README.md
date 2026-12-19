# Databricks SDK

**Status: POC complete ✅**

This proof of concept defines revenue once, as a Unity Catalog **metric view**
(`workspace.ontology_poc.revenue_metrics`), and reads it from Python with the **Databricks SDK**. A
small FastAPI server uses the SDK to query the metric view on a Databricks SQL warehouse and returns
revenue by customer segment and product category as JSON.

The numbers also show why the project needs an **ontology layer**. Product categories are stored at
different levels of a hierarchy and sometimes under old names. A report that relies on foreign keys
alone counts only products tagged exactly `Electronics`, so it finds **₹126,100** of Electronics
revenue. The real figure is **₹21,876,100**.

---

## What was delivered

| Item | Status |
|---|---|
| Tables with PK/FK constraints, ontology triples and the closure view in `workspace.ontology_poc` | ✅ Built in Databricks |
| Metric view `revenue_metrics`: 10 dimensions, 13 measures, YAML spec v1.1 | ✅ Created in Unity Catalog |
| Python connection to the SQL warehouse through the Databricks SDK (`databricks-sql-connector`) | ✅ Working |
| `GET /revenue` endpoint that reads the metric view and returns JSON | ✅ Working, 39 rows returned |
| Revenue results checked against the source tables | ✅ Totals match |

---

## How it works

```mermaid
flowchart LR
    subgraph DBX["Databricks · workspace.ontology_poc"]
        T["customers · orders<br/>order_items · products"] --> MV["revenue_metrics<br/>(metric view)"]
        MV --- WH[Serverless SQL warehouse]
    end
    subgraph PY["Local Python app (FastAPI)"]
        SDK["Databricks SDK<br/>(databricks-sdk · databricks-sql-connector)"] --> API["GET /revenue"]
    end
    WH -- "SQL over HTTPS<br/>(token auth)" --> SDK
    API -- JSON --> C[Browser / curl]
```

1. **Databricks.** The `revenue_metrics` metric view holds the revenue logic: the joins,
   `quantity × unit_price`, and every measure. It stores no data, so each query recalculates from
   the live tables on the serverless SQL warehouse.
2. **Databricks SDK.** The Python app connects to the SQL warehouse with the Databricks SDK
   (`databricks-sql-connector`), using the hostname, HTTP path and token from `.env`. It sends one
   SQL query that asks the metric view for measures by dimension.
3. **FastAPI.** The warehouse evaluates the measures and sends the rows back through the SDK. The
   `GET /revenue` endpoint returns them as JSON to the browser or curl.

Because the logic lives in the view, the SQL editor, dashboards, Genie and this app all get the same
numbers.

---

## The metric view: `revenue_metrics`

> *Revenue metrics for the ontology POC. Grain is one order line; revenue = quantity x unit_price.*

**Source:** `order_items` joined to `orders` (one row per order line), with `customers` and
`products` joined on their foreign keys. Revenue is in **INR**.

### Dimensions (what you can group and filter by)

| Name | Meaning |
|---|---|
| `order_date`, `order_month`, `order_quarter`, `order_year`, `order_day_of_week` | When the order was placed |
| `customer_name`, `customer_segment`, `customer_city` | Who bought |
| `product_name`, `product_category` | What was bought |

### Measures (the numbers)

| Name | Definition |
|---|---|
| `total_revenue` | `SUM(quantity * unit_price)` |
| `list_price_revenue` | `SUM(quantity * product.list_price)` |
| `discount_amount` | List-price revenue minus total revenue |
| `discount_rate` | Discount amount ÷ list-price revenue |
| `units_sold` | `SUM(quantity)` |
| `order_count` | `COUNT(DISTINCT order_id)` |
| `order_line_count` | `COUNT(order_item_id)` |
| `customer_count` | `COUNT(DISTINCT customer_id)` |
| `product_count` | `COUNT(DISTINCT product_id)` |
| `avg_order_value` | Total revenue ÷ orders |
| `avg_selling_price` | Total revenue ÷ units sold |
| `revenue_per_customer` | Total revenue ÷ active customers |
| `avg_units_per_order` | Units sold ÷ orders |

Ratios are built from other measures with `MEASURE(...)`, so they are correct at any grouping level.
Every division uses `NULLIF(..., 0)` to avoid divide-by-zero errors. Each field also has a display
name and synonyms (for example *sales*, *AOV*, *basket size*), which lets Genie answer questions in
plain words.

### How the view is defined

The YAML definition is saved in the repo as [`sql/revenue_metrics.yaml`](sql/revenue_metrics.yaml).
The view is created with one statement, with that YAML between the `$$` markers.
`CREATE OR REPLACE` makes it safe to run again after changing the definition.

```sql
CREATE OR REPLACE VIEW workspace.ontology_poc.revenue_metrics
WITH METRICS
LANGUAGE YAML
AS $$
  -- YAML definition below
$$;
```

### YAML definition

The full definition, as stored in Unity Catalog and in
[`sql/revenue_metrics.yaml`](sql/revenue_metrics.yaml):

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
    synonyms:
      - month

  - name: order_quarter
    expr: "CONCAT(CAST(YEAR(order_date) AS STRING), '-Q', CAST(QUARTER(order_date)\
      \ AS STRING))"
    display_name: Order Quarter
    synonyms:
      - quarter

  - name: order_year
    expr: YEAR(order_date)
    display_name: Order Year
    synonyms:
      - year

  - name: order_day_of_week
    expr: "DATE_FORMAT(order_date, 'EEEE')"
    display_name: Order Day of Week

  - name: customer_name
    expr: customer.customer_name
    display_name: Customer
    synonyms:
      - client
      - buyer

  - name: customer_segment
    expr: customer.segment
    display_name: Customer Segment
    synonyms:
      - segment

  - name: customer_city
    expr: customer.city
    display_name: Customer City
    synonyms:
      - city
      - location

  - name: product_name
    expr: product.product_name
    display_name: Product
    synonyms:
      - item
      - sku

  - name: product_category
    expr: product.category
    display_name: Product Category
    synonyms:
      - category

measures:
  - name: total_revenue
    expr: SUM(quantity * unit_price)
    comment: "Net revenue: sum of quantity x unit_price over order lines."
    display_name: Total Revenue
    format:
      type: currency
      currency_code: INR
      decimal_places:
        type: exact
        places: 2
    synonyms:
      - revenue
      - sales
      - net sales
      - turnover

  - name: list_price_revenue
    expr: SUM(quantity * product.list_price)
    comment: What the same units would have earned at the product list price.
    display_name: Revenue at List Price
    format:
      type: currency
      currency_code: INR
      decimal_places:
        type: exact
        places: 2
    synonyms:
      - gross revenue
      - list revenue

  - name: discount_amount
    expr: MEASURE(list_price_revenue) - MEASURE(total_revenue)
    comment: List-price revenue minus net revenue.
    display_name: Discount Amount
    format:
      type: currency
      currency_code: INR
      decimal_places:
        type: exact
        places: 2
    synonyms:
      - discount
      - price reduction

  - name: discount_rate
    expr: "(MEASURE(list_price_revenue) - MEASURE(total_revenue)) / NULLIF(MEASURE(list_price_revenue),\
      \ 0)"
    comment: Discount amount as a share of list-price revenue.
    display_name: Discount Rate
    format:
      type: percentage
      decimal_places:
        type: max
        places: 1
    synonyms:
      - discount %

  - name: units_sold
    expr: SUM(quantity)
    display_name: Units Sold
    format:
      type: number
      decimal_places:
        type: max
        places: 2
    synonyms:
      - quantity
      - volume

  - name: order_count
    expr: COUNT(DISTINCT order_id)
    display_name: Orders
    format:
      type: number
      decimal_places:
        type: max
        places: 2
    synonyms:
      - number of orders
      - order volume

  - name: order_line_count
    expr: COUNT(order_item_id)
    display_name: Order Lines
    format:
      type: number
      decimal_places:
        type: max
        places: 2

  - name: customer_count
    expr: COUNT(DISTINCT source.customer_id)
    display_name: Active Customers
    format:
      type: number
      decimal_places:
        type: max
        places: 2
    synonyms:
      - buyers
      - unique customers

  - name: product_count
    expr: COUNT(DISTINCT source.product_id)
    display_name: Products Sold
    format:
      type: number
      decimal_places:
        type: max
        places: 2

  - name: avg_order_value
    expr: "MEASURE(total_revenue) / NULLIF(MEASURE(order_count), 0)"
    display_name: Average Order Value
    format:
      type: currency
      currency_code: INR
      decimal_places:
        type: exact
        places: 2
    synonyms:
      - AOV
      - basket value

  - name: avg_selling_price
    expr: "MEASURE(total_revenue) / NULLIF(MEASURE(units_sold), 0)"
    display_name: Average Selling Price
    format:
      type: currency
      currency_code: INR
      decimal_places:
        type: exact
        places: 2
    synonyms:
      - ASP
      - average unit price

  - name: revenue_per_customer
    expr: "MEASURE(total_revenue) / NULLIF(MEASURE(customer_count), 0)"
    display_name: Revenue per Customer
    format:
      type: currency
      currency_code: INR
      decimal_places:
        type: exact
        places: 2
    synonyms:
      - ARPC
      - average revenue per customer

  - name: avg_units_per_order
    expr: "MEASURE(units_sold) / NULLIF(MEASURE(order_count), 0)"
    display_name: Units per Order
    format:
      type: number
      decimal_places:
        type: max
        places: 2
    synonyms:
      - basket size
```

To view it in Databricks, open **Catalog → workspace → ontology_poc → revenue_metrics → Details →
Definition (YAML)**.

---

## Reading the metric view from Python

The query lives in [`app/queries.py`](app/queries.py). It has no joins and no revenue formula,
because the metric view supplies both:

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

[`app/db.py`](app/db.py) uses the Databricks SDK (`databricks-sql-connector`) to open a connection
to the SQL warehouse and returns each row as a dictionary. [`app/main.py`](app/main.py) exposes it as an endpoint:

```python
@app.get("/revenue")
def get_revenue() -> list[dict]:
    connectionSQL = DataBricksSQL()
    return fetch_records(connectionSQL.revenue_metrics_sql)
```

Rules for querying a metric view:

- Wrap every measure in `MEASURE()` and give it an alias.
- List the dimensions you want. `SELECT *` is not supported.
- Put every selected dimension in `GROUP BY`.

---

## Revenue results

Data fetched live from `GET /revenue` on 17 Dec 2026. The endpoint returned **39 rows**
(3 customer segments × 13 product categories). Amounts are in INR.

### Sample response

```json
[
  {
    "customer_segment": "Consumer",
    "product_category": "Laptop",
    "total_revenue": "2643000.00",
    "units_sold": 30,
    "order_count": 12
  },
  {
    "customer_segment": "Consumer",
    "product_category": "Notebook PC",
    "total_revenue": "1102000.00",
    "units_sold": 19,
    "order_count": 7
  }
]
```

`total_revenue` arrives as a string. The warehouse returns it as a `DECIMAL`, and FastAPI writes
decimals as strings so no precision is lost.

### Headline numbers

| Measure | Value |
|---|---:|
| Total revenue | ₹23,873,350 |
| Units sold | 779 |
| Customer segments | 3 |
| Product categories | 13 |

### Revenue by customer segment

| Segment | Revenue | Share | Units |
|---|---:|---:|---:|
| SMB | ₹9,569,600 | 40.1% | 329 |
| Enterprise | ₹7,658,800 | 32.1% | 239 |
| Consumer | ₹6,644,950 | 27.8% | 211 |
| **Total** | **₹23,873,350** | **100%** | **779** |

### Revenue by product category and segment

| Category | Consumer | Enterprise | SMB | Total | Units |
|---|---:|---:|---:|---:|---:|
| Laptop | 2,643,000 | 3,144,000 | 3,487,000 | **9,274,000** | 109 |
| Desktop | 780,000 | 1,430,000 | 1,755,000 | **3,965,000** | 61 |
| Notebook PC *(legacy name)* | 1,102,000 | 1,044,000 | 1,160,000 | **3,306,000** | 57 |
| Smartphone | 819,000 | 774,000 | 1,305,000 | **2,898,000** | 89 |
| Tablet | 512,000 | 512,000 | 512,000 | **1,536,000** | 48 |
| Desk | 392,000 | 420,000 | 644,000 | **1,456,000** | 52 |
| Chair | 192,000 | 60,000 | 252,000 | **504,000** | 42 |
| Cell Phone *(legacy name)* | 54,000 | 90,000 | 198,000 | **342,000** | 38 |
| Earbuds | 31,500 | 76,500 | 117,000 | **225,000** | 50 |
| Speaker | 72,000 | 54,000 | 78,000 | **204,000** | 34 |
| Electronics | 38,800 | 40,500 | 46,800 | **126,100** | 106 |
| Paper | 5,400 | 13,050 | 13,050 | **31,500** | 70 |
| Pen | 3,250 | 750 | 1,750 | **5,750** | 23 |
| **Total** | **6,644,950** | **7,658,800** | **9,569,600** | **23,873,350** | **779** |

Order counts are distinct counts, so they cannot be added across categories. To get the total number
of orders, query `MEASURE(order_count)` without the category dimension.

### Key findings

- **Laptops lead.** Laptop is the largest category at ₹9.27M, 38.8% of all revenue. Laptop, Desktop
  and Notebook PC together make up 69%.
- **SMB is the biggest segment** at ₹9.57M (40.1%), and it leads in 10 of the 13 categories.
- **Tablet revenue is the same in every segment**: ₹512,000 from 16 units each.
- **The `Electronics` tag holds very little revenue.** Only ₹126,100 (0.5%) is tagged exactly
  `Electronics`. Most electronics revenue is tagged with a more specific category such as `Laptop`
  or `Smartphone`, or with a legacy name. The next section explains why this matters.

---

## Why the ontology matters

The metric view groups by the category **as stored** on each product. To answer *"What is the total
Electronics revenue?"*, a report needs to know which categories belong to Electronics. Foreign keys
cannot tell it that. The ontology can:

| Category stored | Rolls up to Electronics through | Revenue |
|---|---|---:|
| Laptop, Desktop | Computer | ₹13,239,000 |
| Notebook PC | same as Laptop → Computer | ₹3,306,000 |
| Smartphone, Tablet | Mobile Device | ₹4,434,000 |
| Cell Phone | same as Smartphone → Mobile Device | ₹342,000 |
| Earbuds, Speaker | Audio | ₹429,000 |
| Electronics | tagged directly | ₹126,100 |
| Chair, Desk, Paper, Pen | *not Electronics (Furniture, Stationery)* | excluded |

**Electronics revenue by segment:**

| Segment | Foreign keys only (`category = 'Electronics'`) | With the ontology | Missed by foreign keys |
|---|---:|---:|---:|
| Consumer | 38,800 | 6,052,300 | 6,013,500 |
| Enterprise | 40,500 | 7,165,000 | 7,124,500 |
| SMB | 46,800 | 8,658,800 | 8,612,000 |
| **Total** | **126,100** | **21,876,100** | **21,750,000** |

A foreign-key-only report misses **99.4%** of Electronics revenue. The ontology total
(₹21,876,100) equals the hand-checked ground truth for products 1 to 12, which are the electronics
products.

---

## Run it locally

The app is managed and run with [uv](https://docs.astral.sh/uv/). uv installs Python, creates the
virtual environment (`.venv`) and installs the exact versions pinned in `uv.lock`, so there is no
`pip install` or manual `venv` step.

Requirements: uv, a Databricks SQL warehouse, and a personal access token. Python 3.12 is pinned in
`.python-version`; uv downloads it if it is not already installed.

### 1. Install uv

```bash
brew install uv                                    # macOS
# or
curl -LsSf https://astral.sh/uv/install.sh | sh    # macOS / Linux
```

### 2. Install dependencies and configure

```bash
uv sync                  # creates .venv and installs app + dev dependencies from uv.lock
cp .env.example .env     # then fill in the values below
```

### 3. Start the API

```bash
uv run uvicorn app.main:app --reload --port 8000   # start the API with auto-reload
# or
uv run python -m app.main                          # same thing, through main() in app/main.py
```

`uv run` runs the command inside the project's virtual environment, so you do not need to activate
`.venv` first. Then call the API:

```bash
curl http://localhost:8000/api/v1/datapackages     # rows from the data_packages table
```

Once the server is running, open <http://localhost:8000/docs> for the interactive API docs. The
first request can take a little longer while the serverless warehouse starts.

### Environment variables

Settings are read from `.env`, then from `.env.<APP_ENV>` (for example `.env.dev`), which overrides
it. `APP_ENV` defaults to `dev`.

| Variable | Where to find it |
|---|---|
| `APP_ENV` | `dev` by default; picks which `.env.<APP_ENV>` file is loaded |
| `DATABRICKS_SERVER_HOSTNAME` | Your workspace URL |
| `DATABRICKS_HTTP_PATH` | SQL Warehouses → your warehouse → **Connection details** |
| `DATABRICKS_TOKEN` | User settings → **Developer** → **Access tokens** |
| `DATABRICKS_CATALOG` | `workspace` |
| `DATABRICKS_SCHEMA_NAME` | `ontology_poc` |

Never commit `.env` or `.env.<APP_ENV>` files. Both are already in `.gitignore`.

### Managing dependencies with uv

```bash
uv add <package>                     # add a runtime dependency
uv add --dev <package>               # add a dev-only tool (like ruff or pre-commit)
uv remove <package>                  # remove a dependency
uv lock --upgrade-package <package>  # upgrade one package in uv.lock
uv sync                              # bring .venv in line with uv.lock after pulling changes
```

Commit `pyproject.toml` and `uv.lock` together. The `uv-lock` pre-commit hook fails the commit if
they are out of sync.

---

## Development

Formatting, linting and commit message checks run as git hooks through
[pre-commit](https://pre-commit.com/). Set them up once after cloning:

```bash
uv sync                       # installs dev tools too (ruff, pre-commit, pytest)
uv run pre-commit install     # installs the pre-commit and commit-msg hooks
```

What runs on every commit:

| Hook | What it does |
|---|---|
| `ruff-check` | Lints Python and auto-fixes what it can (imports, pyupgrade, bugbear, naming) |
| `ruff-format` | Formats Python code |
| `trailing-whitespace`, `end-of-file-fixer`, `mixed-line-ending` | File hygiene |
| `check-yaml`, `check-toml`, `check-merge-conflict` | Syntax and leftover conflict markers |
| `detect-private-key`, `check-added-large-files` | Stops secrets and large files from being committed |
| `uv-lock` | Keeps `uv.lock` in sync with `pyproject.toml` |
| `conventional-pre-commit` | Checks the commit message (`commit-msg` stage) |

Ruff settings live under `[tool.ruff]` in `pyproject.toml`. To run the tools by hand:

```bash
uv run ruff format .                  # format
uv run ruff check . --fix             # lint and auto-fix
uv run pre-commit run --all-files     # run every hook on the whole repo
uv run pytest                         # run the tests (no Databricks connection needed)
```

Requests flow one way: **endpoint → service → repository**. Endpoints get their service through
`Depends()` (see `app/api/deps.py`), so tests swap in fakes with `app.dependency_overrides`.

### Commit messages

Commit messages must follow [Conventional Commits](https://www.conventionalcommits.org/):

```text
<type>(<optional scope>): <description>
```

Allowed types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`,
`chore`, `revert`. Examples:

```text
feat(api): add revenue by segment endpoint
fix: handle empty result sets from the warehouse
chore: bump databricks-sdk
```

A commit with a message like `updated stuff` is rejected by the `commit-msg` hook.

---

## Project structure

```text
.
├── app/
│   ├── main.py                     # FastAPI app; mounts the v1 API, maps Databricks errors to 502
│   ├── api/
│   │   ├── deps.py                 # Depends() providers: shared repository, services
│   │   └── v1/
│   │       ├── routes.py           # v1 router that includes every endpoint module
│   │       └── endpoints/
│   │           └── data_packages.py  # GET /api/v1/datapackages (HTTP layer only)
│   └── core/
│       ├── config.py               # settings loaded from .env and .env.<APP_ENV>
│       ├── repo/
│       │   └── databricks.py       # data access: Databricks client, runs SQL, maps results
│       ├── schemas/
│       │   └── query_result.py     # Pydantic response model (columns + rows)
│       └── services/
│           └── data_package_service.py  # business logic and the SQL each use case runs
├── tests/                          # pytest: API tests (fakes) and repository unit tests
├── sql/
│   ├── revenue_metrics.yaml        # metric view definition (YAML)
│   └── setup.sql                   # placeholder for the table setup script
├── static/index.html               # front end (to do)
├── .env.example                    # template for .env
├── .pre-commit-config.yaml         # git hooks: ruff, file checks, commit message check
├── .python-version                 # Python version uv uses (3.12)
├── pyproject.toml                  # dependencies and ruff settings
└── uv.lock                         # pinned dependency versions (managed by uv)
```
