from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import Product, Cart, CartItem

from django.contrib import admin
from .models import Product, Review

class ReviewInline(admin.TabularInline):
    model = Review
    extra = 1


class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'price', 'is_active')
    inlines = [ReviewInline]
admin.register(Product, ProductAdmin)
admin.site.register(Review)


admin.site.register(Cart)
admin.site.register(CartItem)
from .models import Order, OrderItem

admin.site.register(Order)
admin.site.register(OrderItem)


