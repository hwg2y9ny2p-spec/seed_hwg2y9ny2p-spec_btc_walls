import http.server, socketserver, subprocess, threading, time

def updater():
    while True:
        subprocess.run(["/Library/Frameworks/Python.framework/Versions/3.15/bin/python3", "/Users/aom/btc_pine_seed/sync_walls.py"], check=False)
        time.sleep(60)

threading.Thread(target=updater, daemon=True).start()

class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        with open("/Users/aom/btc_pine_seed/data/BTC_WALLS.csv") as f:
            last = f.readlines()[-1].strip().split(",")
        payload = f"{last[1]},{last[2]},{last[3]},{last[4]}"
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(payload.encode())

socketserver.TCPServer(("", 8765), Handler).serve_forever()
