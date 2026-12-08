"""
Helpers for figuring out the address other devices should use to reach this
server. Works the same on a Windows/Mac dev machine and on a Raspberry Pi.

Why this exists: the host usually opens the game at http://localhost:5000,
but "localhost" on a player's phone means the phone itself. So for the join
link / QR code we need the computer's real network address (e.g.
192.168.1.42).

When the Cloudflare public link is running (see tunnel.py), that link is used
so players can join from any network.

Override: set the PUBLIC_URL environment variable to force a specific base
address, e.g.
    PUBLIC_URL=http://raspberrypi.local:5000
    PUBLIC_URL=http://10.42.0.1:5000        (Pi running its own hotspot)
"""
import os
import socket

_LOCAL_HOSTNAMES = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


def get_lan_ip():
    """Best guess at this machine's IP address on the local network."""
    # Ask the OS which interface it would use to reach an outside address.
    # This is UDP "connect", so no packets are actually sent, and it works
    # even if there is no internet access as long as a network is up.
    for target in ("10.255.255.255", "8.8.8.8"):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect((target, 1))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
        except OSError:
            pass
        finally:
            s.close()

    # Fallback: look up our own hostname.
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not ip.startswith("127."):
                return ip
    except OSError:
        pass

    return "127.0.0.1"


def _split_host_port(host_header):
    """'localhost:5000' -> ('localhost', '5000'); '[::1]:5000' -> ('::1', '5000')."""
    if host_header.startswith("["):  # IPv6 literal
        host, _, rest = host_header[1:].partition("]")
        port = rest[1:] if rest.startswith(":") else ""
        return host, port
    host, _, port = host_header.partition(":")
    return host, port


def public_base_url(request):
    """Base URL (scheme://host:port) that other devices can use to reach us."""
    override = os.environ.get("PUBLIC_URL", "").strip().rstrip("/")
    if override:
        return override

    from . import tunnel
    link = tunnel.public_url()
    if link:
        return link

    host, port = _split_host_port(request.host)
    if host.lower() not in _LOCAL_HOSTNAMES:
        # The host is already browsing via a real address (LAN IP or a
        # name like raspberrypi.local), so that address works for others too.
        return f"{request.scheme}://{request.host}"

    ip = get_lan_ip()
    return f"{request.scheme}://{ip}" + (f":{port}" if port else "")


# ---------- "is this request from the host's own computer?" ----------
# Used to keep quiz management (Create / Edit / Import / Delete / pictures) and
# hosting on the host computer only, so players who have the public link (or
# are on the same Wi-Fi) can join and play but can't change quizzes.
#
# Requests that come through the Cloudflare link arrive from cloudflared on
# this same computer (127.0.0.1), but Cloudflare always adds headers such as
# Cf-Connecting-Ip that a visitor can't remove, so those are never "host".
#
# To allow another device (e.g. managing a Raspberry Pi from your laptop on
# the same network), list its address in HOST_IPS, e.g. HOST_IPS=192.168.1.20
_FORWARD_HEADERS = ("Cf-Connecting-Ip", "Cf-Ray", "X-Forwarded-For", "Forwarded", "X-Real-Ip")
_own_ip_cache = {"ip": None, "at": 0.0}


def _own_ip():
    import time
    now = time.time()
    if now - _own_ip_cache["at"] > 30:
        _own_ip_cache.update(ip=get_lan_ip(), at=now)
    return _own_ip_cache["ip"]


def is_host_device(request):
    if any(request.headers.get(h) for h in _FORWARD_HEADERS):
        return False
    addr = (request.remote_addr or "").lower()
    if addr.startswith("::ffff:"):
        addr = addr[7:]
    if addr == "::1" or addr.startswith("127."):
        return True
    if addr and addr == _own_ip():          # host opened the game via its own LAN address
        return True
    extra = {a.strip() for a in os.environ.get("HOST_IPS", "").split(",") if a.strip()}
    return addr in extra
