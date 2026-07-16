import sys
import os
import uvicorn

# Add the 'src' directory to the Python path so the app can be found
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "src")))

from resume_ingestion.config.settings import get_settings

if __name__ == "__main__":
    settings = get_settings()
    print(f"Starting M2 Resume Ingestion Agent on http://{settings.host}:{settings.port}")
    uvicorn.run(
        "resume_ingestion.main:app", 
        host=settings.host, 
        port=settings.port, 
        reload=settings.debug
    )
