import os
import threading
import webbrowser

from waitress import create_server

from libra import PRODUCT_NAME
from libra.app import create_app

if __name__ == "__main__":
    app = create_app()
    port = int(os.getenv("LIBRA_PORT", "5050"))
    server = create_server(app, host="127.0.0.1", port=port)
    url = f"http://127.0.0.1:{port}/"
    print(f"{PRODUCT_NAME} · Open {url} (Ctrl+C to stop)", flush=True)
    if not os.getenv("LIBRA_NO_BROWSER"):
        threading.Timer(0.4, webbrowser.open, args=(url,)).start()
    server.run()
