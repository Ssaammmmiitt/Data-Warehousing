# Rules for querying the warehouse

Each rule comes with the reason, so you can tell when it applies. Column and table names are Snowflake GOLD (`MEDALLION_HIST_DB.GOLD`); the same ideas apply if you query the Postgres mirror (`gold.*`, lowercase). See [warehouse_schema.md](warehouse_schema.md) and [ASSUMPTIONS.md](ASSUMPTIONS.md).

---

**Use the transaction date.** Join `FCT_SALES.DAY_KY` to `DIM_DAY.DAY_KY` (or filter on `FCT_SALES.SALE_DT`). Trading is always reported by the day the sale happened. Do not use `INSERT_TS` / `UPDATE_TS` for periods - those are load audit timestamps, not business dates.

**Prefer calendar year, quarter and month.** `DIM_DAY` exposes `YEAR_NUM`, `QUARTER_NUM`, `MONTH_NUM`, `WEEK_OF_YEAR_NUM`. This project’s reports and recon slice by calendar year and quarter (`YEAR_NUM` / `QUARTER_NUM`). There are no separate ISO-week / ISO-year columns - if you need weeks, treat `WEEK_OF_YEAR_NUM` with `YEAR_NUM` carefully and say so; do not invent an ISO year.

**Pick the right version of an item or location.**

- Joining on `ITEM_KY` / `LOCN_KY` gives the version that was true on the day of the sale. Use this for “what was sold as Menswear *at the time*”.
- To group by **today’s** hierarchy (the usual case for a report), resolve the business id to the current row: `DIM_ITEM` on `ITEM_ID` with `CURRENT_FLG`, `DIM_LOCN` on `LOCN_ID` with `CURRENT_FLG`, then walk the snowflake parents (`SUBCATEGORY_KY` → `DIM_SUBCATEGORY` → `DIM_CATEGORY` → `DIM_DEPARTMENT`; `CITY_KY` → `DIM_CITY` → `DIM_REGION` → `DIM_DIVISION`) also preferring `CURRENT_FLG` on those tables when you need current names.
- Never join `FCT_SALES` to every SCD2 version of an item or location: totals by department (or region) then count some sales twice.
- When **counting or banding items**, use `ITEM_ID`, never `ITEM_KY` - one business item can have several keys over time.

**Use the brief’s names for location and product levels.** In this warehouse: **Region** = `DIVISION_NM`, **District** = `REGION_NM`, **Class** = `CATEGORY_NM`, **Subclass** = `SUBCATEGORY_NM`. `LOCN_TYPE` is `BUSINESS` or `WAREHOUSE`.

**Gold does not hold return lines.** Gate G6 quarantines negative `SOLD_QTY` before Gold. Sum `SOLD_QTY` and amounts as stored; do not invent return logic unless the question is about quarantine / rejected rows.

**Net Sales is gross minus discount; tax is separate.** As loaded, `NET_SALES_AMT` = `SALES_AMT - DISCOUNT_AMT` (HIST validation found 0 mismatches). Prefer `SUM(NET_SALES_AMT)`, or `SUM(SALES_AMT - DISCOUNT_AMT)` if you are proving the identity. Do not subtract `TAX_AMT` from net - tax is stored beside it, not inside it. Money columns are `NUMBER(18,2)` / `numeric(18,2)`: never use floating point for money or recon.

**Data runs up to the last load.** `AUDIT.C_LOAD_DATES` holds the high-water mark per target table (`LAST_LOAD_DT`, `LAST_RUN_DT`). “Today” in a question means the day after the latest loaded business date for the table you care about (usually `FCT_SALES`). `AUDIT.C_BATCH_LOG` has per-task attempt detail.

**Gold is clean; rejects live in Audit.** Rows that fail Silver/Gold gates go to quarantine / `AUDIT.C_REJ_TABLE`, not into `FCT_SALES`. Day-level recon (G11) ties Gold **plus** quarantined net back to the source file - do not expect Gold alone to equal the raw file when defects were planted.

**Prefer the aggregate when you only need daily grain.** `AGG_DAILY_ITEM_LOCN_SALES` is `(DAY_KY, ITEM_KY, LOCN_KY)` rolled up from `FCT_SALES` and must match it (G9). Use it for daily totals; use `FCT_SALES` when you need line, basket, discount-on-line, or customer grain.

**Personal data stays out of answers.** Do not list customers’ names, emails or phones (`CUSTOMER_NM`, `EMAIL_TXT`, `PHONE_NUM`); answer with totals, or with `CUSTOMER_ID` if a list is truly needed. `CUSTOMER_KY` is null when the shopper is not a loyalty member.
