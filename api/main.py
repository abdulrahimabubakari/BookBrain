from fastapi import FastAPI

app = FastAPI(title="BookBrain API")

@app.get("/")
def root():
    return {"status": "ok", "service": "bookbrain-api"}

@app.get("/health")
def health():
    return {"status": "healthy"}