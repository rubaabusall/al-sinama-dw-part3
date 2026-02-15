/* ============================================================
   Al Sinama (AS) - Part 3 Queries (Q11–Q18)
   Note: Run each query separately in pgAdmin if you want
         clean screenshots per question.
   ============================================================ */


/* ------------------------------------------------------------
   Q11. For each city, rank cinemas in descending order of
        total sales in 2018.
   ------------------------------------------------------------ */
WITH sales_2018 AS (
    SELECT
        l.cinema_city,
        l.cinema_id_nk,
        SUM(f.ticket_price) AS total_sales
    FROM fact_ticket_sale f
    JOIN dim_date d      ON f.sale_date_id = d.date_id
    JOIN dim_location l  ON f.location_id  = l.location_id
    WHERE d.year_number = 2018
    GROUP BY l.cinema_city, l.cinema_id_nk
)
SELECT
    cinema_city,
    cinema_id_nk,
    total_sales,
    DENSE_RANK() OVER (
        PARTITION BY cinema_city
        ORDER BY total_sales DESC
    ) AS rank_in_city
FROM sales_2018
ORDER BY cinema_city, rank_in_city;



/* ------------------------------------------------------------
   Q12. For each director, rank movies in descending order of
        total sales for customers age < 40 at purchase time.
   ------------------------------------------------------------ */
WITH sales_under40 AS (
    SELECT
        m.director_name,
        m.movie_title,
        SUM(f.ticket_price) AS total_sales
    FROM fact_ticket_sale f
    JOIN dim_movie m     ON f.movie_id    = m.movie_id
    JOIN dim_customer c  ON f.customer_id = c.customer_id
    JOIN dim_date d      ON f.sale_date_id = d.date_id
    WHERE c.date_of_birth IS NOT NULL
      AND EXTRACT(YEAR FROM AGE(d.full_date, c.date_of_birth)) < 40
    GROUP BY m.director_name, m.movie_title
)
SELECT
    director_name,
    movie_title,
    total_sales,
    DENSE_RANK() OVER (
        PARTITION BY director_name
        ORDER BY total_sales DESC
    ) AS rank_per_director
FROM sales_under40
ORDER BY director_name, rank_per_director;



/* ------------------------------------------------------------
   Q13. Online transactions only.
        For each city, rank browsers in descending order of the
        total number of transactions made.
   ------------------------------------------------------------ */
WITH browser_tx AS (
    SELECT
        l.cinema_city,
        ch.browser_name,
        COUNT(DISTINCT f.transaction_id) AS total_transactions
    FROM fact_ticket_sale f
    JOIN dim_channel ch  ON f.channel_id  = ch.channel_id
    JOIN dim_location l  ON f.location_id = l.location_id
    WHERE ch.channel_type = 'Online'
      AND ch.browser_name IS NOT NULL
    GROUP BY l.cinema_city, ch.browser_name
)
SELECT
    cinema_city,
    browser_name,
    total_transactions,
    DENSE_RANK() OVER (
        PARTITION BY cinema_city
        ORDER BY total_transactions DESC
    ) AS browser_rank
FROM browser_tx
ORDER BY cinema_city, browser_rank;



/* ------------------------------------------------------------
   Q14. Top 10 movies in 2018 (total tickets sold) for male and
        female customers, respectively.
   ------------------------------------------------------------ */
WITH movie_gender_sales AS (
    SELECT
        c.gender,
        m.movie_title,
        SUM(f.ticket_count) AS tickets_sold
    FROM fact_ticket_sale f
    JOIN dim_date d      ON f.sale_date_id = d.date_id
    JOIN dim_customer c  ON f.customer_id  = c.customer_id
    JOIN dim_movie m     ON f.movie_id     = m.movie_id
    WHERE d.year_number = 2018
      AND c.gender IS NOT NULL
    GROUP BY c.gender, m.movie_title
),
ranked AS (
    SELECT
        gender,
        movie_title,
        tickets_sold,
        DENSE_RANK() OVER (
            PARTITION BY gender
            ORDER BY tickets_sold DESC
        ) AS rnk
    FROM movie_gender_sales
)
SELECT
    gender,
    movie_title,
    tickets_sold,
    rnk
FROM ranked
WHERE rnk <= 10
ORDER BY gender, rnk;



/* ------------------------------------------------------------
   Q15. For each city, find the top 5 cinemas in terms of the
        total number of tickets sold from 2014 to 2018.
   ------------------------------------------------------------ */
WITH cinema_tickets AS (
    SELECT
        l.cinema_city,
        l.cinema_id_nk,
        SUM(f.ticket_count) AS tickets_sold
    FROM fact_ticket_sale f
    JOIN dim_date d      ON f.sale_date_id = d.date_id
    JOIN dim_location l  ON f.location_id  = l.location_id
    WHERE d.year_number BETWEEN 2014 AND 2018
    GROUP BY l.cinema_city, l.cinema_id_nk
),
ranked AS (
    SELECT
        cinema_city,
        cinema_id_nk,
        tickets_sold,
        DENSE_RANK() OVER (
            PARTITION BY cinema_city
            ORDER BY tickets_sold DESC
        ) AS rnk
    FROM cinema_tickets
)
SELECT
    cinema_city,
    cinema_id_nk,
    tickets_sold,
    rnk
FROM ranked
WHERE rnk <= 5
ORDER BY cinema_city, rnk;



/* ------------------------------------------------------------
   Q16. Compute the 8-week moving average of total sales, for
        each week in 2018.
   ------------------------------------------------------------ */
WITH weekly_sales AS (
    SELECT
        d.iso_year,
        d.week_of_year,
        SUM(f.ticket_price) AS weekly_total_sales
    FROM fact_ticket_sale f
    JOIN dim_date d ON f.sale_date_id = d.date_id
    WHERE d.iso_year = 2018
    GROUP BY d.iso_year, d.week_of_year
)
SELECT
    iso_year,
    week_of_year,
    weekly_total_sales,
    AVG(weekly_total_sales) OVER (
        ORDER BY week_of_year
        ROWS BETWEEN 7 PRECEDING AND CURRENT ROW
    ) AS moving_avg_8w
FROM weekly_sales
ORDER BY week_of_year;



/* ------------------------------------------------------------
   Q17. Compute the largest three 4-week moving averages of
        total sales among weeks in 2018.
   ------------------------------------------------------------ */
WITH weekly_sales AS (
    SELECT
        d.iso_year,
        d.week_of_year,
        SUM(f.ticket_price) AS weekly_total_sales
    FROM fact_ticket_sale f
    JOIN dim_date d ON f.sale_date_id = d.date_id
    WHERE d.iso_year = 2018
    GROUP BY d.iso_year, d.week_of_year
),
ma AS (
    SELECT
        iso_year,
        week_of_year,
        AVG(weekly_total_sales) OVER (
            ORDER BY week_of_year
            ROWS BETWEEN 3 PRECEDING AND CURRENT ROW
        ) AS moving_avg_4w
    FROM weekly_sales
)
SELECT
    iso_year,
    week_of_year,
    moving_avg_4w
FROM ma
ORDER BY moving_avg_4w DESC
LIMIT 3;



/* ------------------------------------------------------------
   Q18. For each city, compute the largest 4-week moving average
        of total sales from 2010 to 2018.
   NOTE: Your synthetic data spans 2014–2026, so we compute it
         over 2014–2018 (the available overlap).
   ------------------------------------------------------------ */
WITH weekly_city_sales AS (
    SELECT
        l.cinema_city,
        d.iso_year,
        d.week_of_year,
        SUM(f.ticket_price) AS weekly_total_sales
    FROM fact_ticket_sale f
    JOIN dim_date d      ON f.sale_date_id = d.date_id
    JOIN dim_location l  ON f.location_id  = l.location_id
    WHERE d.iso_year BETWEEN 2014 AND 2018
    GROUP BY l.cinema_city, d.iso_year, d.week_of_year
),
ma AS (
    SELECT
        cinema_city,
        iso_year,
        week_of_year,
        AVG(weekly_total_sales) OVER (
            PARTITION BY cinema_city
            ORDER BY iso_year, week_of_year
            ROWS BETWEEN 3 PRECEDING AND CURRENT ROW
        ) AS moving_avg_4w
    FROM weekly_city_sales
)
SELECT
    cinema_city,
    MAX(moving_avg_4w) AS largest_4w_moving_avg
FROM ma
GROUP BY cinema_city
ORDER BY largest_4w_moving_avg DESC;
