"""Start the web app: python -m bja_mosaic.web [--lan] [--port 8000] [--data FOLDER]

By default it only answers on this computer (127.0.0.1). With --lan it also
answers other devices on your home network, still behind the access code.
"""

from __future__ import annotations

import argparse
import socket
from pathlib import Path

import uvicorn

from .app import create_app


def lan_address() -> str | None:
    """This computer's address on the home network (no traffic is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="bja_mosaic.web", description="Run the mosaic web app.")
    ap.add_argument("--lan", action="store_true", help="let other devices on your home network connect")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--data", type=Path, default=Path.home() / "bja-mosaic-data",
                    help="where projects and the access code are kept (default: ~/bja-mosaic-data)")
    args = ap.parse_args(argv)

    app = create_app(args.data)
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    print("\n  Tidy Mosaics is starting.")
    print(f"  On this computer:  http://127.0.0.1:{args.port}")
    if args.lan:
        ip = lan_address()
        if ip:
            print(f"  On the tablet:     http://{ip}:{args.port}")
        print("  (Only devices on your home network can reach it. Don't forward this port on your router.)")
    print(f"  Access code:       {app.state.access_code}")
    print(f"  Projects saved in: {args.data.resolve()}")
    print("  Press Ctrl+C to stop.\n")
    uvicorn.run(app, host=host, port=args.port, server_header=False, proxy_headers=False,
                log_level="warning")


if __name__ == "__main__":
    main()
