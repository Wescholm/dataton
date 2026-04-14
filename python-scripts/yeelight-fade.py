"""
Yeelight LED Strip 1S — fade effect over LAN.

Prerequisites:
  - The strip must have "LAN Control" enabled in the Yeelight mobile app
    (Device settings -> LAN Control -> On).
  - Your computer must be on the same subnet as the strip.

Usage:
  python yeelight-fade.py                       # auto-discover, default fade
  python yeelight-fade.py --host 192.168.1.42   # skip discovery
  python yeelight-fade.py --duration 5000 --cycles 3 --from 10 --to 100

The protocol is JSON messages terminated by \r\n on TCP port 55443.
Discovery uses SSDP multicast to 239.255.255.250:1982.
"""

import argparse
import json
import socket
import sys
import time


SSDP_ADDR = "239.255.255.250"
SSDP_PORT = 1982
YEELIGHT_PORT = 55443


def discover(timeout: float = 2.0):
    """Send an SSDP M-SEARCH and return the first Yeelight that replies."""
    msg = (
        "M-SEARCH * HTTP/1.1\r\n"
        f"HOST: {SSDP_ADDR}:{SSDP_PORT}\r\n"
        'MAN: "ssdp:discover"\r\n'
        "ST: wifi_bulb\r\n"
        "\r\n"
    ).encode("utf-8")

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
    sock.settimeout(timeout)
    sock.sendto(msg, (SSDP_ADDR, SSDP_PORT))

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            data, addr = sock.recvfrom(2048)
        except socket.timeout:
            break
        headers = {}
        for line in data.decode("utf-8", errors="ignore").splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                headers[k.strip().lower()] = v.strip()
        location = headers.get("location", "")
        # location looks like: yeelight://192.168.1.42:55443
        if location.startswith("yeelight://"):
            hostport = location[len("yeelight://"):]
            host, _, port = hostport.partition(":")
            return host, int(port or YEELIGHT_PORT), headers
    return None


class YeelightClient:
    def __init__(self, host: str, port: int = YEELIGHT_PORT):
        self.host = host
        self.port = port
        self.sock = socket.create_connection((host, port), timeout=5)
        self._id = 0

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

    def send(self, method: str, params):
        self._id += 1
        payload = json.dumps({"id": self._id, "method": method, "params": params}) + "\r\n"
        self.sock.sendall(payload.encode("utf-8"))
        self.sock.settimeout(3)
        try:
            resp = self.sock.recv(4096).decode("utf-8", errors="ignore").strip()
        except socket.timeout:
            resp = ""
        return resp


def run_fade(client: YeelightClient, low: int, high: int, duration_ms: int, cycles: int):
    """Build a color-flow that smoothly fades brightness low<->high.

    Flow tuple: [duration_ms, mode, value, brightness]
      mode: 1=color, 2=color temperature, 7=sleep
      value: (for mode 2) color temperature in K
    We keep color temperature fixed at 4000K and only vary brightness.
    """
    flow = []
    for _ in range(max(1, cycles)):
        flow.append([duration_ms, 2, 4000, high])
        flow.append([duration_ms, 2, 4000, low])
    # count=0 means repeat flow_expression count/total_transitions times;
    # we pre-expanded cycles, so run once (count = len(flow)/... ). Using
    # count = cycles * 2 ensures it plays the whole thing exactly once.
    count = len(flow)
    # action_after: 0 = recover previous state, 1 = stay, 2 = off
    action_after = 0

    # Make sure the strip is on first.
    client.send("set_power", ["on", "smooth", 500])

    flow_expression = ",".join(
        f"{d},{m},{v},{b}" for d, m, v, b in flow
    )
    resp = client.send("start_cf", [count, action_after, flow_expression])
    return resp


def parse_args():
    p = argparse.ArgumentParser(description="Yeelight LED Strip 1S fade effect")
    p.add_argument("--host", help="IP of the strip (skips discovery)")
    p.add_argument("--port", type=int, default=YEELIGHT_PORT)
    p.add_argument("--duration", type=int, default=2000,
                   help="Milliseconds per half-cycle (default 2000)")
    p.add_argument("--cycles", type=int, default=5,
                   help="Number of low<->high cycles (default 5)")
    p.add_argument("--from", dest="low", type=int, default=5,
                   help="Low brightness 1-100 (default 5)")
    p.add_argument("--to", dest="high", type=int, default=100,
                   help="High brightness 1-100 (default 100)")
    return p.parse_args()


def main():
    args = parse_args()

    host, port = args.host, args.port
    if not host:
        print("Discovering Yeelight devices via SSDP...", file=sys.stderr)
        found = discover(timeout=2.0)
        if not found:
            print("No Yeelight responded. Check that LAN Control is enabled "
                  "and you're on the same subnet.", file=sys.stderr)
            sys.exit(1)
        host, port, headers = found
        print(f"Found {headers.get('model', '?')} at {host}:{port} "
              f"(id={headers.get('id', '?')})", file=sys.stderr)

    client = YeelightClient(host, port)
    try:
        resp = run_fade(client, args.low, args.high, args.duration, args.cycles)
        print(resp or "(no response)")
    finally:
        client.close()


if __name__ == "__main__":
    main()
