-- =====================================================================================================
-- Report 2 (Item & Location Distribution) — SQL reconciliation
--
-- Paired with validate_report2.dax: check S01 here = check D01 there, and so on. Values must be equal.
-- Run the whole worksheet in Snowsight, or let evidence/report2_validation.py run it and fill
-- evidence/report2/REPORT2_UAT.md. Read-only on GOLD; work tables are TEMPORARY (session only).
--
-- Band rule (same as DAX `Band Engine`): per quarter, items (ITEM_ID, so SCD2 versions merge) are ranked by
-- Net Sales. A = Net Sales of the items ranked above it < 80% of the positive total, B < 95%, else C.
-- Net Sales <= 0 = D. Bands are ranked once for the page scope, then split by the dimension.
-- Brief naming: Region = DIVISION_NM, District = REGION_NM.
-- =====================================================================================================

USE DATABASE MEDALLION_HIST_DB;
USE SCHEMA GOLD;

SET (YR, QN) = (2026, 4);
SET SEL_Q = $YR * 4 + $QN;

-- Fact lines with the flattened item and store hierarchies -------------------------------------------
CREATE OR REPLACE TEMPORARY TABLE T_LINE AS
SELECT d.YEAR_NUM, d.YEAR_NUM * 4 + d.QUARTER_NUM AS QIDX,
       d.YEAR_NUM || ' Q' || d.QUARTER_NUM AS QLBL,
       f.SALE_DT, f.TRANSACTION_ID, f.LINE_NUM,
       i.ITEM_ID, i.ITEM_NM, i.SIZE_NM, i.COLOUR_NM,
       sc.SUBCATEGORY_NM, c.CATEGORY_NM, dp.DEPARTMENT_NM,
       l.LOCN_NM, l.LOCN_TYPE, r.REGION_NM, dv.DIVISION_NM,
       f.SOLD_QTY, f.SALES_AMT, f.DISCOUNT_AMT, f.NET_SALES_AMT
FROM FCT_SALES f
JOIN DIM_DAY d ON d.DAY_KY = f.DAY_KY
JOIN DIM_ITEM i ON i.ITEM_KY = f.ITEM_KY
LEFT JOIN DIM_SUBCATEGORY sc ON sc.SUBCATEGORY_KY = i.SUBCATEGORY_KY
LEFT JOIN DIM_CATEGORY c ON c.CATEGORY_KY = sc.CATEGORY_KY
LEFT JOIN DIM_DEPARTMENT dp ON dp.DEPARTMENT_KY = c.DEPARTMENT_KY
JOIN DIM_LOCN l ON l.LOCN_KY = f.LOCN_KY
LEFT JOIN DIM_CITY ci ON ci.CITY_KY = l.CITY_KY
LEFT JOIN DIM_REGION r ON r.REGION_KY = ci.REGION_KY
LEFT JOIN DIM_DIVISION dv ON dv.DIVISION_KY = r.DIVISION_KY;

-- Filter values used by the slicer tests: largest Region and Department in the selected quarter --------
SET TOP_REGION = (SELECT DIVISION_NM FROM T_LINE WHERE QIDX = $SEL_Q GROUP BY 1 ORDER BY SUM(NET_SALES_AMT) DESC LIMIT 1);
SET TOP_DEPT = (SELECT DEPARTMENT_NM FROM T_LINE WHERE QIDX = $SEL_Q GROUP BY 1 ORDER BY SUM(NET_SALES_AMT) DESC LIMIT 1);

-- Net Sales per item per quarter, for each page scope (CHAIN = no slicers) ------------------------------
CREATE OR REPLACE TEMPORARY TABLE T_ITEM_Q AS
SELECT 'CHAIN' AS SCOPE, QIDX, ITEM_ID, SUM(NET_SALES_AMT) AS NS FROM T_LINE GROUP BY QIDX, ITEM_ID
UNION ALL
SELECT 'REGION', QIDX, ITEM_ID, SUM(NET_SALES_AMT) FROM T_LINE
WHERE QIDX = $SEL_Q AND DIVISION_NM = $TOP_REGION GROUP BY QIDX, ITEM_ID
UNION ALL
SELECT 'WAREHOUSE', QIDX, ITEM_ID, SUM(NET_SALES_AMT) FROM T_LINE
WHERE QIDX = $SEL_Q AND LOCN_TYPE = 'WAREHOUSE' GROUP BY QIDX, ITEM_ID
UNION ALL
SELECT 'DEPT', QIDX, ITEM_ID, SUM(NET_SALES_AMT) FROM T_LINE
WHERE QIDX = $SEL_Q AND DEPARTMENT_NM = $TOP_DEPT GROUP BY QIDX, ITEM_ID;

CREATE OR REPLACE TEMPORARY TABLE T_BAND AS
WITH tot AS (
    SELECT SCOPE, QIDX, SUM(IFF(NS > 0, NS, 0)) AS TOT FROM T_ITEM_Q GROUP BY SCOPE, QIDX
)
SELECT a.SCOPE, a.QIDX, a.ITEM_ID, a.NS,
       COALESCE(SUM(b.NS), 0) / NULLIF(t.TOT, 0) AS START_SHARE,
       CASE WHEN a.NS <= 0 THEN 'D'
            WHEN COALESCE(SUM(b.NS), 0) < 0.80 * t.TOT THEN 'A'
            WHEN COALESCE(SUM(b.NS), 0) < 0.95 * t.TOT THEN 'B'
            ELSE 'C' END AS BAND
FROM T_ITEM_Q a
JOIN tot t ON t.SCOPE = a.SCOPE AND t.QIDX = a.QIDX
LEFT JOIN T_ITEM_Q b ON b.SCOPE = a.SCOPE AND b.QIDX = a.QIDX AND b.NS > a.NS AND b.NS > 0
GROUP BY a.SCOPE, a.QIDX, a.ITEM_ID, a.NS, t.TOT;

-- =====================================================================================================
-- A. Data reconciliation
-- =====================================================================================================

-- @S01 Totals, all periods
SELECT COUNT(*) AS SALES_LINES,
       COUNT(*) - COUNT(DISTINCT TRANSACTION_ID, LINE_NUM) AS DUPLICATE_SALES_LINES,
       SUM(SALES_AMT) AS GROSS_SALES,
       SUM(DISCOUNT_AMT) AS DISCOUNT,
       SUM(NET_SALES_AMT) AS NET_SALES,
       SUM(TAX_AMT) AS TAX,
       SUM(SOLD_QTY) AS UNITS,
       ROUND(100 * SUM(IFF(DISCOUNT_AMT > 0, NET_SALES_AMT, 0)) / SUM(NET_SALES_AMT), 1) AS DISCOUNT_PENETRATION_PCT,
       COUNT_IF(ABS(NET_SALES_AMT - (SALES_AMT - DISCOUNT_AMT)) > 0.005) AS NET_NOT_GROSS_LESS_DISCOUNT
FROM FCT_SALES;

-- @S02 Data quality
SELECT (SELECT COUNT(*) FROM FCT_SALES f LEFT JOIN DIM_ITEM i ON i.ITEM_KY = f.ITEM_KY WHERE i.ITEM_KY IS NULL) AS SALES_WITH_NO_ITEM,
       (SELECT COUNT(*) FROM FCT_SALES f LEFT JOIN DIM_LOCN l ON l.LOCN_KY = f.LOCN_KY WHERE l.LOCN_KY IS NULL) AS SALES_WITH_NO_STORE,
       (SELECT COUNT(*) FROM FCT_SALES f LEFT JOIN DIM_DAY d ON d.DAY_KY = f.DAY_KY WHERE d.DAY_KY IS NULL) AS SALES_WITH_NO_DATE,
       (SELECT COUNT(*) - COUNT(DISTINCT ITEM_KY) FROM DIM_ITEM) AS DUPLICATE_ITEM_KEYS,
       (SELECT COUNT(*) - COUNT(DISTINCT LOCN_KY) FROM DIM_LOCN) AS DUPLICATE_STORE_KEYS,
       (SELECT COUNT(*) - COUNT(DISTINCT DAY_KY) FROM DIM_DAY) AS DUPLICATE_DATE_KEYS,
       (SELECT COUNT(*) FROM DIM_ITEM i
          LEFT JOIN DIM_SUBCATEGORY sc ON sc.SUBCATEGORY_KY = i.SUBCATEGORY_KY
          LEFT JOIN DIM_CATEGORY c ON c.CATEGORY_KY = sc.CATEGORY_KY
          LEFT JOIN DIM_DEPARTMENT dp ON dp.DEPARTMENT_KY = c.DEPARTMENT_KY
        WHERE sc.SUBCATEGORY_NM IS NULL OR c.CATEGORY_NM IS NULL OR dp.DEPARTMENT_NM IS NULL) AS ITEMS_WITH_BLANK_HIERARCHY,
       (SELECT COUNT(*) FROM DIM_LOCN l
          LEFT JOIN DIM_CITY ci ON ci.CITY_KY = l.CITY_KY
          LEFT JOIN DIM_REGION r ON r.REGION_KY = ci.REGION_KY
          LEFT JOIN DIM_DIVISION dv ON dv.DIVISION_KY = r.DIVISION_KY
        WHERE r.REGION_NM IS NULL OR dv.DIVISION_NM IS NULL OR l.LOCN_TYPE IS NULL) AS STORES_WITH_BLANK_HIERARCHY,
       (SELECT COUNT(DISTINCT ITEM_ID) FROM DIM_ITEM) AS ITEM_IDS,
       (SELECT COUNT(*) FROM DIM_ITEM) AS ITEM_VERSIONS;

-- @S03 Sales period
SELECT MIN(f.SALE_DT) AS FIRST_SALE,
       MAX(f.SALE_DT) AS LAST_SALE,
       COUNT(DISTINCT f.SALE_DT) AS DAYS_WITH_SALES,
       COUNT(DISTINCT d.YEAR_NUM * 10 + d.QUARTER_NUM) AS QUARTERS_WITH_SALES,
       COUNT_IF(d.CALENDAR_DT <> f.SALE_DT) AS SALES_ON_WRONG_DATE,
       (SELECT COUNT(DISTINCT YEAR_NUM * 10 + QUARTER_NUM) FROM DIM_DAY WHERE YEAR_NUM * 10 + QUARTER_NUM <= 20264) AS SLICER_QUARTERS
FROM FCT_SALES f
JOIN DIM_DAY d ON d.DAY_KY = f.DAY_KY;

-- @S04 Net Sales by quarter
SELECT QLBL AS QUARTER, COUNT(*) AS LINES, COUNT(DISTINCT ITEM_ID) AS ITEMS, COUNT(DISTINCT SALE_DT) AS DAYS,
       SUM(SOLD_QTY) AS UNITS, SUM(NET_SALES_AMT) AS NET_SALES
FROM T_LINE GROUP BY QIDX, QLBL ORDER BY QIDX;

-- @S05 Net Sales by year
SELECT YEAR_NUM AS YEAR, COUNT(*) AS LINES, COUNT(DISTINCT ITEM_ID) AS ITEMS, COUNT(DISTINCT SALE_DT) AS DAYS,
       SUM(SOLD_QTY) AS UNITS, SUM(NET_SALES_AMT) AS NET_SALES
FROM T_LINE GROUP BY YEAR_NUM ORDER BY YEAR_NUM;

-- =====================================================================================================
-- B. Performance bands (selected quarter unless stated)
-- =====================================================================================================

-- @S06 Last 4 quarters: bands per quarter (Page 2 stacked column + Last 4 table)
SELECT b.QIDX, MAX(l.QLBL) AS QUARTER,
       COUNT(DISTINCT IFF(b.BAND = 'A', b.ITEM_ID, NULL)) AS A,
       COUNT(DISTINCT IFF(b.BAND = 'B', b.ITEM_ID, NULL)) AS B,
       COUNT(DISTINCT IFF(b.BAND = 'C', b.ITEM_ID, NULL)) AS C,
       COUNT(DISTINCT IFF(b.BAND = 'D', b.ITEM_ID, NULL)) AS D,
       COUNT(DISTINCT b.ITEM_ID) AS ITEMS,
       ROUND(100 * SUM(IFF(b.BAND = 'A', l.NET_SALES_AMT, 0)) / SUM(l.NET_SALES_AMT), 1) AS A_SALES_PCT
FROM T_BAND b JOIN T_LINE l ON l.QIDX = b.QIDX AND l.ITEM_ID = b.ITEM_ID
WHERE b.SCOPE = 'CHAIN' AND b.QIDX BETWEEN $SEL_Q - 3 AND $SEL_Q
GROUP BY b.QIDX ORDER BY b.QIDX;

-- @S07 Selected Quarter table + drill-through records per band
WITH x AS (
    SELECT b.BAND, COUNT(DISTINCT b.ITEM_ID) AS ITEMS, SUM(l.NET_SALES_AMT) AS NET_SALES,
           SUM(IFF(l.DISCOUNT_AMT > 0, l.NET_SALES_AMT, 0)) AS DISC_NS, COUNT(*) AS DETAIL_RECORDS
    FROM T_BAND b JOIN T_LINE l ON l.QIDX = b.QIDX AND l.ITEM_ID = b.ITEM_ID
    WHERE b.SCOPE = 'CHAIN' AND b.QIDX = $SEL_Q
    GROUP BY b.BAND
)
SELECT 'Band ' || BAND AS BAND, ITEMS,
       ROUND(100 * ITEMS / SUM(ITEMS) OVER (), 1) AS ITEMS_PCT,
       NET_SALES,
       ROUND(100 * NET_SALES / SUM(NET_SALES) OVER (), 1) AS MIX_PCT,
       ROUND(100 * DISC_NS / NULLIF(NET_SALES, 0), 1) AS DISCOUNT_PENETRATION_PCT,
       DETAIL_RECORDS
FROM x
UNION ALL
SELECT 'Total', SUM(ITEMS), 100, SUM(NET_SALES), 100,
       ROUND(100 * SUM(DISC_NS) / NULLIF(SUM(NET_SALES), 0), 1), SUM(DETAIL_RECORDS)
FROM x
ORDER BY 1;

-- @S08 Page 1, Dimension = Department (Count; % mode = column / TOTAL)
SELECT COALESCE(l.DEPARTMENT_NM, 'Total') AS DEPARTMENT,
       COUNT(DISTINCT IFF(b.BAND = 'A', l.ITEM_ID, NULL)) AS A,
       COUNT(DISTINCT IFF(b.BAND = 'B', l.ITEM_ID, NULL)) AS B,
       COUNT(DISTINCT IFF(b.BAND = 'C', l.ITEM_ID, NULL)) AS C,
       COUNT(DISTINCT IFF(b.BAND = 'D', l.ITEM_ID, NULL)) AS D,
       COUNT(DISTINCT l.ITEM_ID) AS TOTAL,
       ROUND(100 * SUM(IFF(b.BAND = 'A', l.NET_SALES_AMT, 0)) / NULLIF(SUM(l.NET_SALES_AMT), 0), 1) AS SALES_MIX_A_PCT
FROM T_LINE l JOIN T_BAND b ON b.SCOPE = 'CHAIN' AND b.QIDX = l.QIDX AND b.ITEM_ID = l.ITEM_ID
WHERE l.QIDX = $SEL_Q
GROUP BY GROUPING SETS ((l.DEPARTMENT_NM), ())
ORDER BY GROUPING(l.DEPARTMENT_NM), 1;

-- @S09 Page 1, Dimension = Colour
SELECT COALESCE(l.COLOUR_NM, 'Total') AS COLOUR,
       COUNT(DISTINCT IFF(b.BAND = 'A', l.ITEM_ID, NULL)) AS A,
       COUNT(DISTINCT IFF(b.BAND = 'B', l.ITEM_ID, NULL)) AS B,
       COUNT(DISTINCT IFF(b.BAND = 'C', l.ITEM_ID, NULL)) AS C,
       COUNT(DISTINCT IFF(b.BAND = 'D', l.ITEM_ID, NULL)) AS D,
       COUNT(DISTINCT l.ITEM_ID) AS TOTAL,
       ROUND(100 * SUM(IFF(b.BAND = 'A', l.NET_SALES_AMT, 0)) / NULLIF(SUM(l.NET_SALES_AMT), 0), 1) AS SALES_MIX_A_PCT
FROM T_LINE l JOIN T_BAND b ON b.SCOPE = 'CHAIN' AND b.QIDX = l.QIDX AND b.ITEM_ID = l.ITEM_ID
WHERE l.QIDX = $SEL_Q
GROUP BY GROUPING SETS ((l.COLOUR_NM), ())
ORDER BY GROUPING(l.COLOUR_NM), 1;

-- @S10 Page 1, Dimension = Location Type
SELECT COALESCE(l.LOCN_TYPE, 'Total') AS LOCATION_TYPE,
       COUNT(DISTINCT IFF(b.BAND = 'A', l.ITEM_ID, NULL)) AS A,
       COUNT(DISTINCT IFF(b.BAND = 'B', l.ITEM_ID, NULL)) AS B,
       COUNT(DISTINCT IFF(b.BAND = 'C', l.ITEM_ID, NULL)) AS C,
       COUNT(DISTINCT IFF(b.BAND = 'D', l.ITEM_ID, NULL)) AS D,
       COUNT(DISTINCT l.ITEM_ID) AS TOTAL,
       ROUND(100 * SUM(IFF(b.BAND = 'A', l.NET_SALES_AMT, 0)) / NULLIF(SUM(l.NET_SALES_AMT), 0), 1) AS SALES_MIX_A_PCT
FROM T_LINE l JOIN T_BAND b ON b.SCOPE = 'CHAIN' AND b.QIDX = l.QIDX AND b.ITEM_ID = l.ITEM_ID
WHERE l.QIDX = $SEL_Q
GROUP BY GROUPING SETS ((l.LOCN_TYPE), ())
ORDER BY GROUPING(l.LOCN_TYPE), 1;

-- @S11 Drill path: Class inside the largest Department, bands ranked on the whole chain
SELECT COALESCE(l.CATEGORY_NM, 'Total') AS CLASS,
       COUNT(DISTINCT IFF(b.BAND = 'A', l.ITEM_ID, NULL)) AS A,
       COUNT(DISTINCT IFF(b.BAND = 'B', l.ITEM_ID, NULL)) AS B,
       COUNT(DISTINCT IFF(b.BAND = 'C', l.ITEM_ID, NULL)) AS C,
       COUNT(DISTINCT IFF(b.BAND = 'D', l.ITEM_ID, NULL)) AS D,
       COUNT(DISTINCT l.ITEM_ID) AS TOTAL
FROM T_LINE l JOIN T_BAND b ON b.SCOPE = 'CHAIN' AND b.QIDX = l.QIDX AND b.ITEM_ID = l.ITEM_ID
WHERE l.QIDX = $SEL_Q AND l.DEPARTMENT_NM = $TOP_DEPT
GROUP BY GROUPING SETS ((l.CATEGORY_NM), ())
ORDER BY GROUPING(l.CATEGORY_NM), 1;

-- @S12 Same Classes, bands re-ranked inside the Department (= Department slicer set to it)
SELECT COALESCE(l.CATEGORY_NM, 'Total') AS CLASS,
       COUNT(DISTINCT IFF(b.BAND = 'A', l.ITEM_ID, NULL)) AS A,
       COUNT(DISTINCT IFF(b.BAND = 'B', l.ITEM_ID, NULL)) AS B,
       COUNT(DISTINCT IFF(b.BAND = 'C', l.ITEM_ID, NULL)) AS C,
       COUNT(DISTINCT IFF(b.BAND = 'D', l.ITEM_ID, NULL)) AS D,
       COUNT(DISTINCT l.ITEM_ID) AS TOTAL
FROM T_LINE l JOIN T_BAND b ON b.SCOPE = 'DEPT' AND b.QIDX = l.QIDX AND b.ITEM_ID = l.ITEM_ID
WHERE l.QIDX = $SEL_Q AND l.DEPARTMENT_NM = $TOP_DEPT
GROUP BY GROUPING SETS ((l.CATEGORY_NM), ())
ORDER BY GROUPING(l.CATEGORY_NM), 1;

-- @S13 Dynamic segmentation: band counts re-ranked under each slicer
SELECT CASE SCOPE WHEN 'CHAIN' THEN '1 Whole chain'
                  WHEN 'REGION' THEN '2 Region = ' || $TOP_REGION
                  WHEN 'WAREHOUSE' THEN '3 Location Type = WAREHOUSE'
                  ELSE '4 Department = ' || $TOP_DEPT END AS SCOPE,
       COUNT_IF(BAND = 'A') AS A, COUNT_IF(BAND = 'B') AS B, COUNT_IF(BAND = 'C') AS C, COUNT_IF(BAND = 'D') AS D,
       COUNT(*) AS ITEMS
FROM T_BAND WHERE QIDX = $SEL_Q
GROUP BY 1 ORDER BY 1;

-- @S14 Items whose band changes when the Region slicer is set (chain band vs region band; 1=A .. 4=D)
SELECT c.ITEM_ID,
       DECODE(c.BAND, 'A', 1, 'B', 2, 'C', 3, 4) AS CHAIN_BAND,
       DECODE(r.BAND, 'A', 1, 'B', 2, 'C', 3, 4) AS REGION_BAND
FROM T_BAND c JOIN T_BAND r ON r.ITEM_ID = c.ITEM_ID AND r.QIDX = c.QIDX AND r.SCOPE = 'REGION'
WHERE c.SCOPE = 'CHAIN' AND c.QIDX = $SEL_Q AND c.BAND <> r.BAND
ORDER BY c.ITEM_ID;

-- @S15 Band rule at the cut-offs: running share before the item between 79-81% (A/B) or 94-96% (B/C) (1=A .. 4=D)
SELECT ITEM_ID, NS AS NET_SALES, ROUND(100 * START_SHARE, 2) AS START_SHARE,
       DECODE(BAND, 'A', 1, 'B', 2, 'C', 3, 4) AS BAND
FROM T_BAND
WHERE SCOPE = 'CHAIN' AND QIDX = $SEL_Q
  AND (ROUND(100 * START_SHARE, 2) BETWEEN 79 AND 81 OR ROUND(100 * START_SHARE, 2) BETWEEN 94 AND 96)
ORDER BY NS DESC;

-- =====================================================================================================
-- C. Quarter migration (Page 2 "Items that moved band")
-- =====================================================================================================

-- @S16 Moved items per 4-quarter window (items with sales in both quarters)
SELECT FLOOR((c.QIDX - 4) / 4) || ' Q' || ((c.QIDX - 4) % 4 + 1) || ' -> '
       || FLOOR((c.QIDX - 1) / 4) || ' Q' || ((c.QIDX - 1) % 4 + 1) AS WINDOW,
       COUNT(*) AS IN_BOTH, COUNT_IF(c.BAND <> p.BAND) AS MOVED,
       COUNT_IF(c.BAND < p.BAND) AS MOVED_UP, COUNT_IF(c.BAND > p.BAND) AS MOVED_DOWN
FROM T_BAND c JOIN T_BAND p ON p.SCOPE = 'CHAIN' AND p.ITEM_ID = c.ITEM_ID AND p.QIDX = c.QIDX - 3
WHERE c.SCOPE = 'CHAIN' AND c.QIDX BETWEEN $SEL_Q - 4 AND $SEL_Q
GROUP BY c.QIDX ORDER BY c.QIDX;

-- @S17 Moved items in the selected window
SELECT c.ITEM_ID, 'Band ' || p.BAND AS FROM_BAND, 'Band ' || c.BAND AS TO_BAND,
       IFF(c.BAND < p.BAND, 'up', 'down') AS DIRECTION
FROM T_BAND c JOIN T_BAND p ON p.SCOPE = 'CHAIN' AND p.ITEM_ID = c.ITEM_ID AND p.QIDX = c.QIDX - 3
WHERE c.SCOPE = 'CHAIN' AND c.QIDX = $SEL_Q AND c.BAND <> p.BAND
ORDER BY c.ITEM_ID;

-- @S18 History needed for the Moved table
SELECT MIN(QLBL) AS FIRST_DATA_QUARTER,
       FLOOR((MIN(QIDX) + 2) / 4) || ' Q' || ((MIN(QIDX) + 2) % 4 + 1) AS EARLIEST_MOVED_QUARTER
FROM T_LINE
WHERE QIDX = (SELECT MIN(QIDX) FROM T_LINE);
