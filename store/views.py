from decimal import Decimal
import json
import razorpay

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.csrf import csrf_exempt

from .models import (
    Product,
    Cart,
    CartItem,
    
    Order,
    OrderItem,
    Payment,
)


def home(request):
    products = Product.objects.filter(is_active=True)
    return render(request, 'home.html', {'products': products})

def signup_view(request):
    error = None
    if request.method == "POST":
        username = request.POST.get("username")
        email = request.POST.get("email")
        password = request.POST.get("password")
        password2 = request.POST.get("password2")
        if password != password2:
            error = "Passwords do not match"
        elif User.objects.filter(username=username).exists():
            error = "Username already exists"
        elif User.objects.filter(email=email).exists():
            error = "Email already exists"
        else:
            user = User.objects.create_user(username=username, email=email, password=password)
            user.save()
            login(request, user)
            return redirect('home')

    return render(request, 'signup.html', {'error': error})

def login_view(request):
    error = None
    if request.method == "POST":
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('home')
        else:
            error = "Invalid credentials"
    return render(request, 'login.html', {'error': error})

def logout_view(request):
    logout(request)
    return redirect('home')

def home(request):
    products = Product.objects.filter(is_active=True)
    return render(request, 'home.html', {'products': products})

def get_cart(request):
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
    else:
        cart_id = request.session.get('cart_id')
        if cart_id:
            cart = Cart.objects.filter(id=cart_id).first()
        else:
            cart = Cart.objects.create()
            request.session['cart_id'] = cart.id
    return cart

@login_required
def add_to_cart(request, product_id):
    cart = get_cart(request)
    product = get_object_or_404(Product, id=product_id)

    item, created = CartItem.objects.get_or_create(
        cart=cart,
        product=product
    )

    if not created:
        item.quantity += 1

    item.save()
    return HttpResponse(status=204)  


@login_required
def cart_view(request):
    cart = get_cart(request)
    items = cart.items.all()
    total = sum(item.total_price() for item in items)
    gst = total * Decimal('0.18')  
    grand_total = total + gst

    return render(request, 'cart.html', {
        'cart': cart,
        'items': items,
        'total': total,
        'gst': gst,
        'grand_total': grand_total
    })


@login_required
def update_cart(request, item_id, action):
    item = get_object_or_404(CartItem, id=item_id)

    if action == 'increase':
        item.quantity += 1
        item.save()

    elif action == 'decrease':
        if item.quantity > 1:
            item.quantity -= 1
            item.save()
        else:
            item.delete()

    return redirect('cart')

@login_required
def checkout(request):
    cart = get_cart(request)
    items = cart.items.all()

    if not items.exists():
        return redirect('cart')

    total = sum(item.total_price() for item in items)

    order = Order.objects.create(
        user=request.user,
        total_amount=total
    )

    for item in items:
        OrderItem.objects.create(
            order=order,
            product=item.product,
            quantity=item.quantity,
            price=item.product.price
        )

    client = razorpay.Client(
        auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
    )

    razorpay_order = client.order.create({
        "amount": int(total * 100),
        "currency": "INR",
        "payment_capture": 1
    })

    Payment.objects.create(
        order=order,
        razorpay_order_id=razorpay_order['id'],
        amount_paid=total,
        status='created'
    )

    return render(request, 'checkout.html', {
        'order': order,
        'razorpay_key': settings.RAZORPAY_KEY_ID,
        'razorpay_order_id': razorpay_order['id'],
        'amount': total
    })


@csrf_exempt
def payment_success(request):
    if request.method == "POST":
        razorpay_order_id = request.POST.get('razorpay_order_id')
        razorpay_payment_id = request.POST.get('razorpay_payment_id')
        razorpay_signature = request.POST.get('razorpay_signature')

        payment = get_object_or_404(
            Payment,
            razorpay_order_id=razorpay_order_id
        )

        payment.razorpay_payment_id = razorpay_payment_id
        payment.razorpay_signature = razorpay_signature
        payment.status = 'paid'
        payment.save()

        order = payment.order
        order.status = 'paid'
        order.save()

        # clear cart
        cart = Cart.objects.filter(user=order.user).first()
        if cart:
            cart.items.all().delete()

        return redirect('order_success')

@login_required
def order_success(request):
    return render(request, 'order_success.html')

def product_detail(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    reviews = product.reviews.all()
    return render(request, 'product_detail.html', {
        'product': product,
        'reviews': reviews,
    })
