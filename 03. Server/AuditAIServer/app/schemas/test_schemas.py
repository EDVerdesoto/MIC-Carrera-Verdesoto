from pydantic import BaseModel

class VideoCaptureRequest(BaseModel):
    date: str = "2026-04-15"
    hour: int = 10