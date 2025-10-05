from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from .models import Category, Product, Cart, CartItem, Order, OrderItem, ProductReview, Promotion
from .serializers import *
from django.contrib.auth.models import User
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.tokens import RefreshToken

class CategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]  # Tout le monde peut voir les catégories
    filter_backends = [DjangoFilterBackend, SearchFilter]
    search_fields = ['name', 'description']
    filterset_fields = ['quality', 'is_active']

    def get_queryset(self):
        return Category.objects.filter(is_active=True)

    def get_serializer_class(self):
        if self.action == 'list':
            return CategoryListSerializer
        return CategorySerializer

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        return [AllowAny()]

    @action(detail=True, methods=['get'])
    def products(self, request, pk=None):
        """Récupérer tous les produits d'une catégorie"""
        category = self.get_object()
        products = category.products.filter(is_available=True)
        serializer = ProductListSerializer(products, many=True)
        return Response(serializer.data)




class ProductViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['name', 'description', 'fabric_composition', 'colors']
    filterset_fields = ['category', 'is_available', 'is_featured', 'pattern_type', 'unit']
    ordering_fields = ['price', 'created_at', 'name']
    ordering = ['-created_at']

    def get_queryset(self):
        queryset = Product.objects.filter(is_available=True)

        # Filtre par prix
        min_price = self.request.query_params.get('min_price')
        max_price = self.request.query_params.get('max_price')
        if min_price:
            queryset = queryset.filter(price__gte=min_price)
        if max_price:
            queryset = queryset.filter(price__lte=max_price)

        return queryset

    def get_serializer_class(self):
        if self.action == 'list':
            return ProductListSerializer
        return ProductSerializer

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        return [AllowAny()]

    @action(detail=True, methods=['get'])
    def reviews(self, request, pk=None):
        """Récupérer les avis d'un produit"""
        product = self.get_object()
        reviews = product.reviews.all()
        serializer = ProductReviewSerializer(reviews, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def similar(self, request, pk=None):
        """Produits similaires (même catégorie)"""
        product = self.get_object()
        similar_products = Product.objects.filter(
            category=product.category,
            is_available=True
        ).exclude(id=product.id)[:8]
        serializer = ProductListSerializer(similar_products, many=True)
        return Response(serializer.data)


class CartViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]  # Permet aux utilisateurs non connectés
    serializer_class = CartSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated:
            return Cart.objects.filter(user=user)
        else:
            # Gestion par session pour utilisateurs non connectés
            session_key = self.request.session.session_key
            if session_key:
                return Cart.objects.filter(session_key=session_key)
            return Cart.objects.none()

    def get_object(self):
        """Récupère ou crée un panier pour l'utilisateur/session"""
        user = self.request.user
        session_key = self.request.session.session_key

        if user.is_authenticated:
            cart, created = Cart.objects.get_or_create(user=user)
        else:
            if not session_key:
                self.request.session.create()
                session_key = self.request.session.session_key
            cart, created = Cart.objects.get_or_create(session_key=session_key)

        return cart

    @action(detail=False, methods=['post'])
    def add_item(self, request):
        """Ajouter un produit au panier"""
        cart = self.get_object()
        serializer = AddToCartSerializer(data=request.data)

        if serializer.is_valid():
            product_id = serializer.validated_data['product_id']
            quantity = serializer.validated_data['quantity']

            try:
                product = Product.objects.get(id=product_id, is_available=True)

                # Vérifier le stock
                if product.stock < quantity:
                    return Response(
                        {"error": f"Stock insuffisant. Il reste {product.stock} unité(s)."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # Ajouter au panier
                cart_item, created = CartItem.objects.get_or_create(
                    cart=cart,
                    product=product,
                    defaults={'quantity': quantity, 'unit_price': product.final_price}
                )

                if not created:
                    cart_item.quantity += quantity
                    cart_item.save()

                return Response({"message": "Produit ajouté au panier"}, status=status.HTTP_200_OK)

            except Product.DoesNotExist:
                return Response({"error": "Produit non trouvé"}, status=status.HTTP_404_NOT_FOUND)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def update_item(self, request, item_id):
        """Modifier la quantité d'un produit dans le panier"""
        cart = self.get_object()

        try:
            cart_item = CartItem.objects.get(id=item_id, cart=cart)
            serializer = UpdateCartItemSerializer(cart_item, data=request.data)

            if serializer.is_valid():
                new_quantity = serializer.validated_data['quantity']

                # Vérifier le stock
                if cart_item.product.stock < new_quantity:
                    return Response(
                        {"error": f"Stock insuffisant. Il reste {cart_item.product.stock} unité(s)."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                if new_quantity <= 0:
                    cart_item.delete()
                    return Response({"message": "Produit retiré du panier"})
                else:
                    serializer.save()
                    return Response({"message": "Quantité mise à jour"})

            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        except CartItem.DoesNotExist:
            return Response({"error": "Produit non trouvé dans le panier"}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=False, methods=['delete'])
    def remove_item(self, request, item_id):
        """Retirer un produit du panier"""
        cart = self.get_object()

        try:
            cart_item = CartItem.objects.get(id=item_id, cart=cart)
            cart_item.delete()
            return Response({"message": "Produit retiré du panier"})
        except CartItem.DoesNotExist:
            return Response({"error": "Produit non trouvé dans le panier"}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=False, methods=['post'])
    def clear(self, request):
        """Vider le panier"""
        cart = self.get_object()
        cart.items.all().delete()
        return Response({"message": "Panier vidé"})




class OrderViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        user = self.request.user
        return Order.objects.filter(user=user).order_by('-created_at')

    def get_serializer_class(self):
        if self.action == 'create':
            return CreateOrderSerializer
        return OrderSerializer

    def create(self, request):
        """Créer une commande à partir du panier"""
        cart = Cart.objects.filter(user=request.user).first()

        if not cart or cart.items.count() == 0:
            return Response(
                {"error": "Le panier est vide"},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = CreateOrderSerializer(data=request.data, context={'request': request})

        if serializer.is_valid():
            # Calculer le total
            total_amount = cart.total_price

            # Créer la commande
            order = Order.objects.create(
                user=request.user,
                total_amount=total_amount,
                payment_method=serializer.validated_data['payment_method'],
                customer_name=serializer.validated_data['customer_name'],
                customer_email=serializer.validated_data['customer_email'],
                customer_phone=serializer.validated_data['customer_phone'],
                shipping_address=serializer.validated_data['shipping_address'],
            )

            # Créer les OrderItems
            for cart_item in cart.items.all():
                OrderItem.objects.create(
                    order=order,
                    product=cart_item.product,
                    product_name=cart_item.product.name,
                    unit_price=cart_item.unit_price,
                    quantity=cart_item.quantity,
                    total_price=cart_item.total_price
                )

                # Mettre à jour le stock
                cart_item.product.stock -= cart_item.quantity
                cart_item.product.save()

            # Vider le panier
            cart.items.all().delete()

            # Retourner la commande créée
            order_serializer = OrderSerializer(order)
            return Response(order_serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Annuler une commande"""
        order = self.get_object()

        if order.status in ['delivered', 'cancelled']:
            return Response(
                {"error": "Impossible d'annuler cette commande"},
                status=status.HTTP_400_BAD_REQUEST
            )

        order.status = 'cancelled'
        order.save()

        # Remettre les produits en stock
        for order_item in order.items.all():
            order_item.product.stock += order_item.quantity
            order_item.product.save()

        return Response({"message": "Commande annulée"})




class ProductReviewViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = ProductReviewSerializer

    def get_queryset(self):
        return ProductReview.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class PromotionViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    serializer_class = PromotionSerializer

    def get_queryset(self):
        return Promotion.objects.filter(is_active=True, end_date__gte=timezone.now())



from django.db.models import Count, Sum, Q
from rest_framework.views import APIView

class SearchProductsView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SearchSerializer(data=request.data)

        if serializer.is_valid():
            query = serializer.validated_data['query']
            category_id = serializer.validated_data.get('category')
            min_price = serializer.validated_data.get('min_price')
            max_price = serializer.validated_data.get('max_price')

            products = Product.objects.filter(is_available=True)

            # Recherche texte
            if query:
                products = products.filter(
                    Q(name__icontains=query) |
                    Q(description__icontains=query) |
                    Q(fabric_composition__icontains=query) |
                    Q(colors__icontains=query)
                )

            # Filtres supplémentaires
            if category_id:
                products = products.filter(category_id=category_id)
            if min_price:
                products = products.filter(price__gte=min_price)
            if max_price:
                products = products.filter(price__lte=max_price)

            serializer = ProductListSerializer(products, many=True)
            return Response(serializer.data)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class StatsView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        total_products = Product.objects.count()
        total_orders = Order.objects.count()
        total_revenue = Order.objects.filter(payment_status=True).aggregate(
            total=Sum('total_amount')
        )['total'] or 0
        out_of_stock_products = Product.objects.filter(stock=0).count()

        data = {
            'total_products': total_products,
            'total_orders': total_orders,
            'total_revenue': total_revenue,
            'out_of_stock_products': out_of_stock_products,
        }

        serializer = StatsSerializer(data)
        return Response(serializer.data)








@api_view(['POST'])
@permission_classes([AllowAny])
def register_user(request):
    """Inscription d'un nouvel utilisateur"""
    serializer = UserRegisterSerializer(data=request.data)

    if serializer.is_valid():
        user = serializer.save()

        # Créer un token JWT pour le nouvel utilisateur
        refresh = RefreshToken.for_user(user)

        return Response({
            'user': UserSerializer(user).data,
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'message': 'Utilisateur créé avec succès'
        }, status=status.HTTP_201_CREATED)

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET', 'PUT'])
@permission_classes([IsAuthenticated])
def user_profile(request):
    """Récupérer ou modifier le profil utilisateur"""
    if request.method == 'GET':
        serializer = UserProfileSerializer(request.user)
        return Response(serializer.data)

    elif request.method == 'PUT':
        serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def change_password(request):
    """Changer le mot de passe"""
    user = request.user

    if not user.check_password(request.data.get('old_password')):
        return Response(
            {'error': 'Ancien mot de passe incorrect'},
            status=status.HTTP_400_BAD_REQUEST
        )

    new_password = request.data.get('new_password')
    if len(new_password) < 8:
        return Response(
            {'error': 'Le mot de passe doit contenir au moins 8 caractères'},
            status=status.HTTP_400_BAD_REQUEST
        )

    user.set_password(new_password)
    user.save()

    return Response({'message': 'Mot de passe modifié avec succès'})

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout(request):
    """Déconnexion - Blacklist le token"""
    try:
        refresh_token = request.data["refresh_token"]
        token = RefreshToken(refresh_token)
        token.blacklist()
        return Response({'message': 'Déconnexion réussie'})
    except Exception as e:
        return Response(
            {'error': 'Token invalide'},
            status=status.HTTP_400_BAD_REQUEST
        )
