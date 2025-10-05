# admin.py
from django.contrib import admin
from .models import Category, Product, Cart, Order, ProductReview, Promotion

admin.site.register(Category)
admin.site.register(Product)
admin.site.register(Cart)
admin.site.register(Order)
admin.site.register(ProductReview)
admin.site.register(Promotion)
