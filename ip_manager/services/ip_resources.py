import ipaddress

from ..db import get_db
from .rules import SUBNETS


def subnet_summary():
    db = get_db()
    rows = db.execute("SELECT ip FROM devices").fetchall()
    used = {row["ip"] for row in rows}
    summaries = []
    for subnet in SUBNETS:
        usable = [str(address) for address in subnet.hosts()]
        used_count = sum(1 for ip in usable if ip in used)
        summaries.append({"network": str(subnet), "used": used_count, "total": len(usable), "available": len(usable) - used_count, "percent": round(used_count / len(usable) * 100, 1), "available_ips": [ip for ip in usable if ip not in used]})
    return summaries


def available_for_subnet(subnet_text):
    subnet = next((item for item in SUBNETS if str(item) == subnet_text), None)
    if subnet is None:
        return None
    used = {row["ip"] for row in get_db().execute("SELECT ip FROM devices").fetchall()}
    return [str(ip) for ip in subnet.hosts() if str(ip) not in used]

