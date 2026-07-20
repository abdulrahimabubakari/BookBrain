import os
from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv
import requests

load_dotenv()

app = FastAPI(title="BookBrain API")

GOOGLE_BOOKS_URL = "https://www.googleapis.com/books/v1/volumes"
GOOGLE_BOOKS_API_KEY = os.getenv("GOOGLE_BOOKS_API_KEY")

@app.get("/")
def root():
    return {"status": "ok", "service": "bookbrain-api"}

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.get("/search")
def search_books(topic: str, max_results: int = 20):
    if not topic.strip():
        raise HTTPException(status_code=400, detail="Topic cannot be empty")

    params = {
        "q": topic,
        "maxResults": max_results,
        "printType": "books"
    }
    if GOOGLE_BOOKS_API_KEY:
        params["key"] = GOOGLE_BOOKS_API_KEY

    response = requests.get(GOOGLE_BOOKS_URL, params=params, timeout=10)

    if response.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail=f"Google Books API returned {response.status_code}: {response.text[:300]}"
        )

    data = response.json()
    items = data.get("items", [])

    books = []
    for item in items:
        info = item.get("volumeInfo", {})
        if not info.get("title"):
            continue
        books.append({
            "title": info.get("title"),
            "subtitle": info.get("subtitle"),
            "authors": info.get("authors", ["Unknown author"]),
            "publisher": info.get("publisher"),
            "publishedDate": info.get("publishedDate"),
            "description": info.get("description", "")[:500],
            "thumbnail": info.get("imageLinks", {}).get("thumbnail"),
            "infoLink": info.get("infoLink"),
        })

    return {"topic": topic, "count": len(books), "books": books}