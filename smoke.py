import os
import subprocess
import tempfile
import threading
from pathlib import Path
import app

if __name__=="__main__":
    os.chdir(app.ROOT)
    for name in list(os.environ):
        if name.startswith("EA_") and name.endswith("_MODEL"):
            del os.environ[name]
    with tempfile.TemporaryDirectory() as tmp:
        app.DB=Path(tmp)/"test.db"
        app.init()
        with app.ThreadingHTTPServer(("127.0.0.1",0),app.Handler) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                subprocess.run(["node","smoke.cjs",f"http://127.0.0.1:{server.server_port}"],check=True)
            finally:
                server.shutdown()
