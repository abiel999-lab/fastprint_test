from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.admin.views.decorators import staff_member_required
from .services import fetch_products_from_api, sync_products_to_db

from .forms import ProductForm
from .models import Product


def product_list(request):
    qs = Product.objects.select_related("category", "status").all().order_by("-updated_at")

    # default: hanya status "bisa dijual"
    qs = qs.filter(status__name__iexact="bisa dijual")

    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(category__name__icontains=q))

    return render(request, "products/product_list.html", {"products": qs, "q": q})


def product_create(request):
    form = ProductForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Produk berhasil ditambahkan.")
        return redirect("products:list")
    return render(request, "products/product_form.html", {"form": form, "mode": "create"})


def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, instance=product)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Produk berhasil diupdate.")
        return redirect("products:list")
    return render(request, "products/product_form.html", {"form": form, "mode": "edit", "product": product})


def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == "POST":
        product.delete()
        messages.success(request, "Produk berhasil dihapus.")
        return redirect("products:list")
    return render(request, "products/product_confirm_delete.html", {"product": product})

@staff_member_required
def sync_from_api(request):
    try:
        items = fetch_products_from_api()
        result = sync_products_to_db(items)
        messages.success(
            request,
            f"Sync sukses. Produk baru: {result['created_products']}, update: {result['updated_products']}. "
            f"Kategori baru: {result['created_categories']}, Status baru: {result['created_statuses']}."
        )
    except Exception as e:
        messages.error(request, f"Sync gagal: {e}")
    return redirect("products:list")
