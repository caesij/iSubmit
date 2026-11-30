import ipaddress


def mask_ip_address(value):
    """Return a subnet-level representation suitable for the general Audit Trail."""
    if not value:
        return ''

    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return ''

    prefix = 24 if address.version == 4 else 48
    return str(ipaddress.ip_network(f'{address}/{prefix}', strict=False))
