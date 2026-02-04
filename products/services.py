import hashlib
from datetime import datetime, timedelta

import requests
from django.db import transaction

from .models import Category, Status, Product

API_URL = "https://recruitment.fastprint.co.id/tes/api_tes_programmer"
API_USERNAME_SEED = "tesprogrammer040226C17"


def md5(s: str) -> str:
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def build_password_candidates(base_date: datetime):
    dates = [base_date - timedelta(days=1), base_date, base_date + timedelta(days=1)]
    candidates = []
    for d in dates:
        yy = str(d.year)[-2:]
        candidates.append(f"bisacoding-{d.day}-{d.month}-{yy}")
        candidates.append(f"bisacoding-{d.day:02d}-{d.month:02d}-{yy}")
    # uniq keep order
    seen, uniq = set(), []
    for c in candidates:
        if c not in seen:
            uniq.append(c)
            seen.add(c)
    return uniq


def fetch_products_from_api():
    session = requests.Session()
    base_date = datetime.now()

    r0 = session.post(API_URL, data={"username": API_USERNAME_SEED, "password": "x"}, timeout=30)
    header_user = r0.headers.get("X-Credentials-Username")
    if not header_user:
        raise RuntimeError("Cannot read X-Credentials-Username from header.")

    username = header_user.split(" ")[0].strip()
    candidates = build_password_candidates(base_date)

    for raw in candidates:
        password_md5 = md5(raw)
        resp = session.post(API_URL, data={"username": username, "password": password_md5}, timeout=30)
        data = resp.json()

        if resp.status_code == 200 and isinstance(data, dict) and isinstance(data.get("data"), list):
            return data["data"]

    raise RuntimeError("Failed to authenticate or fetch data from API.")


def sync_products_to_db(items: list[dict]):
    created_products = updated_products = 0
    created_categories = created_statuses = 0

    with transaction.atomic():
        for item in items:
            ext_id = int(item.get("id_produk"))
            name = (item.get("nama_produk") or "").strip()
            price = int(item.get("harga") or 0)
            cat_name = (item.get("kategori") or "").strip()
            status_name = (item.get("status") or "").strip()

            if not name or not cat_name or not status_name:
                continue

            category, cat_created = Category.objects.get_or_create(name=cat_name)
            if cat_created:
                created_categories += 1

            status, st_created = Status.objects.get_or_create(name=status_name)
            if st_created:
                created_statuses += 1

            _, created = Product.objects.update_or_create(
                external_id=ext_id,
                defaults={
                    "name": name,
                    "price": price,
                    "category": category,
                    "status": status,
                },
            )
            if created:
                created_products += 1
            else:
                updated_products += 1

    return {
        "created_categories": created_categories,
        "created_statuses": created_statuses,
        "created_products": created_products,
        "updated_products": updated_products,
    }
