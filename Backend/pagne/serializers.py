from rest_framework import serializers
from .models import Category, Product, Cart, CartItem, Order, OrderItem, ProductReview, Promotion
from django.utils import timezone


# pagne/serializers.py - AJOUTER ces serializers
from django.contrib.auth.models import User
from rest_framework import serializers

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'is_staff']
        read_only_fields = ['id', 'is_staff']

class UserRegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'password', 'password_confirm']

    def validate(self, data):
        if data['password'] != data['password_confirm']:
            raise serializers.ValidationError("Les mots de passe ne correspondent pas")
        return data

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        user = User.objects.create_user(**validated_data)
        return user

class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'date_joined']
        read_only_fields = ['id', 'date_joined']

class CategorySerializer(serializers.ModelSerializer):
    product_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = [
            'id', 'name', 'description', 'image', 'quality',
            'price_range_min', 'price_range_max', 'is_active',
            'created_at', 'product_count'
        ]
        read_only_fields = ['id', 'created_at', 'product_count']

    def get_product_count(self, obj):
        return obj.products.count()

class CategoryListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'image', 'quality', 'is_active']


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    final_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    is_in_stock = serializers.BooleanField(read_only=True)
    average_rating = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            'id', 'sku', 'name', 'category', 'category_name', 'description',
            'price', 'final_price', 'unit', 'unit_value', 'pattern_type',
            'pattern_image', 'additional_images', 'stock', 'is_available',
            'is_in_stock', 'is_featured', 'colors', 'fabric_composition',
            'created_at', 'updated_at', 'average_rating', 'review_count'
        ]
        read_only_fields = ['id', 'sku', 'created_at', 'updated_at', 'final_price', 'is_in_stock']

    def get_average_rating(self, obj):
        reviews = obj.reviews.all()
        if reviews:
            return round(sum(review.rating for review in reviews) / len(reviews), 1)
        return 0

    def get_review_count(self, obj):
        return obj.reviews.count()

class ProductListSerializer(serializers.ModelSerializer):
    """Serializer léger pour les listes de produits"""
    category_name = serializers.CharField(source='category.name', read_only=True)
    final_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'sku', 'name', 'category_name', 'pattern_image',
            'price', 'final_price', 'unit', 'unit_value', 'is_available',
            'is_featured', 'stock', 'colors'
        ]


class CartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    product_image = serializers.ImageField(source='product.pattern_image', read_only=True)
    product_sku = serializers.CharField(source='product.sku', read_only=True)
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = CartItem
        fields = [
            'id', 'product', 'product_name', 'product_sku', 'product_image',
            'quantity', 'unit_price', 'total_price', 'added_at'
        ]
        read_only_fields = ['id', 'unit_price', 'total_price', 'added_at']

class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    total_items = serializers.IntegerField(read_only=True)

    class Meta:
        model = Cart
        fields = [
            'id', 'user', 'session_key', 'items',
            'total_price', 'total_items', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

class AddToCartSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, default=1)

    def validate_product_id(self, value):
        try:
            product = Product.objects.get(id=value, is_available=True)
            if product.stock <= 0:
                raise serializers.ValidationError("Ce produit est en rupture de stock")
            return value
        except Product.DoesNotExist:
            raise serializers.ValidationError("Produit non trouvé ou non disponible")

class UpdateCartItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CartItem
        fields = ['quantity']



class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            'id', 'product', 'product_name', 'unit_price',
            'quantity', 'total_price'
        ]
        read_only_fields = ['id', 'product_name', 'unit_price', 'total_price']

class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    user_email = serializers.EmailField(source='user.email', read_only=True)
    user_username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'user', 'user_email', 'user_username',
            'total_amount', 'status', 'payment_method', 'payment_status',
            'customer_name', 'customer_email', 'customer_phone', 'shipping_address',
            'items', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'order_number', 'total_amount', 'created_at', 'updated_at'
        ]

class CreateOrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = [
            'payment_method', 'customer_name',
            'customer_email', 'customer_phone', 'shipping_address'
        ]

    def validate(self, data):
        # Vérifier que le panier n'est pas vide
        request = self.context.get('request')
        if request and hasattr(request, 'cart'):
            if request.cart.items.count() == 0:
                raise serializers.ValidationError("Le panier est vide")
        return data




class ProductReviewSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    user_email = serializers.CharField(source='user.email', read_only=True)

    class Meta:
        model = ProductReview
        fields = [
            'id', 'product', 'user', 'user_name', 'user_email',
            'rating', 'comment', 'created_at'
        ]
        read_only_fields = ['id', 'user', 'created_at']

    def validate_rating(self, value):
        if value < 1 or value > 5:
            raise serializers.ValidationError("La note doit être entre 1 et 5")
        return value

class PromotionSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    is_active_now = serializers.SerializerMethodField()

    class Meta:
        model = Promotion
        fields = [
            'id', 'product', 'product_name', 'discount_percent',
            'start_date', 'end_date', 'is_active', 'is_active_now'
        ]
        read_only_fields = ['id', 'is_active_now']

    def get_is_active_now(self, obj):
        return obj.is_active and obj.start_date <= timezone.now() <= obj.end_date

    def validate(self, data):
        if data['start_date'] >= data['end_date']:
            raise serializers.ValidationError("La date de fin doit être après la date de début")
        return data




class StatsSerializer(serializers.Serializer):
    """Serializer pour les statistiques"""
    total_products = serializers.IntegerField()
    total_orders = serializers.IntegerField()
    total_revenue = serializers.DecimalField(max_digits=12, decimal_places=2)
    out_of_stock_products = serializers.IntegerField()

class SearchSerializer(serializers.Serializer):
    """Serializer pour la recherche"""
    query = serializers.CharField(max_length=100)
    category = serializers.IntegerField(required=False)
    min_price = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    max_price = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)



