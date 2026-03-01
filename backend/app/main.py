from fastapi import FastAPI

app = FastAPI(title="Pointalor API")


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
