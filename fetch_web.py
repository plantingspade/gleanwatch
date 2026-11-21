import feedparser
import sqlite3
from flask import Flask, render_template_string

# Web application
app = Flask(__name__)

DB = "rss.db"

# RATINGS AND REASONS ARE PLACEHOLDERS,
# NEED TO BE REPLACED WITH ACTUAL RATINGS AND REASONS
SOURCES = [
    ("BBC Europe", "https://feeds.bbci.co.uk/news/world/europe/rss.xml", 5,
     "Established public broadcaster with editorial standards"),
    ("Kyiv Independent", "https://kyivindependent.com/feed/rss/", 3,
     "Independent outlet, Ukrainian perspective"),
    ("UN News", "https://news.un.org/feed/subscribe/en/news/region/europe/feed/rss.xml", 4,
     "Official UN source, humanitarian focus")
]

HTML_PAGE = """
<!DOCTYPE html>
<html>
<body>
    <ul>
        {% for row in rows %}
            <li>
                <a href="{{ row[2] }}">{{ row[0] }}</a> ({{ row[4] }})
                <ul>
                    <li>{{ row[1] }}</li>
                    <li>Date: {{ row[3] }}</li>
                </ul>
            </li>
        {% endfor %}
    </ul>
</body>
</html>
"""

def setup_db(conn):
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sources (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE,
        source_url TEXT,
        reliability INTEGER,
        reason TEXT
    )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            snippet TEXT,
            article_url TEXT UNIQUE,
            date TEXT,
            source_id INTEGER,
            FOREIGN KEY (source_id) REFERENCES sources(id)
        )
        """)

    cursor.executemany("INSERT OR IGNORE INTO sources (name, source_url, reliability, reason) VALUES (?, ?, ?, ?)", SOURCES)

    conn.commit()

def fetch_articles(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT id, source_url FROM sources")
    for source_id, source_url in cursor.fetchall():
        feed = feedparser.parse(source_url)
        for entry in feed.entries:
            data = (
                entry.get("title", ""),
                entry.get("description", ""),
                entry.get("link", ""),
                entry.get("published", ""),
                source_id
            )
            
            cursor.execute("INSERT OR IGNORE INTO articles (title, snippet, article_url, date, source_id) "
            "VALUES (?, ?, ?, ?, ?)", data)

    conn.commit()

@app.route("/")

def home():
    with sqlite3.connect(DB) as conn:
        setup_db(conn)
        fetch_articles(conn)
        rows = conn.execute("""
        SELECT a.title, a.snippet, a.article_url, a.date, s.name
        FROM articles a
        JOIN sources s ON a.source_id = s.id
        ORDER BY a.id DESC
        """).fetchall()
    return render_template_string(HTML_PAGE, rows=rows)

if __name__ == "__main__":
    app.run(debug=True)