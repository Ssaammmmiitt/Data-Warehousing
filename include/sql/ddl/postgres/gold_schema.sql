-- Postgres mirror of Snowflake MEDALLION_HIST_DB.GOLD (core tables).
-- Run against database `medallion` as user `airflow`.

CREATE SCHEMA IF NOT EXISTS gold;

-- Dimensions (load parents before children)
CREATE TABLE IF NOT EXISTS gold.dim_day (
    day_ky            integer      PRIMARY KEY,
    calendar_dt       date         NOT NULL,
    day_of_month      smallint     NOT NULL,
    day_of_week_num   smallint     NOT NULL,
    day_of_week_nm    varchar(20)  NOT NULL,
    week_of_year_num  smallint     NOT NULL,
    month_num         smallint     NOT NULL,
    month_nm          varchar(20)  NOT NULL,
    quarter_num       smallint     NOT NULL,
    year_num          integer      NOT NULL,
    weekend_flg       boolean      NOT NULL,
    holiday_flg       boolean      NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.dim_department (
    department_ky       bigint       PRIMARY KEY,
    department_id       varchar(50)  NOT NULL,
    department_nm       varchar(200),
    department_desc     varchar(500),
    effective_start_dt  date         NOT NULL,
    effective_end_dt    date         NOT NULL,
    current_flg         boolean      NOT NULL,
    insert_ts           timestamp    NOT NULL,
    update_ts           timestamp    NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.dim_category (
    category_ky         bigint       PRIMARY KEY,
    category_id         varchar(50)  NOT NULL,
    category_nm         varchar(200),
    category_desc       varchar(500),
    department_ky       bigint       NOT NULL REFERENCES gold.dim_department (department_ky),
    effective_start_dt  date         NOT NULL,
    effective_end_dt    date         NOT NULL,
    current_flg         boolean      NOT NULL,
    insert_ts           timestamp    NOT NULL,
    update_ts           timestamp    NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.dim_subcategory (
    subcategory_ky      bigint       PRIMARY KEY,
    subcategory_id      varchar(50)  NOT NULL,
    subcategory_nm      varchar(200),
    subcategory_desc    varchar(500),
    category_ky         bigint       NOT NULL REFERENCES gold.dim_category (category_ky),
    effective_start_dt  date         NOT NULL,
    effective_end_dt    date         NOT NULL,
    current_flg         boolean      NOT NULL,
    insert_ts           timestamp    NOT NULL,
    update_ts           timestamp    NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.dim_item (
    item_ky             bigint       PRIMARY KEY,
    item_id             varchar(50)  NOT NULL,
    item_nm             varchar(200),
    item_desc           varchar(1000),
    brand_nm            varchar(100),
    item_type           varchar(50),
    subcategory_ky      bigint       NOT NULL REFERENCES gold.dim_subcategory (subcategory_ky),
    active_flg          boolean      NOT NULL,
    size_nm             varchar(50),
    colour_nm           varchar(50),
    effective_start_dt  date         NOT NULL,
    effective_end_dt    date         NOT NULL,
    current_flg         boolean      NOT NULL,
    insert_ts           timestamp    NOT NULL,
    update_ts           timestamp    NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.dim_division (
    division_ky         bigint       PRIMARY KEY,
    division_id         varchar(50)  NOT NULL,
    division_nm         varchar(200),
    effective_start_dt  date         NOT NULL,
    effective_end_dt    date         NOT NULL,
    current_flg         boolean      NOT NULL,
    insert_ts           timestamp    NOT NULL,
    update_ts           timestamp    NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.dim_region (
    region_ky           bigint       PRIMARY KEY,
    region_id           varchar(50)  NOT NULL,
    region_nm           varchar(200),
    division_ky         bigint       NOT NULL REFERENCES gold.dim_division (division_ky),
    effective_start_dt  date         NOT NULL,
    effective_end_dt    date         NOT NULL,
    current_flg         boolean      NOT NULL,
    insert_ts           timestamp    NOT NULL,
    update_ts           timestamp    NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.dim_city (
    city_ky             bigint       PRIMARY KEY,
    city_id             varchar(50)  NOT NULL,
    city_nm             varchar(200),
    state_province_nm   varchar(100),
    country_nm          varchar(100),
    region_ky           bigint       NOT NULL REFERENCES gold.dim_region (region_ky),
    effective_start_dt  date         NOT NULL,
    effective_end_dt    date         NOT NULL,
    current_flg         boolean      NOT NULL,
    insert_ts           timestamp    NOT NULL,
    update_ts           timestamp    NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.dim_locn (
    locn_ky             bigint       PRIMARY KEY,
    locn_id             varchar(50)  NOT NULL,
    locn_nm             varchar(200),
    locn_type           varchar(50),
    address_txt         varchar(500),
    postal_cd           varchar(20),
    city_ky             bigint       NOT NULL REFERENCES gold.dim_city (city_ky),
    active_flg          boolean      NOT NULL,
    effective_start_dt  date         NOT NULL,
    effective_end_dt    date         NOT NULL,
    current_flg         boolean      NOT NULL,
    insert_ts           timestamp    NOT NULL,
    update_ts           timestamp    NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.dim_customer (
    customer_ky     bigint       PRIMARY KEY,
    customer_id     varchar(50)  NOT NULL,
    customer_nm     varchar(200),
    customer_type   varchar(50),
    email_txt       varchar(254),
    phone_num       varchar(30),
    last_seen_dt    date,
    insert_ts       timestamp    NOT NULL,
    update_ts       timestamp    NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.fct_sales (
    sales_line_ky    bigint         PRIMARY KEY,
    transaction_id   varchar(50)    NOT NULL,
    line_num         integer        NOT NULL,
    day_ky           integer        NOT NULL REFERENCES gold.dim_day (day_ky),
    sale_dt          date           NOT NULL,
    item_ky          bigint         NOT NULL REFERENCES gold.dim_item (item_ky),
    locn_ky          bigint         NOT NULL REFERENCES gold.dim_locn (locn_ky),
    customer_ky      bigint         REFERENCES gold.dim_customer (customer_ky),
    sold_qty         numeric(18,3)  NOT NULL,
    unit_price_amt   numeric(18,2)  NOT NULL,
    discount_amt     numeric(18,2)  NOT NULL,
    sales_amt        numeric(18,2)  NOT NULL,
    tax_amt          numeric(18,2)  NOT NULL,
    net_sales_amt    numeric(18,2)  NOT NULL,
    insert_ts        timestamp      NOT NULL,
    update_ts        timestamp      NOT NULL,
    UNIQUE (transaction_id, line_num)
);

CREATE INDEX IF NOT EXISTS ix_fct_sales_day ON gold.fct_sales (day_ky);
CREATE INDEX IF NOT EXISTS ix_fct_sales_item ON gold.fct_sales (item_ky);
CREATE INDEX IF NOT EXISTS ix_fct_sales_locn ON gold.fct_sales (locn_ky);
