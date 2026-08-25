import ipaddress
import os


IMPORT_HEADERS = ["IP", "電腦名稱", "使用人", "作業系統", "單位部門", "設備類型", "設備型號", "備註"]
DEFAULT_DEVICE_TYPES = ["電腦", "伺服器", "印表機", "交換機", "其他連網設備"]
DEFAULT_SUBNET_CIDRS = "192.168.10.0/24,192.168.20.0/24"


def load_subnets():
    raw_value = os.environ.get("IP_MANAGER_SUBNETS", DEFAULT_SUBNET_CIDRS)
    networks = []
    for cidr in (item.strip() for item in raw_value.split(",")):
        if not cidr:
            continue
        try:
            network = ipaddress.ip_network(cidr, strict=True)
        except ValueError as exc:
            raise RuntimeError(f"IP_MANAGER_SUBNETS 包含無效網段：{cidr}") from exc
        if network.version != 4 or network.prefixlen != 24:
            raise RuntimeError(f"IP_MANAGER_SUBNETS 僅接受 IPv4 /24 網段：{cidr}")
        networks.append(network)
    if not networks:
        raise RuntimeError("IP_MANAGER_SUBNETS 至少需要設定一個 IPv4 /24 網段")
    if len(set(networks)) != len(networks):
        raise RuntimeError("IP_MANAGER_SUBNETS 不可包含重複網段")
    return tuple(networks)


SUBNETS = load_subnets()


def normalize(value):
    return str(value or "").strip()


def allowed_ip(value):
    try:
        address = ipaddress.ip_address(normalize(value))
    except ValueError:
        return False
    return address.version == 4 and any(address in subnet and address not in (subnet.network_address, subnet.broadcast_address) for subnet in SUBNETS)


def network_for_ip(value):
    try:
        address = ipaddress.ip_address(normalize(value))
    except ValueError:
        return None
    return next((subnet for subnet in SUBNETS if address in subnet), None)