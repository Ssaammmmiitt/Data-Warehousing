# Warehouse schema

The Gold layer of the retail warehouse, in the `GOLD` schema of Snowflake
(`MEDALLION_HIST_DB.GOLD`). One primary sales fact, supporting inventory/price
facts, and dimensions in a **snowflake** (hierarchies live in their own tables,
not denormalised onto the leaf). Control tables sit in `AUDIT`. Read
[rules.md](rules.md) before writing SQL against it.

Brief vs warehouse names: **Region** = `DIVISION_NM`, **District** = `REGION_NM`,
**Class** = `CATEGORY_NM`, **Subclass** = `SUBCATEGORY_NM`.

Join sketch (sales → leaf dims → parents):

```text
FCT_SALES
  ├─ DAY_KY      → DIM_DAY
  ├─ ITEM_KY     → DIM_ITEM → SUBCATEGORY_KY → DIM_SUBCATEGORY
  │                              → CATEGORY_KY → DIM_CATEGORY
  │                              → DEPARTMENT_KY → DIM_DEPARTMENT
  ├─ LOCN_KY     → DIM_LOCN → CITY_KY → DIM_CITY
  │                              → REGION_KY → DIM_REGION
  │                              → DIVISION_KY → DIM_DIVISION
  └─ CUSTOMER_KY → DIM_CUSTOMER   (nullable)
```

---

## Facts

### GOLD.FCT_SALES

One row per transaction line: one item, at one location, on one day.
PK `SALES_LINE_KY`. Business key `(TRANSACTION_ID, LINE_NUM)`. Clustered by `DAY_KY`.

| Column | Type | Meaning |
|---|---|---|
| `SALES_LINE_KY` | `NUMBER(38,0)` | Surrogate PK |
| `TRANSACTION_ID` | `VARCHAR(50)` | The basket; one transaction can have several lines |
| `LINE_NUM` | `NUMBER(10,0)` | Line number within the transaction |
| `DAY_KY` | `NUMBER(8,0)` | FK → `DIM_DAY.DAY_KY` (YYYYMMDD) |
| `SALE_DT` | `DATE` | Calendar date of the sale (= `DIM_DAY.CALENDAR_DT`) |
| `ITEM_KY` | `NUMBER(38,0)` | FK → `DIM_ITEM.ITEM_KY` (version on the sale day) |
| `LOCN_KY` | `NUMBER(38,0)` | FK → `DIM_LOCN.LOCN_KY` (version on the sale day) |
| `CUSTOMER_KY` | `NUMBER(38,0)` | FK → `DIM_CUSTOMER.CUSTOMER_KY`; null if not a loyalty member |
| `SOLD_QTY` | `NUMBER(18,3)` | Units sold |
| `UNIT_PRICE_AMT` | `NUMBER(18,2)` | Unit price on the line |
| `DISCOUNT_AMT` | `NUMBER(18,2)` | Discount on the line |
| `SALES_AMT` | `NUMBER(18,2)` | Gross = price × units, before discount |
| `TAX_AMT` | `NUMBER(18,2)` | Tax on the line (not inside net) |
| `NET_SALES_AMT` | `NUMBER(18,2)` | Gross minus discount, as loaded |
| `INSERT_TS` | `TIMESTAMP_NTZ` | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` | Load audit |

### GOLD.FCT_INVENTORY

Soft-close inventory: never delete; close then insert. PK `INVENTORY_KY`.
Unique `(ITEM_KY, LOCN_KY, SNAPSHOT_DT)`. Clustered by `SNAPSHOT_DT`.

| Column | Type | Meaning |
|---|---|---|
| `INVENTORY_KY` | `NUMBER(38,0)` | Surrogate PK |
| `ITEM_KY` | `NUMBER(38,0)` | FK → `DIM_ITEM.ITEM_KY` |
| `LOCN_KY` | `NUMBER(38,0)` | FK → `DIM_LOCN.LOCN_KY` |
| `SNAPSHOT_DT` | `DATE` | Business date of this inventory version |
| `ON_HAND_QTY` | `NUMBER(18,3)` | On-hand quantity |
| `RESERVED_QTY` | `NUMBER(18,3)` | Reserved quantity |
| `IN_TRANSIT_QTY` | `NUMBER(18,3)` | In-transit quantity |
| `AVAILABLE_QTY` | `NUMBER(18,3)` | Available quantity |
| `EFFECTIVE_END_DT` | `DATE` | Open row ends at `9999-12-31` until closed |
| `CURRENT_FLG` | `BOOLEAN` | True for the open version of the position |
| `INSERT_TS` | `TIMESTAMP_NTZ` | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` | Load audit |

### GOLD.FCT_PRICE

Price periods by item × location. PK `PRICE_KY`.
Unique `(ITEM_KY, LOCN_KY, EFFECTIVE_START_DT)`. G10 checks no overlapping periods.

| Column | Type | Meaning |
|---|---|---|
| `PRICE_KY` | `NUMBER(38,0)` | Surrogate PK |
| `ITEM_KY` | `NUMBER(38,0)` | FK → `DIM_ITEM.ITEM_KY` |
| `LOCN_KY` | `NUMBER(38,0)` | FK → `DIM_LOCN.LOCN_KY` |
| `UNIT_PRICE_AMT` | `NUMBER(18,2)` | Shelf / unit price |
| `PROMO_PRICE_AMT` | `NUMBER(18,2)` | Promo price; nullable |
| `EFFECTIVE_START_DT` | `DATE` | Period start |
| `EFFECTIVE_END_DT` | `DATE` | Period end (`9999-12-31` while current) |
| `CURRENT_FLG` | `BOOLEAN` | True for the open price period |
| `INSERT_TS` | `TIMESTAMP_NTZ` | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` | Load audit |

---

## Date dimension

### GOLD.DIM_DAY

One row per calendar day. SCD0 (seeded; no STG/TMP). PK `DAY_KY`.

| Column | Type | Meaning |
|---|---|---|
| `DAY_KY` | `NUMBER(8,0)` | PK, YYYYMMDD |
| `CALENDAR_DT` | `DATE` | Calendar date |
| `DAY_OF_MONTH` | `NUMBER(2,0)` | Day of month 1–31 |
| `DAY_OF_WEEK_NUM` | `NUMBER(1,0)` | Day of week number |
| `DAY_OF_WEEK_NM` | `VARCHAR(20)` | Day of week name |
| `WEEK_OF_YEAR_NUM` | `NUMBER(2,0)` | Week of year |
| `MONTH_NUM` | `NUMBER(2,0)` | Month 1–12 |
| `MONTH_NM` | `VARCHAR(20)` | Month name |
| `QUARTER_NUM` | `NUMBER(1,0)` | Quarter 1–4 |
| `YEAR_NUM` | `NUMBER(4,0)` | Calendar year |
| `WEEKEND_FLG` | `BOOLEAN` | Weekend flag |
| `HOLIDAY_FLG` | `BOOLEAN` | Holiday flag |

---

## Product hierarchy

`DIM_DEPARTMENT` → `DIM_CATEGORY` → `DIM_SUBCATEGORY` → `DIM_ITEM` (leaf).
All hierarchy dims are SCD2.

### GOLD.DIM_DEPARTMENT

Product hierarchy root. PK `DEPARTMENT_KY`.

| Column | Type | Meaning |
|---|---|---|
| `DEPARTMENT_KY` | `NUMBER(38,0)` | Surrogate PK |
| `DEPARTMENT_ID` | `VARCHAR(50)` | Business id |
| `DEPARTMENT_NM` | `VARCHAR(200)` | Department name |
| `DEPARTMENT_DESC` | `VARCHAR(500)` | Description |
| `EFFECTIVE_START_DT` | `DATE` | Version start |
| `EFFECTIVE_END_DT` | `DATE` | Version end |
| `CURRENT_FLG` | `BOOLEAN` | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` | Load audit |

### GOLD.DIM_CATEGORY

Class (brief name). PK `CATEGORY_KY`. Parent = `DIM_DEPARTMENT`.

| Column | Type | Meaning |
|---|---|---|
| `CATEGORY_KY` | `NUMBER(38,0)` | Surrogate PK |
| `CATEGORY_ID` | `VARCHAR(50)` | Business id |
| `CATEGORY_NM` | `VARCHAR(200)` | Class name |
| `CATEGORY_DESC` | `VARCHAR(500)` | Description |
| `DEPARTMENT_KY` | `NUMBER(38,0)` | FK → `DIM_DEPARTMENT.DEPARTMENT_KY` |
| `EFFECTIVE_START_DT` | `DATE` | Version start |
| `EFFECTIVE_END_DT` | `DATE` | Version end |
| `CURRENT_FLG` | `BOOLEAN` | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` | Load audit |

### GOLD.DIM_SUBCATEGORY

Subclass (brief name). PK `SUBCATEGORY_KY`. Parent = `DIM_CATEGORY`.

| Column | Type | Meaning |
|---|---|---|
| `SUBCATEGORY_KY` | `NUMBER(38,0)` | Surrogate PK |
| `SUBCATEGORY_ID` | `VARCHAR(50)` | Business id |
| `SUBCATEGORY_NM` | `VARCHAR(200)` | Subclass name |
| `SUBCATEGORY_DESC` | `VARCHAR(500)` | Description |
| `CATEGORY_KY` | `NUMBER(38,0)` | FK → `DIM_CATEGORY.CATEGORY_KY` |
| `EFFECTIVE_START_DT` | `DATE` | Version start |
| `EFFECTIVE_END_DT` | `DATE` | Version end |
| `CURRENT_FLG` | `BOOLEAN` | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` | Load audit |

### GOLD.DIM_ITEM

One row per item **version** (SCD2). Leaf via `SUBCATEGORY_KY`.
`ITEM_DESC` is SCD1 (in-place); other tracked attributes open a new version.
`SIZE_NM` and `COLOUR_NM` sit on the item, outside the hierarchy.
PK `ITEM_KY`.

| Column | Type | Meaning |
|---|---|---|
| `ITEM_KY` | `NUMBER(38,0)` | Surrogate PK (version) |
| `ITEM_ID` | `VARCHAR(50)` | Business item id (stable across versions) |
| `ITEM_NM` | `VARCHAR(200)` | Item name |
| `ITEM_DESC` | `VARCHAR(1000)` | Description (SCD1) |
| `BRAND_NM` | `VARCHAR(100)` | Brand |
| `ITEM_TYPE` | `VARCHAR(50)` | Item type |
| `SUBCATEGORY_KY` | `NUMBER(38,0)` | FK → `DIM_SUBCATEGORY.SUBCATEGORY_KY` |
| `ACTIVE_FLG` | `BOOLEAN` | Active flag |
| `SIZE_NM` | `VARCHAR(50)` | Size (not in hierarchy) |
| `COLOUR_NM` | `VARCHAR(50)` | Colour (not in hierarchy) |
| `EFFECTIVE_START_DT` | `DATE` | Version start |
| `EFFECTIVE_END_DT` | `DATE` | Version end |
| `CURRENT_FLG` | `BOOLEAN` | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` | Load audit |

---

## Location hierarchy

`DIM_DIVISION` → `DIM_REGION` → `DIM_CITY` → `DIM_LOCN` (leaf).
All hierarchy dims are SCD2.

### GOLD.DIM_DIVISION

Region in the brief. PK `DIVISION_KY`.

| Column | Type | Meaning |
|---|---|---|
| `DIVISION_KY` | `NUMBER(38,0)` | Surrogate PK |
| `DIVISION_ID` | `VARCHAR(50)` | Business id |
| `DIVISION_NM` | `VARCHAR(200)` | Region name (brief) |
| `EFFECTIVE_START_DT` | `DATE` | Version start |
| `EFFECTIVE_END_DT` | `DATE` | Version end |
| `CURRENT_FLG` | `BOOLEAN` | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` | Load audit |

### GOLD.DIM_REGION

District in the brief. PK `REGION_KY`. Parent = `DIM_DIVISION`.

| Column | Type | Meaning |
|---|---|---|
| `REGION_KY` | `NUMBER(38,0)` | Surrogate PK |
| `REGION_ID` | `VARCHAR(50)` | Business id |
| `REGION_NM` | `VARCHAR(200)` | District name (brief) |
| `DIVISION_KY` | `NUMBER(38,0)` | FK → `DIM_DIVISION.DIVISION_KY` |
| `EFFECTIVE_START_DT` | `DATE` | Version start |
| `EFFECTIVE_END_DT` | `DATE` | Version end |
| `CURRENT_FLG` | `BOOLEAN` | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` | Load audit |

### GOLD.DIM_CITY

PK `CITY_KY`. Parent = `DIM_REGION`.

| Column | Type | Meaning |
|---|---|---|
| `CITY_KY` | `NUMBER(38,0)` | Surrogate PK |
| `CITY_ID` | `VARCHAR(50)` | Business id |
| `CITY_NM` | `VARCHAR(200)` | City name |
| `STATE_PROVINCE_NM` | `VARCHAR(100)` | State / province |
| `COUNTRY_NM` | `VARCHAR(100)` | Country |
| `REGION_KY` | `NUMBER(38,0)` | FK → `DIM_REGION.REGION_KY` |
| `EFFECTIVE_START_DT` | `DATE` | Version start |
| `EFFECTIVE_END_DT` | `DATE` | Version end |
| `CURRENT_FLG` | `BOOLEAN` | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` | Load audit |

### GOLD.DIM_LOCN

One row per location **version** (SCD2). Leaf via `CITY_KY`.
`LOCN_TYPE` is `BUSINESS` or `WAREHOUSE`. PK `LOCN_KY`.

| Column | Type | Meaning |
|---|---|---|
| `LOCN_KY` | `NUMBER(38,0)` | Surrogate PK (version) |
| `LOCN_ID` | `VARCHAR(50)` | Business location id |
| `LOCN_NM` | `VARCHAR(200)` | Location name |
| `LOCN_TYPE` | `VARCHAR(50)` | `BUSINESS` or `WAREHOUSE` |
| `ADDRESS_TXT` | `VARCHAR(500)` | Address |
| `POSTAL_CD` | `VARCHAR(20)` | Postal code |
| `CITY_KY` | `NUMBER(38,0)` | FK → `DIM_CITY.CITY_KY` |
| `ACTIVE_FLG` | `BOOLEAN` | Active flag |
| `EFFECTIVE_START_DT` | `DATE` | Version start |
| `EFFECTIVE_END_DT` | `DATE` | Version end |
| `CURRENT_FLG` | `BOOLEAN` | Current version |
| `INSERT_TS` | `TIMESTAMP_NTZ` | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` | Load audit |

---

## Customer

### GOLD.DIM_CUSTOMER

One row per loyalty customer (SCD1 `MERGE`). PK `CUSTOMER_KY`.
`CUSTOMER_TYPE` includes `GOLD_STAR`, `EXECUTIVE`, `BUSINESS`.
Names, emails and phones are personal data.

| Column | Type | Meaning |
|---|---|---|
| `CUSTOMER_KY` | `NUMBER(38,0)` | Surrogate PK |
| `CUSTOMER_ID` | `VARCHAR(50)` | Business customer id |
| `CUSTOMER_NM` | `VARCHAR(200)` | Full name (PII) |
| `CUSTOMER_TYPE` | `VARCHAR(50)` | Loyalty type |
| `EMAIL_TXT` | `VARCHAR(254)` | Email (PII) |
| `PHONE_NUM` | `VARCHAR(30)` | Phone (PII) |
| `LAST_SEEN_DT` | `DATE` | Last seen date |
| `INSERT_TS` | `TIMESTAMP_NTZ` | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` | Load audit |

---

## Aggregate and view

### GOLD.AGG_DAILY_ITEM_LOCN_SALES

Daily rollup of `FCT_SALES` by `(DAY_KY, ITEM_KY, LOCN_KY)`. Must match the fact (G9).
PK `(DAY_KY, ITEM_KY, LOCN_KY)`. Clustered by `DAY_KY`.

| Column | Type | Meaning |
|---|---|---|
| `DAY_KY` | `NUMBER(8,0)` | Day |
| `ITEM_KY` | `NUMBER(38,0)` | Item version |
| `LOCN_KY` | `NUMBER(38,0)` | Location version |
| `SALES_LINE_CNT` | `NUMBER(38,0)` | Line count |
| `SOLD_QTY` | `NUMBER(18,3)` | Units |
| `SALES_AMT` | `NUMBER(18,2)` | Gross sales |
| `DISCOUNT_AMT` | `NUMBER(18,2)` | Discount |
| `TAX_AMT` | `NUMBER(18,2)` | Tax |
| `NET_SALES_AMT` | `NUMBER(18,2)` | Net sales |
| `INSERT_TS` | `TIMESTAMP_NTZ` | Load audit |
| `UPDATE_TS` | `TIMESTAMP_NTZ` | Load audit |

### GOLD.VW_DAILY_ITEM_LOCN_SALES

Live view with the same grain as the aggregate (always matches `FCT_SALES`):

`DAY_KY`, `ITEM_KY`, `LOCN_KY`, `SALES_LINE_CNT`, `SOLD_QTY`, `SALES_AMT`,
`DISCOUNT_AMT`, `TAX_AMT`, `NET_SALES_AMT`.

---

## AUDIT (control; not Gold)

| Table | Meaning |
|---|---|
| `C_BATCH_LOG` | One row per task attempt |
| `C_LOAD_DATES` | High-water mark per target table |
| `C_REJ_TABLE` | Rejected rows from gates |
| `RECON_DAILY_CHECKS` | G11 reconciliation checks per business day |
