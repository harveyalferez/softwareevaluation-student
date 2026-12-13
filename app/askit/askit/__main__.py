import os
import uvicorn

uvicorn.run("askit.server:app", host=os.getenv("ASKIT_HOST", "127.0.0.1"), port=int(os.getenv("ASKIT_PORT", "8765")))
