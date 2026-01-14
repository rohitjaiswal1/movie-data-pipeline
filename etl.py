import pandas as pd
import requests
import sqlite3
import time
import re

# ================= CONFIG =================
OMDB_API_KEY = "9679f5f2"   # <-- yahan apni API key paste karo
DB_NAME = "movies.db"

# ================= DATABASE =================
conn = sqlite3.connect(DB_NAME)
cursor = conn.cursor()

# Load schema
with open("schema.sql", "r") as f:
    cursor.executescript(f.read())

# ================= EXTRACT =================
movies = pd.read_csv("movies.csv")      # movieId, title, genres
movies = movies.head(50)   # sirf 50 movies for testing
ratings = pd.read_csv("ratings.csv")    # userId, movieId, rating, timestamp

# ================= TRANSFORM =================
def extract_year(title):
    match = re.search(r"\((\d{4})\)", title)
    return int(match.group(1)) if match else None

def clean_title(title):
    return re.sub(r"\(\d{4}\)", "", title).strip()

movies["release_year"] = movies["title"].apply(extract_year)
movies["clean_title"] = movies["title"].apply(clean_title)

# ================= OMDB API =================
def fetch_omdb_data(title):
    try:
        url = f"http://www.omdbapi.com/?t={title}&apikey={OMDB_API_KEY}"
        response = requests.get(url, timeout=5)
        data = response.json()
        if data.get("Response") == "True":
            return data
    except Exception as e:
        print(f"OMDb error for {title}: {e}")
    return {}

# ================= LOAD MOVIES =================
for _, row in movies.iterrows():
    omdb = fetch_omdb_data(row["clean_title"])
    time.sleep(0.2)  # rate limit safety

    cursor.execute("""
        INSERT OR REPLACE INTO movies
        (movie_id, title, release_year, genres, director, plot, imdb_rating, box_office)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        int(row["movieId"]),
        row["clean_title"],
        row["release_year"],
        row["genres"],
        omdb.get("Director"),
        omdb.get("Plot"),
        omdb.get("imdbRating"),
        omdb.get("BoxOffice")
    ))

# ================= LOAD RATINGS =================
ratings.drop_duplicates(subset=["userId", "movieId"], inplace=True)

for _, r in ratings.iterrows():
    cursor.execute("""
        INSERT INTO ratings (movie_id, user_id, rating, timestamp)
        VALUES (?, ?, ?, ?)
    """, (
        int(r["movieId"]),
        int(r["userId"]),
        float(r["rating"]),
        int(r["timestamp"])
    ))

conn.commit()
conn.close()

print("✅ ETL pipeline executed successfully")