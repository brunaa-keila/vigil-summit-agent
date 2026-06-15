"""
Application entry point.
Run with: python run.py
Or:        uvicorn backend.api.main:app --reload
"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "backend.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
