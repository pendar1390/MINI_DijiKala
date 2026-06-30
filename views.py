from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.contrib import messages
from django.db import transaction
from django.core.exceptions import PermissionDenied
from decimal import Decimal
from .models import CustomerProfile, SellerProfile, Store, Product, CartItem, Order, OrderItem
from .forms import SignUpForm, StoreForm, ProductForm, BalanceForm

def get_customer(user):
    try: return user.customerprofile
    except: return CustomerProfile.objects.create(user=user)

def get_seller(user):
    try: return user.sellerprofile
    except: return None

def home(request):
    products = Product.objects.all().order_by('-created_at')
    return render(request, 'home.html', {'products': products})

def stores(request):
    return render(request, 'stores.html', {'stores': Store.objects.all()})

def store_detail(request, store_id):
    store = get_object_or_404(Store, id=store_id)
    return render(request, 'store_detail.html', {'store': store, 'products': store.products.all()})

@login_required
def seller_panel(request):
    seller = get_seller(request.user)
    if not seller:
        messages.error(request, "You are not a seller.")
        return redirect('home')
    return render(request, 'seller_panel.html', {'stores': seller.stores.all()})

@login_required
def create_store(request):
    seller = get_seller(request.user)
    if not seller:
        seller = SellerProfile.objects.create(user=request.user)
    if request.method == 'POST':
        form = StoreForm(request.POST)
        if form.is_valid():
            store = form.save(commit=False)
            store.owner = seller
            store.save()
            messages.success(request, "Store created!")
            return redirect('seller_panel')
    else:
        form = StoreForm()
    return render(request, 'create_store.html', {'form': form})

@login_required
def add_product(request, store_id):
    store = get_object_or_404(Store, id=store_id)
    if store.owner.user != request.user:
        raise PermissionDenied
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save(commit=False)
            product.store = store
            product.save()
            messages.success(request, "Product added!")
            return redirect('store_detail', store_id=store.id)
    else:
        form = ProductForm()
    return render(request, 'add_product.html', {'form': form, 'store': store})

@login_required
def customer_panel(request):
    return render(request, 'customer_panel.html', {'customer': get_customer(request.user)})

@login_required
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    customer = get_customer(request.user)
    item, created = CartItem.objects.get_or_create(customer=customer, product=product, defaults={'quantity':1})
    if not created:
        item.quantity += 1
        item.save()
    messages.success(request, "Added to cart!")
    return redirect('home')

@login_required
def cart(request):
    customer = get_customer(request.user)
    items = customer.cart_items.all()
    total = sum(i.product.price * i.quantity for i in items)
    return render(request, 'cart.html', {'cart_items': items, 'total': total})

@login_required
def remove_from_cart(request, item_id):
    item = get_object_or_404(CartItem, id=item_id, customer__user=request.user)
    item.delete()
    return redirect('cart')

@login_required
def payment(request):
    customer = get_customer(request.user)
    if request.method == 'POST':
        form = BalanceForm(request.POST)
        if form.is_valid():
            customer.balance += form.cleaned_data['amount']
            customer.save()
            messages.success(request, "Balance added!")
            return redirect('customer_panel')
    else:
        form = BalanceForm()
    return render(request, 'payment.html', {'form': form})

@login_required
@transaction.atomic
def checkout(request):
    customer = get_customer(request.user)
    items = customer.cart_items.all()
    if not items:
        return redirect('cart')
    total = Decimal('0.00')
    store_totals = {}
    for i in items:
        total += i.product.price * i.quantity
        store_totals[i.product.store.id] = store_totals.get(i.product.store.id, Decimal('0.00')) + (i.product.price * i.quantity)
    if customer.balance < total:
        messages.error(request, "Insufficient balance!")
        return redirect('payment')
    customer.balance -= total
    customer.save()
    order = Order.objects.create(customer=customer, total_amount=total)
    for i in items:
        OrderItem.objects.create(order=order, product=i.product, quantity=i.quantity, price=i.product.price)
    for sid, amount in store_totals.items():
        store = Store.objects.get(id=sid)
        store.balance += amount
        store.save()
    items.delete()
    messages.success(request, "Order placed!")
    return redirect('order_history')

@login_required
def order_history(request):
    customer = get_customer(request.user)
    return render(request, 'order_history.html', {'orders': customer.orders.all().order_by('-date_ordered')})

def signup(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            CustomerProfile.objects.create(user=user, phone='')
            login(request, user)
            return redirect('home')
    else:
        form = SignUpForm()
    return render(request, 'signup.html', {'form': form})

