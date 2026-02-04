from django import template

register = template.Library()


@register.filter
def rupiah(value):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return value
    s = f"{value:,}".replace(",", ".")
    return f"Rp {s}"
