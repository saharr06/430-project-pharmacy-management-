from datetime import timedelta
from django.utils import timezone

def is_expired(medication):
    return medication.expiry_date is not None and medication.expiry_date < timezone.localdate()

def is_near_expiry(medication):
    today = timezone.localdate()
    return medication.expiry_date is not None and today <= medication.expiry_date <= today + timedelta(days=14)

def days_remaining(medication):
    if medication.expiry_date is None:
        return None
    return (medication.expiry_date - timezone.localdate()).days


# Stock entries are the source of truth for individual expiry dates.
def stock_breakdown(medication, today, warning_days):
    entries = [entry for entry in medication.stock_entries.all() if entry.quantity > 0]
    rows = []
    for entry in entries:
        remaining = (entry.expiry_date - today).days
        status = "expired" if remaining < 0 else "near" if remaining <= warning_days else "good"
        rows.append({"id": entry.pk, "quantity": entry.quantity,
                     "expiry_date": entry.expiry_date, "received_at": entry.received_at,
                     "days_remaining": remaining, "status": status})
    # Legacy records without entries are displayed explicitly, not mixed into newer stock.
    if not rows and medication.quantity > 0:
        remaining = (medication.expiry_date - today).days
        status = "expired" if remaining < 0 else "near" if remaining <= warning_days else "good"
        rows.append({"id": None, "quantity": medication.quantity,
                     "expiry_date": medication.expiry_date, "received_at": None,
                     "days_remaining": remaining, "status": status})
    medication.stock_rows = rows
    medication.expired_quantity = sum(row["quantity"] for row in rows if row["status"] == "expired")
    medication.near_quantity = sum(row["quantity"] for row in rows if row["status"] == "near")
    medication.good_quantity = sum(row["quantity"] for row in rows if row["status"] == "good")
    medication.available_quantity = medication.near_quantity + medication.good_quantity
    return medication
