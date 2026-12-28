def bulk_percent(quantity):
    if quantity > 10:
        return 5
    return 0


def discounted_cents(cents, percent):
    return cents * (100 - percent) // 100


def split_cents(total_cents):
    return divmod(total_cents, 100)


def order_total(items):
    # Add the cents of each item times its quantity.
    total = sum(cents * quantity for cents, quantity in items)
    quantity = sum(quantity for _, quantity in items)
    return discounted_cents(total, bulk_percent(quantity))
