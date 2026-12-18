"""One-command launcher for ResumeForge IITK."""

import webbrowser
import uvicorn


if __name__ == "__main__":
    print("=" * 60)
    print("  ResumeForge IITK — Dense LaTeX Studio & Line-Fill X-Ray")
    print("  Open: http://127.0.0.1:8080")
    print("  100% local & privacy-first (zero data leaves your machine)")
    print("=" * 60)
    try:
        webbrowser.open("http://127.0.0.1:8080")
    except Exception:
        pass
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8080, reload=False)
