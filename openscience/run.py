"""Start the OpenScience local server.

    python run.py            # start on http://127.0.0.1:8000 (creates and seeds the database on first run)
    python run.py --reset    # wipe the database and uploads, then reseed the demo data
    python run.py --port 9000
"""
import argparse
import os
import secrets
import shutil
import threading
import time
import urllib.error
import urllib.request
import webbrowser

from opensci import config as C
from opensci import pipeline as P
from opensci.db import DATA_DIR, DEFAULT_DB, UPLOAD_DIR, connect
from opensci.seed import seed, seed_showcase, seed_social
from opensci import __version__
from opensci import web
from opensci.web import DB_LOCK, serve

CANDIDATE_PORTS = [8000, 8080, 8765, 5050, 18000]
TOKEN_FILE = os.path.join(DATA_DIR, ".server_token")


def running_opensci(host, port):
    """Return the Server header if an OpenScience server already answers on this port, else None."""
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/api/version", timeout=1) as r:
            server = r.headers.get("Server", "")   # another app (Perry's meeting room) may answer here too
            return server if server.startswith("OpenScience") else None
    except urllib.error.HTTPError as err:          # old versions have no /api/version but still say who they are
        server = err.headers.get("Server", "")
        return server if server.startswith("OpenScience") else None
    except Exception:
        return None


def stop_old_servers(host, ports):
    """Stop OpenScience servers left running from an earlier start, so the browser never shows stale code."""
    token = open(TOKEN_FILE).read().strip() if os.path.exists(TOKEN_FILE) else ""
    stuck = []
    for port in ports:
        server = running_opensci(host, port)
        if not server:
            continue
        stopped = False
        if token:
            try:
                req = urllib.request.Request(f"http://{host}:{port}/api/shutdown", data=b"", method="POST",
                                             headers={"X-Shutdown-Token": token})
                urllib.request.urlopen(req, timeout=2).read()
                accepted = True
            except urllib.error.HTTPError:         # it answered, and refused (wrong token)
                accepted = False
            except Exception:                      # it often exits before its reply arrives: check below
                accepted = True
            for _ in range(20 if accepted else 0):
                time.sleep(0.25)
                if not running_opensci(host, port):
                    stopped = True
                    break
        if stopped:
            print(f"Stopped an older OpenScience server on port {port} ({server}).")
        else:
            stuck.append((port, server))
    return stuck


def scheduler_loop(db, every_s=300):
    while True:
        time.sleep(every_s)
        with DB_LOCK:
            n = P.run_scheduler(db)
        if n:
            print(f"  [scheduler] expired {n} invitation(s)")


def main():
    ap = argparse.ArgumentParser(description="OpenScience local journal server")
    ap.add_argument("--host", default=C.HOST)
    ap.add_argument("--port", type=int, default=C.PORT)
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--reset", action="store_true", help="delete the database and uploads, then reseed")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    if args.reset:
        if os.path.exists(args.db):
            os.remove(args.db)
        shutil.rmtree(os.path.join(DATA_DIR, "uploads"), ignore_errors=True)
        print("Database reset.")
    db = connect(args.db)
    if seed(db, UPLOAD_DIR):
        print(f"Seeded demo data. Every demo account's password is '{C.DEMO_PASSWORD}'.")
    else:
        if seed_showcase(db):
            print("Added showcase papers for the topics.")
        if seed_social(db):
            print("Added demo posts to the feed.")
    P.run_scheduler(db)
    threading.Thread(target=scheduler_loop, args=(db,), daemon=True).start()

    ports = [args.port] + [p for p in CANDIDATE_PORTS if p != args.port]
    stuck = stop_old_servers(args.host, ports)
    if stuck:
        print("\n" + "!" * 78)
        for port, server in stuck:
            print(f"  An OLD OpenScience server ({server}) is still running on port {port}.")
        print("  It is showing old pages. Close the terminal window it runs in, or on Windows run:")
        for port, _ in stuck:
            print(f"      netstat -ano | findstr :{port}      then   taskkill /PID <number at the end> /F")
        print("  then start this again. (From this version on, restarting stops old servers by itself.)")
        print("!" * 78 + "\n")
        raise SystemExit(1)

    # Windows often reserves ports (Hyper-V/WSL excluded ranges, WinError 10013), so fall back to free ones.
    httpd = None
    for port in ports + [0]:
        try:
            httpd = serve(db, args.host, port)
            break
        except OSError as err:
            print(f"Port {port or 'auto'} unavailable ({err.__class__.__name__}), trying another...")
    if httpd is None:
        raise SystemExit("Could not open any port. Try: python run.py --port 12345")
    web.SHUTDOWN_TOKEN = secrets.token_hex(16)
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(TOKEN_FILE, "w") as fh:
        fh.write(web.SHUTDOWN_TOKEN)
    url = f"http://{args.host}:{httpd.server_address[1]}/"
    print(f"OpenScience v{__version__} running at {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
