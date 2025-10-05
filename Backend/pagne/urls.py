# pagne/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from . import views

router = DefaultRouter()

# Enregistrement des ViewSets
router.register(r'categories', views.CategoryViewSet, basename='category')
router.register(r'products', views.ProductViewSet, basename='product')
router.register(r'cart', views.CartViewSet, basename='cart')
router.register(r'orders', views.OrderViewSet, basename='order')
router.register(r'reviews', views.ProductReviewViewSet, basename='review')
router.register(r'promotions', views.PromotionViewSet, basename='promotion')

urlpatterns = [
    # Routes des ViewSets
    path('', include(router.urls)),

    # Authentification JWT
    path('auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),


    # Authentification personnalisée
    path('auth/register/', views.register_user, name='register'),
    path('auth/profile/', views.user_profile, name='user_profile'),
    path('auth/change-password/', views.change_password, name='change_password'),
    path('auth/logout/', views.logout, name='logout'),

    # Routes utilitaires
    path('search/', views.SearchProductsView.as_view(), name='search-products'),
    path('stats/', views.StatsView.as_view(), name='stats'),

    # Actions panier
    path('cart/actions/add/', views.CartViewSet.as_view({'post': 'add_item'}), name='cart-add-item'),
    path('cart/actions/clear/', views.CartViewSet.as_view({'post': 'clear'}), name='cart-clear'),
    path('cart/items/<int:item_id>/update/', views.CartViewSet.as_view({'post': 'update_item'}), name='cart-update-item'),
    path('cart/items/<int:item_id>/remove/', views.CartViewSet.as_view({'delete': 'remove_item'}), name='cart-remove-item'),

    # Actions commandes
    path('orders/<int:pk>/cancel/', views.OrderViewSet.as_view({'post': 'cancel'}), name='order-cancel'),
]
