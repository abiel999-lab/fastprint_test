from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name_plural = "Categories"

    def __str__(self):
        return self.name


class Status(models.Model):
    name = models.CharField(max_length=50, unique=True)

    class Meta:
        verbose_name_plural = "Statuses"

    def __str__(self):
        return self.name


class Product(models.Model):
    external_id = models.IntegerField(unique=True, null=True, blank=True)

    name = models.CharField(max_length=200)
    price = models.BigIntegerField()
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    status = models.ForeignKey(Status, on_delete=models.PROTECT, related_name="products")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

