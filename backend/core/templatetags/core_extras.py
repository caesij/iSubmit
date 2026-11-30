from django import template

from core.date_formatting import format_display_date, format_display_time

register = template.Library()

@register.filter
def get_attr(obj, attr_name):
    return getattr(obj, attr_name, False)


@register.filter
def display_date(value, user=None):
    return format_display_date(value, user)


@register.filter
def display_time(value, user=None):
    return format_display_time(value, user)

@register.filter
def file_basename(value):
    """Display the filename without its storage directory."""
    return str(value or '').replace(chr(92), '/').rsplit('/', 1)[-1]


@register.filter
def file_extension(value):
    filename = file_basename(value)
    return filename.rsplit('.', 1)[-1] if '.' in filename else ''
