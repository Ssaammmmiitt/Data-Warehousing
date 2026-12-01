-- Phase 9–10: G11 recon rows for every business day + set C_LOAD_DATES high water.
-- MEDALLION_HIST_DB only. Idempotent: delete recon for hist range then re-insert.

USE ROLE MEDALLION_ROLE;
USE WAREHOUSE MEDALLION_WH;
USE DATABASE MEDALLION_HIST_DB;
SELECT CURRENT_DATABASE();

DELETE FROM AUDIT.RECON_DAILY_CHECKS;

INSERT INTO AUDIT.RECON_DAILY_CHECKS (
    BUSINESS_DT, CHECK_SEQ, CHECK_NM, RULE_TXT, ACTUAL_VAL, EXPECTED_VAL, STATUS, BATCH_ID, CHECK_TS
)
WITH days AS (
    SELECT DISTINCT _INGEST_DT AS D FROM BRONZE.STG_SALES
),
stg AS (
    SELECT _INGEST_DT AS D, COUNT(*) AS N,
           COALESCE(SUM(TRY_TO_NUMBER(TRIM(NET_SALES_AMT), 18, 2)), 0) AS AMT
    FROM BRONZE.STG_SALES GROUP BY 1
),
rej AS (
    SELECT INGEST_DT AS D, COUNT(*) AS N,
           COALESCE(SUM(TRY_TO_NUMBER(RAW_RECORD:NET_SALES_AMT::VARCHAR, 18, 2)), 0) AS AMT,
           COUNT_IF(GATE_ID = 'G7') AS ORPHANS
    FROM AUDIT.C_REJ_TABLE
    WHERE OBJECT_NM IN ('TMP_SALES_LINE', 'FCT_SALES')
    GROUP BY 1
),
fct AS (
    SELECT SALE_DT AS D, COUNT(*) AS N, COALESCE(SUM(NET_SALES_AMT), 0) AS AMT
    FROM GOLD.FCT_SALES GROUP BY 1
),
dup AS (
    SELECT
        (SELECT COUNT(*) FROM (
            SELECT 1 FROM GOLD.FCT_SALES GROUP BY TRANSACTION_ID, LINE_NUM HAVING COUNT(*) > 1)) AS SALES_DUP,
        (SELECT COUNT(*) FROM (
            SELECT 1 FROM GOLD.FCT_INVENTORY GROUP BY ITEM_KY, LOCN_KY, SNAPSHOT_DT HAVING COUNT(*) > 1)) AS INV_DUP,
        (SELECT COUNT(*) FROM (
            SELECT 1 FROM GOLD.FCT_PRICE GROUP BY ITEM_KY, LOCN_KY, EFFECTIVE_START_DT HAVING COUNT(*) > 1)) AS PRICE_DUP
),
checks AS (
    SELECT d.D, 1 AS SEQ, 'ROW_COUNT' AS NM,
           'Staging rows equal target rows plus rejects' AS RULE_TXT,
           'STG ' || stg.N || ' = FCT ' || COALESCE(fct.N, 0) || ' + REJ ' || COALESCE(rej.N, 0) AS ACTUAL,
           'difference 0' AS EXPECTED,
           stg.N = COALESCE(fct.N, 0) + COALESCE(rej.N, 0) AS OK
    FROM days d
    JOIN stg ON stg.D = d.D
    LEFT JOIN fct ON fct.D = d.D
    LEFT JOIN rej ON rej.D = d.D
    UNION ALL
    SELECT d.D, 2, 'AMOUNT',
           'Warehouse sales total equals the source file total (net of rejected rows)',
           'source ' || stg.AMT || ' = FCT ' || COALESCE(fct.AMT, 0) || ' + REJ ' || COALESCE(rej.AMT, 0),
           'variance 0.00',
           stg.AMT = COALESCE(fct.AMT, 0) + COALESCE(rej.AMT, 0)
    FROM days d
    JOIN stg ON stg.D = d.D
    LEFT JOIN fct ON fct.D = d.D
    LEFT JOIN rej ON rej.D = d.D
    UNION ALL
    SELECT d.D, 3, 'ORPHANS',
           'Facts on the unknown key stay under threshold',
           COALESCE(rej.ORPHANS, 0) || ' of ' || stg.N || ' lines',
           '<= 1%',
           COALESCE(rej.ORPHANS, 0) <= 0.01 * stg.N
    FROM days d
    JOIN stg ON stg.D = d.D
    LEFT JOIN rej ON rej.D = d.D
    UNION ALL
    SELECT d.D, 4, 'FRESHNESS',
           'Fact rows exist for this business date',
           'FCT_SALES ' || COALESCE(fct.N, 0) || ' lines',
           'present',
           COALESCE(fct.N, 0) > 0
    FROM days d
    LEFT JOIN fct ON fct.D = d.D
    UNION ALL
    SELECT d.D, 5, 'DUPLICATES',
           'No repeated business key at fact grain',
           'FCT_SALES ' || dup.SALES_DUP || ', FCT_INVENTORY ' || dup.INV_DUP || ', FCT_PRICE ' || dup.PRICE_DUP,
           '0 repeated keys',
           dup.SALES_DUP + dup.INV_DUP + dup.PRICE_DUP = 0
    FROM days d
    CROSS JOIN dup
)
SELECT D, SEQ, NM, RULE_TXT, ACTUAL, EXPECTED,
       IFF(OK, 'PASS', 'FAIL'), 'bulk_history', CURRENT_TIMESTAMP()
FROM checks;

-- Fail list
SELECT BUSINESS_DT, CHECK_NM, ACTUAL_VAL, STATUS
FROM AUDIT.RECON_DAILY_CHECKS
WHERE STATUS <> 'PASS'
ORDER BY 1, CHECK_SEQ;
-- expect 0 rows before setting high water

-- High water = last loaded business date (only after all PASS)
MERGE INTO AUDIT.C_LOAD_DATES t
USING (
    SELECT 'FCT_SALES' AS TARGET_TABLE, 'GOLD' AS LAYER, MAX(SALE_DT) AS LAST_DT
    FROM GOLD.FCT_SALES
    UNION ALL SELECT 'FCT_INVENTORY', 'GOLD', MAX(SNAPSHOT_DT) FROM GOLD.FCT_INVENTORY
    UNION ALL SELECT 'FCT_PRICE', 'GOLD', MAX(EFFECTIVE_START_DT) FROM GOLD.FCT_PRICE
    UNION ALL SELECT 'AGG_DAILY_ITEM_LOCN_SALES', 'GOLD', MAX(TO_DATE(DAY_KY::VARCHAR, 'YYYYMMDD')) FROM GOLD.AGG_DAILY_ITEM_LOCN_SALES
    UNION ALL SELECT 'DIM_ITEM', 'GOLD', (SELECT MAX(SALE_DT) FROM GOLD.FCT_SALES)
    UNION ALL SELECT 'DIM_LOCN', 'GOLD', (SELECT MAX(SALE_DT) FROM GOLD.FCT_SALES)
) s
ON t.TARGET_TABLE = s.TARGET_TABLE
WHEN MATCHED THEN UPDATE SET
    LAYER = s.LAYER,
    LAST_LOAD_DT = s.LAST_DT,
    LAST_RUN_DT = s.LAST_DT,
    LAST_BATCH_ID = 'bulk_history',
    UPDATE_TS = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (TARGET_TABLE, LAYER, LAST_LOAD_DT, LAST_RUN_DT, LAST_BATCH_ID, UPDATE_TS)
VALUES (s.TARGET_TABLE, s.LAYER, s.LAST_DT, s.LAST_DT, 'bulk_history', CURRENT_TIMESTAMP());

SELECT LAYER, MAX(LAST_LOAD_DT) AS HIGH_WATER
FROM AUDIT.C_LOAD_DATES
GROUP BY 1;
