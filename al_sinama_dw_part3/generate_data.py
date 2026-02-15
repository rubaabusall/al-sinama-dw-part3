import os
import csv
import random
from datetime import date, datetime, timedelta, time

import numpy as np
from faker import Faker
from tqdm import tqdm
import psycopg2

# =========================
# CONFIG
# =========================
DB = {
    "host": "localhost",
    "port": 5432,
    "dbname": "dw_al_sinama",
    "user": "dw_admin",
    "password": "dw_password",
}


OUT_DIR = "data"
os.makedirs(OUT_DIR, exist_ok=True)

fake = Faker()

# Scale settings (you can adjust)
N_CUSTOMERS = 200_000
N_MOVIES = 5_000
N_CINEMAS = 300
HALLS_PER_CINEMA = 6
N_PROMOTIONS = 40
N_FACT_ROWS = 1_000_000  # minimum required

# =========================
# HELPERS
# =========================
def daterange(start: date, end: date):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)

def time_bucket(h: int) -> str:
    if 5 <= h <= 11:
        return "Morning"
    if 12 <= h <= 16:
        return "Afternoon"
    if 17 <= h <= 21:
        return "Evening"
    return "Night"

def connect():
    return psycopg2.connect(**DB)

def copy_csv_to_table(conn, csv_path, table_name, columns):
    with conn.cursor() as cur, open(csv_path, "r", encoding="utf-8") as f:
        cur.copy_expert(
            f"COPY {table_name} ({', '.join(columns)}) FROM STDIN WITH CSV HEADER",
            f
        )
    conn.commit()

# =========================
# GENERATE DIMENSIONS
# =========================
def gen_dim_date():
    path = os.path.join(OUT_DIR, "dim_date.csv")
    start = date(2014, 1, 1)
    end = date(2026, 12, 31)

    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "date_id","full_date","day_number","month_number","month_name",
            "quarter_number","year_number","week_of_year","iso_year",
            "day_of_week","is_weekend"
        ])

        for d in daterange(start, end):
            date_id = int(d.strftime("%Y%m%d"))
            dow = d.strftime("%A")
            is_weekend = dow in ["Friday", "Saturday"]  # adjust if you want Sat/Sun
            iso_y, iso_w, _ = d.isocalendar()

            w.writerow([
                date_id, d.isoformat(), d.day, d.month, d.strftime("%B"),
                (d.month - 1)//3 + 1, d.year, iso_w, iso_y,
                dow, is_weekend
            ])
    return path

def gen_dim_time(step_minutes=15):
    path = os.path.join(OUT_DIR, "dim_time.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["time_id","full_time","hour_number","minute_number","time_bucket"])

        for h in range(24):
            for m in range(0, 60, step_minutes):
                tid = h*100 + m  # e.g. 1345
                t = time(h, m)
                w.writerow([tid, t.strftime("%H:%M:%S"), h, m, time_bucket(h)])
    return path

def gen_dim_customer():
    path = os.path.join(OUT_DIR, "dim_customer.csv")
    genders = ["Male", "Female"]

    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["customer_id","customer_name","gender","date_of_birth","address"])

        for cid in tqdm(range(1, N_CUSTOMERS + 1), desc="Customers"):
            gender = random.choice(genders)
            dob = fake.date_of_birth(minimum_age=14, maximum_age=80)  # makes DOB realistic
            w.writerow([cid, fake.name(), gender, dob.isoformat(), fake.address().replace("\n", ", ")])
    return path

def gen_dim_channel():
    path = os.path.join(OUT_DIR, "dim_channel.csv")
    browsers = ["Chrome", "Safari", "Edge", "Firefox", "Opera"]
    systems = ["iOS", "Android", "Windows", "macOS"]

    rows = []
    cid = 1

    # Offline single row
    rows.append([cid, "Offline", None, None])
    cid += 1

    # Online rows by (system, browser)
    for sys in systems:
        for br in browsers:
            rows.append([cid, "Online", sys, br])
            cid += 1

    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["channel_id","channel_type","system_name","browser_name"])
        w.writerows(rows)

    return path, [r[0] for r in rows]

def gen_dim_promotion():
    path = os.path.join(OUT_DIR, "dim_promotion.csv")
    start = date(2014, 1, 1)
    end = date(2026, 12, 31)

    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["promotion_id","promotion_description","discount_percent","start_date","end_date"])

        for pid in range(1, N_PROMOTIONS + 1):
            s = start + timedelta(days=random.randint(0, (end-start).days - 60))
            e = s + timedelta(days=random.randint(7, 60))
            disc = random.choice([5,10,15,20,25,30])
            w.writerow([pid, f"Promo {pid}", disc, s.isoformat(), e.isoformat()])
    return path

def gen_dim_movie():
    path = os.path.join(OUT_DIR, "dim_movie.csv")
    genres = ["Action","Comedy","Drama","Horror","Sci-Fi","Romance","Animation","Thriller"]
    langs = ["English","Arabic","Hindi","French","Spanish"]

    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "movie_id","movie_title","language","release_date","production_cost",
            "production_country","genre_name","director_name","director_date_of_birth","director_gender"
        ])

        for mid in tqdm(range(1, N_MOVIES + 1), desc="Movies"):
            director_gender = random.choice(["Male","Female"])
            director_dob = fake.date_of_birth(minimum_age=25, maximum_age=75)
            release = fake.date_between(start_date="-20y", end_date="today")
            w.writerow([
                mid,
                f"{fake.word().title()} {fake.word().title()}",
                random.choice(langs),
                release.isoformat(),
                round(random.uniform(1_000_000, 200_000_000), 2),
                fake.country(),
                random.choice(genres),
                fake.name(),
                director_dob.isoformat(),
                director_gender
            ])
    return path

def gen_dim_location():
    path = os.path.join(OUT_DIR, "dim_location.csv")

    # Example states/cities (you can expand)
    state_cities = {
        "StateA": ["City1", "City2", "City3"],
        "StateB": ["City4", "City5"],
        "StateC": ["City6", "City7", "City8"],
    }

    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "location_id","cinema_id_nk","cinema_address","cinema_city","cinema_state",
            "hall_id_nk","hall_capacity","hall_size_category"
        ])

        loc_id = 1
        for cinema_nk in range(1, N_CINEMAS + 1):
            state = random.choice(list(state_cities.keys()))
            city = random.choice(state_cities[state])
            address = fake.address().replace("\n", ", ")

            for hall_nk in range(1, HALLS_PER_CINEMA + 1):
                cap = random.randint(60, 300)
                if cap < 120:
                    cat = "Small"
                elif cap < 220:
                    cat = "Mid-size"
                else:
                    cat = "Large"

                w.writerow([loc_id, cinema_nk, address, city, state, hall_nk, cap, cat])
                loc_id += 1

    return path, loc_id - 1  # total locations

# =========================
# FACT GENERATION (1M+ rows)
# =========================
def gen_fact_ticket_sale(location_count, channel_ids):
    path = os.path.join(OUT_DIR, "fact_ticket_sale.csv")

    # Date IDs for 2014-2026
    start_dt = date(2014, 1, 1)
    end_dt = date(2026, 12, 31)
    all_dates = [int(d.strftime("%Y%m%d")) for d in daterange(start_dt, end_dt)]

    # Time IDs consistent with dim_time step (15 minutes)
    time_ids = []
    for h in range(24):
        for m in range(0, 60, 15):
            time_ids.append(h*100 + m)

    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "transaction_id","sale_date_id","sale_time_id","showing_date_id","showing_time_id",
            "customer_id","channel_id","promotion_id","movie_id","location_id",
            "ticket_price","ticket_count"
        ])

        txn_id = 1
        rows_written = 0

        p_promo = 0.20  # 20% tickets get promotions
        p_online = 0.45 # share of online transactions

        with tqdm(total=N_FACT_ROWS, desc="Fact rows") as pbar:
            while rows_written < N_FACT_ROWS:
                # transaction-level choices
                sale_date_id = random.choice(all_dates)
                sale_time_id = random.choice(time_ids)

                # showing date: same day or within next 14 days
                sale_date = datetime.strptime(str(sale_date_id), "%Y%m%d").date()
                max_show = date(2026, 12, 31)
                showing_date = sale_date + timedelta(days=random.randint(0, 14))
                if showing_date > max_show:
                    showing_date = max_show
                showing_date_id = int(showing_date.strftime("%Y%m%d"))
                showing_time_id = random.choice(time_ids)
                customer_id = random.randint(1, N_CUSTOMERS)
                movie_id = random.randint(1, N_MOVIES)
                location_id = random.randint(1, location_count)

                # choose channel
                if random.random() < p_online:
                    # online: choose a non-offline row (assumes first channel_id is offline)
                    channel_id = random.choice(channel_ids[1:])
                else:
                    channel_id = channel_ids[0]  # offline

                # number of tickets in this transaction
                tickets_in_txn = random.randint(1, 6)

                for _ in range(tickets_in_txn):
                    if rows_written >= N_FACT_ROWS:
                        break

                    promo_id = random.randint(1, N_PROMOTIONS) if random.random() < p_promo else None
                    base_price = random.uniform(25, 80)
                    price = round(base_price, 2)

                    w.writerow([
                        txn_id, sale_date_id, sale_time_id, showing_date_id, showing_time_id,
                        customer_id, channel_id, promo_id, movie_id, location_id,
                        price, 1
                    ])
                    rows_written += 1
                    pbar.update(1)

                txn_id += 1

    return path

# =========================
# MAIN: generate CSVs + COPY into Postgres
# =========================
def main():
    print("Generating CSV files...")
    date_csv = gen_dim_date()
    time_csv = gen_dim_time(step_minutes=15)
    cust_csv = gen_dim_customer()
    channel_csv, channel_ids = gen_dim_channel()
    promo_csv = gen_dim_promotion()
    movie_csv = gen_dim_movie()
    location_csv, location_count = gen_dim_location()
    fact_csv = gen_fact_ticket_sale(location_count, channel_ids)

    print("Connecting to Postgres and loading data with COPY...")
    conn = connect()

    # Load dimensions
    copy_csv_to_table(conn, date_csv, "dim_date", [
        "date_id","full_date","day_number","month_number","month_name",
        "quarter_number","year_number","week_of_year","iso_year",
        "day_of_week","is_weekend"
    ])
    copy_csv_to_table(conn, time_csv, "dim_time", [
        "time_id","full_time","hour_number","minute_number","time_bucket"
    ])
    copy_csv_to_table(conn, cust_csv, "dim_customer", [
        "customer_id","customer_name","gender","date_of_birth","address"
    ])
    copy_csv_to_table(conn, channel_csv, "dim_channel", [
        "channel_id","channel_type","system_name","browser_name"
    ])
    copy_csv_to_table(conn, promo_csv, "dim_promotion", [
        "promotion_id","promotion_description","discount_percent","start_date","end_date"
    ])
    copy_csv_to_table(conn, movie_csv, "dim_movie", [
        "movie_id","movie_title","language","release_date","production_cost",
        "production_country","genre_name","director_name","director_date_of_birth","director_gender"
    ])
    copy_csv_to_table(conn, location_csv, "dim_location", [
        "location_id","cinema_id_nk","cinema_address","cinema_city","cinema_state",
        "hall_id_nk","hall_capacity","hall_size_category"
    ])

    # Load fact
    copy_csv_to_table(conn, fact_csv, "fact_ticket_sale", [
        "transaction_id","sale_date_id","sale_time_id","showing_date_id","showing_time_id",
        "customer_id","channel_id","promotion_id","movie_id","location_id",
        "ticket_price","ticket_count"
    ])

    conn.close()
    print("Done. Verify in pgAdmin:")
    print("  SELECT COUNT(*) FROM fact_ticket_sale;")

if __name__ == "__main__":
    main()
