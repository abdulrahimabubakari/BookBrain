import os
from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv
import requests
import json
import time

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

    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    response = None
    for attempt in range(3):
        response = requests.get(GOOGLE_BOOKS_URL, params=params, headers=headers, timeout=10)
        if response.status_code == 200:
            break
        if response.status_code == 503:
            time.sleep(2)
            continue
        break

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
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent"
@app.get("/analyze")
def analyze_books(topic: str, level: str = "uni", max_results: int = 20):
    if level not in ("hs", "uni", "prof"):
        raise HTTPException(status_code=400, detail="level must be one of: hs, uni, prof")

    if not GEMINI_API_KEY:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY not configured on server")

    search_result = search_books(topic, max_results)
    books = search_result["books"]

    if not books:
        raise HTTPException(status_code=404, detail="No books found for this topic to analyze")

    level_instruction = {
        "hs": "Write for a high school student: plain language, no jargon, encouraging tone.",
        "uni": "Write for a university student: academic tone, assumes some background knowledge.",
        "prof": "Write for a professor or researcher: full scholarly depth, precise and unhedged."
    }[level]

    book_list = "\n".join(
        f"{i}. \"{b['title']}\" {'—' + b['subtitle'] if b.get('subtitle') else ''} "
        f"by {', '.join(b['authors'])} ({b.get('publishedDate', 'n.d.')}). "
        f"{b.get('description') or 'No description available.'}"
        for i, b in enumerate(books)
    )

    prompt = f"""You are a research librarian helping someone at the "{level}" level ({level_instruction}) research this topic: "{topic}".

Here are books returned from a catalog search:
{book_list}

Respond with ONLY a JSON object (no markdown fences, no preamble) with this exact shape:
{{
  "synthesis": "one paragraph (4-6 sentences) synthesizing what these books collectively say about the topic, written at the specified level",
  "gaps": ["2-4 short phrases describing what's missing or under-covered in this set of books"],
  "angles": ["3-5 specific unexplored research questions/angles suggested by gaps in this literature"],
  "rankings": [{{"index": 0, "score": 8, "reason": "one short sentence, under 20 words, on why this book matters for the topic"}}]
}}
The rankings array must include one entry per book index (0 to {len(books) - 1}), score 1-10."""

    headers = {
        "x-goog-api-key": GEMINI_API_KEY,
        "content-type": "application/json"
    }
    payload = {
        "contents": [{"parts": [{"text": prompt}]}]
    }

    response = requests.post(GEMINI_URL, headers=headers, json=payload, timeout=30)

    if response.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail=f"Gemini API returned {response.status_code}: {response.text[:300]}"
        )

    data = response.json()
    raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
    clean_text = raw_text.replace("```json", "").replace("```", "").strip()

    try:
        analysis = json.loads(clean_text)
    except json.JSONDecodeError:
        raise HTTPException(status_code=502, detail=f"Claude returned non-JSON output: {clean_text[:300]}")

    return {
        "topic": topic,
        "level": level,
        "books": books,
        "analysis": analysis
    }