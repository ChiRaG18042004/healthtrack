from fastapi import FastAPI

app = FastAPI(title="HealthTrack")


@app.get("/health")
def health():
    return {"status": "ok"}