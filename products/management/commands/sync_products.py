import hashlib
from datetime import datetime, timedelta

import requests
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from products.models import Category, Status, Product


API_URL = "https://recruitment.fastprint.co.id/tes/api_tes_programmer"
API_USERNAME_SEED = "tesprogrammer040226C17"


def md5(s: str) -> str:
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def build_password_candidates(base_date: datetime):
    dates = [base_date - timedelta(days=1), base_date, base_date + timedelta(days=1)]
    candidates = []

    for d in dates:
        yy = str(d.year)[-2:]
        raw1 = f"bisacoding-{d.day}-{d.month}-{yy}"
        raw2 = f"bisacoding-{d.day:02d}-{d.month:02d}-{yy}"
        candidates.append(raw1)
        candidates.append(raw2)

    seen = set()
    uniq = []
    for c in candidates:
        if c not in seen:
            uniq.append(c)
            seen.add(c)
    return uniq


class Command(BaseCommand):
    help = "Sync products from FastPrint API and save to database"

    def handle(self, *args, **options):
        session = requests.Session()
        base_date = datetime.now()

        # 1) ambil username terbaru dari header
        self.stdout.write(f"Local datetime now: {base_date}")
        self.stdout.write("Fetching latest username hint...")

        try:
            r0 = session.post(API_URL, data={"username": API_USERNAME_SEED, "password": "x"}, timeout=30)
        except requests.RequestException as e:
            raise CommandError(f"Initial request failed: {e}")

        header_user = r0.headers.get("X-Credentials-Username")
        if not header_user:
            raise CommandError("Cannot read X-Credentials-Username from header.")

        username = header_user.split(" ")[0].strip()
        self.stdout.write(self.style.SUCCESS(f"Using username from header: {username}"))

        # 2) cari password yang cocok
        candidates = build_password_candidates(base_date)
        self.stdout.write(f"Trying {len(candidates)} password candidates...")

        api_data = None

        for raw in candidates:
            password_md5 = md5(raw)
            self.stdout.write(f"\nTrying raw: {raw}")
            self.stdout.write(f"MD5: {password_md5}")

            payload = {"username": username, "password": password_md5}

            try:
                resp = session.post(API_URL, data=payload, timeout=30)
            except requests.RequestException as e:
                raise CommandError(f"Request failed: {e}")

            self.stdout.write(f"HTTP Status: {resp.status_code}")

            try:
                data = resp.json()
            except Exception:
                snippet = (resp.text or "")[:300]
                self.stdout.write(self.style.WARNING(f"Non-JSON response snippet:\n{snippet}"))
                continue

            if resp.status_code == 200 and isinstance(data, dict) and isinstance(data.get("data"), list):
                api_data = data["data"]
                self.stdout.write(self.style.SUCCESS(f"SUCCESS ✅ Got {len(api_data)} products from API"))
                break

            if isinstance(data, dict) and "ket" in data:
                self.stdout.write(f"API says: {data.get('ket')}")
            else:
                self.stdout.write(f"API response: {data}")

        if api_data is None:
            raise CommandError("Failed to authenticate and fetch data from API.")

        # 3) simpan ke DB (atomic biar aman)
        created_products = 0
        updated_products = 0
        created_categories = 0
        created_statuses = 0

        with transaction.atomic():
            for item in api_data:
                # mapping aman: strip string
                ext_id = int(item.get("id_produk"))
                name = (item.get("nama_produk") or "").strip()
                price = int(item.get("harga") or 0)

                cat_name = (item.get("kategori") or "").strip()
                status_name = (item.get("status") or "").strip()

                if not name or not cat_name or not status_name:
                    # skip data aneh
                    continue

                category, cat_created = Category.objects.get_or_create(name=cat_name)
                if cat_created:
                    created_categories += 1

                status, st_created = Status.objects.get_or_create(name=status_name)
                if st_created:
                    created_statuses += 1

                obj, created = Product.objects.update_or_create(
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

        self.stdout.write(self.style.SUCCESS("\n✅ Sync finished"))
        self.stdout.write(f"Categories created: {created_categories}")
        self.stdout.write(f"Statuses created: {created_statuses}")
        self.stdout.write(f"Products created: {created_products}")
        self.stdout.write(f"Products updated: {updated_products}")
