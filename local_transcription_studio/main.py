"""Main entry point for Local Transcription Studio."""

import os
import sys
import webbrowser
from pathlib import Path
import uvicorn
from dotenv import load_dotenv

load_dotenv()


def run():
    """Launch the transcription studio web interface."""
    # Ensure models directory exists
    models_dir = Path.home() / ".transcription-studio" / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    
    # Set model cache location
    os.environ["WHISPER_CACHE_DIR"] = str(models_dir)
    
    print("🎙️  Local Transcription Studio v0.1.0")
    print("=" * 50)
    print("Starting server...")
    print("Models will be cached in:", models_dir)
    print("\nOpening browser to http://localhost:8765")
    print("Press Ctrl+C to stop the server")
    print("=" * 50)
    
    # Open browser after slight delay
    import threading
    def open_browser():
        import time
        time.sleep(1.5)
        webbrowser.open("http://localhost:8765")
    
    threading.Thread(target=open_browser, daemon=True).start()
    
    # Run server
    uvicorn.run(
        "local_transcription_studio.server:app",
        host="0.0.0.0",
        port=8765,
        log_level="info"
    )


if __name__ == "__main__":
    run()
