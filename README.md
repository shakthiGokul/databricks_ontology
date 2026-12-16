# Ontology vs Foreign Keys: Revenue POC on Databricks

A proof of concept showing that **foreign keys alone give the wrong revenue number** when product categories are stored at different levels of a hierarchy, or under old (legacy) names. Adding a small **ontology layer** fixes the number without changing the tables.

The business question:

> **What is the total Electronics revenue for each customer segment?**

- **Foreign keys only:** the query joins the tables correctly, but it only counts products tagged exactly `Electronics`. Laptops, phones, tablets, earbuds and legacy categories are all missed.
- **With the ontology:** the same query plus one extra join. Every product that rolls up to Electronics is counted, at any depth and under any old name.

---

## Key concepts

| Term | Meaning in this project |
|---|---|
| **Foreign key** | Tells Databricks *how tables join* (an order belongs to a customer). In Unity Catalog it is informational and not enforced. It knows nothing about what a category *means*. |
| **Ontology** | Tells Databricks *what things mean*. For example, a Laptop is a kind of Computer, a Computer is a kind of Electronics, and "Cell Phone" is an old name for "Smartphone". |
| **Triple** | One ontology fact stored as a row: `subject, predicate, object`, for example `Laptop, is_a, Computer`. |
| **Closure** | Every ancestor of every concept, at any depth, worked out with a recursive query. For example, `Cell Phone > Smartphone > Mobile Device > Electronics`. |

---

## Architecture

```mermaid
flowchart LR
    subgraph S1["Section 1: Databricks (Unity Catalog)"]
        T1[customers] --- T2[orders] --- T3[order_items] --- T4[products]
        O1[ontology_triples] --> O2[ontology_closure view]
    end
    subgraph S2["Section 2: Local Python server (FastAPI)"]
        API["/api/compare<br/>/api/gap<br/>/api/ontology"]
    end
    subgraph S3["Section 3: Front end"]
        UI[Comparison page]
    end
    S1 -- databricks-sql-connector --> S2
    S2 -- JSON over HTTP --> S3
```

| Section | What it does | Where it runs |
|---|---|---|
| 1. Data | Creates the revenue tables (with PK/FK), the ontology triples and the closure view | Databricks SQL editor |
| 2. Server | Runs the FK-only and ontology queries and returns the results as JSON | Locally (Python) |
| 3. Front end | Shows both answers side by side and explains the gap | Browser, served by the local server |

---

## Section 1: Data model (Databricks)

All objects live in **`workspace.ontology_poc`** (catalog `workspace`, schema `ontology_poc`).

> Check your catalog name first with `SELECT current_catalog();`. If it is not `workspace`, replace `workspace.` everywhere with your catalog name.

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
- **200 orders** across 2026 with 1 to 3 lines each. The data is generated deterministically with `pmod(hash(...))`, so every run gives the same numbers.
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

A recursive CTE walks up the hierarchy until there are no more parents. Each round takes only the rows found in the previous round and goes up one level.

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

A view is used instead of a table so the closure is always current. A new triple is picked up on the next query, with no rebuild step.

### How to set it up

1. Open the Databricks SQL editor on a SQL warehouse (Unity Catalog enabled).
2. Paste the Section 1 prompt (`ontology_poc_prompt.txt`) into the Databricks Assistant to generate the setup script.
3. Run the script top to bottom.
4. Check the validation output at the end of the script:

| Check | Expected |
|---|---|
| Row counts | 30 customers, 16 products, 200 orders, 200 to 600 order items, 15 triples |
| `fk_only` | Much smaller than the other two |
| `ontology` | **Equal to `ground_truth`** |
| `ground_truth` (products 1 to 12, counted by hand) | Equal to `ontology` |

`ground_truth` is the independent proof: products 1 to 12 really are all electronics, so the correct answer must match it.

---

## Section 2: Local Python server

### Requirements

The project is managed with [uv](https://docs.astral.sh/uv/). Dependencies are declared in `pyproject.toml` and pinned in `uv.lock`, and the Python version (3.12) is pinned in `.python-version`.

```bash
uv sync
```

This creates `.venv` with Python 3.12 and installs `fastapi`, `uvicorn`, `databricks-sql-connector`, `pydantic`, `pydantic-settings` and `python-dotenv`. To add another package later, run `uv add <package>`.

### Configuration

Copy `.env.example` to `.env` in the project root (`cp .env.example .env`) and fill in the values. **Never commit `.env`.** It is already in `.gitignore`.

```env
DATABRICKS_SERVER_HOSTNAME=<your-workspace>.cloud.databricks.com
DATABRICKS_HTTP_PATH=/sql/1.0/warehouses/<warehouse-id>
DATABRICKS_TOKEN=<personal-access-token>
```

- **Hostname:** your workspace URL without `https://`.
- **HTTP path:** SQL Warehouses → your warehouse → **Connection details**.
- **Token:** your user settings → **Developer** → **Access tokens**.
- **Optional:** `DATABRICKS_CATALOG` (default `workspace`) and `DATABRICKS_SCHEMA_NAME` (default `ontology_poc`).

`app/config.py` loads these into a Pydantic `Settings` object (`get_settings()`). It fails at startup with a clear error if a required value is missing, and it accepts a hostname pasted with `https://`.

The token stays on the server. The front end never sees it.

### API contract

| Endpoint | Response |
|---|---|
| `GET /api/compare` | `{ "segments": [{ "segment", "fk_revenue", "ontology_revenue" }], "totals": { "fk_revenue", "ontology_revenue", "missed", "missed_pct" }, "sql": { "fk", "ontology" } }` |
| `GET /api/gap` | `[{ "category", "path", "counted_by_fk", "revenue" }]` |
| `GET /api/ontology` | `[{ "subject", "predicate", "object" }]` |

Databricks returns `DECIMAL` values as Python `Decimal`. Convert them to `float` before returning JSON.

### Queries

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

### Run

```bash
uv run uvicorn app.main:app --reload --port 8000
```

---

## Section 3: Front end

A single page that calls the three endpoints and shows:

1. **Totals**: the FK-only total, the ontology total, and the revenue the FK query missed (amount and %).
2. **Chart**: FK vs ontology revenue for each segment, side by side.
3. **Why table**: each category, its path to Electronics, and whether the FK query counted it.
4. **Queries**: Query A and Query B side by side, with the extra join highlighted.

Serve the page from the same FastAPI app (static files) so the page and the API share one origin and avoid CORS errors. If the page runs on a separate dev server, add `CORSMiddleware` to FastAPI.

Open `http://localhost:8000` once the server is running.

---

## Suggested project structure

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
│   └── setup.sql         # generated in Section 1
├── app/
│   ├── __init__.py
│   ├── config.py         # Pydantic settings from .env
│   ├── main.py           # FastAPI app: adds the API router, serves static/
│   ├── api/              # one router per endpoint, all under /api
│   │   ├── __init__.py   # combines the routers into api_router
│   │   ├── compare.py    # GET /api/compare
│   │   ├── gap.py        # GET /api/gap
│   │   └── ontology.py   # GET /api/ontology
│   ├── models.py         # Pydantic response models
│   ├── db.py             # Databricks connection
│   └── queries.py        # Queries A, B and C
└── static/
    └── index.html        # Section 3 page
```

---

## Extending the ontology

New categories need **one row each and no query changes**:

```sql
INSERT INTO workspace.ontology_poc.ontology_triples VALUES
  ('Smartwatch', 'is_a', 'Wearable'),
  ('Wearable',   'is_a', 'Electronics');
```

Any product tagged `Smartwatch` is counted as Electronics on the next query. With foreign keys alone, every report would need its category list edited by hand.

The same pattern works for other hierarchies: employee reporting lines, account hierarchies, regions (city → state → country), or parts inside assemblies.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `WITH RECURSIVE` not recognised | Recursive CTEs need Databricks Runtime 17.0 or later, or a current SQL warehouse. As a fallback, create `ontology_closure` as a table instead of a view and rebuild it whenever the triples change. |
| `RECURSION_LEVEL_LIMIT_EXCEEDED` | There is a cycle in `ontology_triples` (for example A is_a B and B is_a A). Remove it. |
| `Catalog 'workspace' not found` | Run `SELECT current_catalog();` and replace `workspace.` with your catalog name. |
| PK/FK constraint errors | Constraints need Unity Catalog. They do not work in `hive_metastore`. |
| `Object of type Decimal is not JSON serializable` | Convert revenue values to `float` in Python before returning them. |
| Browser shows a CORS error | Serve the page from FastAPI, or add `CORSMiddleware`. |
