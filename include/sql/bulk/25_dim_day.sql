-- Phase 7a: load DIM_DAY from seed into MEDALLION_HIST_DB (SCD0 full replace).
-- Prerequisite: seed file already PUT to @BRONZE.MY_INT_STAGE/seed/seed_dim_day.csv.gz
--   (see history_bulk_guide.md Phase 7 Step 1, or run put from container).

USE ROLE MEDALLION_ROLE;
USE WAREHOUSE MEDALLION_WH;
USE DATABASE MEDALLION_HIST_DB;
SELECT CURRENT_DATABASE();

DELETE FROM GOLD.DIM_DAY;

COPY INTO GOLD.DIM_DAY (
    DAY_KY, CALENDAR_DT, DAY_OF_MONTH, DAY_OF_WEEK_NUM, DAY_OF_WEEK_NM,
    WEEK_OF_YEAR_NUM, MONTH_NUM, MONTH_NM, QUARTER_NUM, YEAR_NUM,
    WEEKEND_FLG, HOLIDAY_FLG
)
FROM (
    SELECT
        TRY_TO_NUMBER($1, 8, 0),
        TRY_TO_DATE($2),
        TRY_TO_NUMBER($3, 2, 0),
        TRY_TO_NUMBER($4, 1, 0),
        $5,
        TRY_TO_NUMBER($6, 2, 0),
        TRY_TO_NUMBER($7, 2, 0),
        $8,
        TRY_TO_NUMBER($9, 1, 0),
        TRY_TO_NUMBER($10, 4, 0),
        $11 = 'Y',
        $12 = 'Y'
    FROM @BRONZE.MY_INT_STAGE/seed/
)
FILES = ('seed_dim_day.csv.gz')
FILE_FORMAT = (FORMAT_NAME = BRONZE.FF_CSV_HEADER)
ON_ERROR = ABORT_STATEMENT
FORCE = TRUE;

SELECT COUNT(*), MIN(CALENDAR_DT), MAX(CALENDAR_DT) FROM GOLD.DIM_DAY;
-- expect ~1826 rows, 2023-01-01 .. 2027-12-31
