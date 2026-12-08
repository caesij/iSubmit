import ipaddress


def mask_ip_address(value):
    if not value:
        return ''

    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return ''

    prefix = 24 if address.version == 4 else 48
    return str(ipaddress.ip_network(f'{address}/{prefix}', strict=False))
