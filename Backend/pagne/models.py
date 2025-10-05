
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError
from django.utils import timezone

class Category(models.Model):
    QUALITY_CHOICES = [
        ('premium', 'Premium'),
        ('standard', 'Standard'),
        ('economy', 'Économique'),
    ]

    name = models.CharField(max_length=100, unique=True)  # Ex: "Vlisco", "Wax", "Bazin"
    description = models.TextField()
    image = models.ImageField(upload_to='categories/')
    quality = models.CharField(max_length=20, choices=QUALITY_CHOICES, default='standard')
    price_range_min = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    price_range_max = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ['name']

    def __str__(self):
        return self.name

    def clean(self):
        if self.price_range_min >= self.price_range_max:
            raise ValidationError("Le prix minimum doit être inférieur au prix maximum")


class Product(models.Model):
    FABRIC_UNIT_CHOICES = [
        ('metre', 'Mètre'),
        ('yard', 'Yard'),
        ('piece', 'Pièce'),
    ]

    PATTERN_CHOICES = [
        ('geometrique', 'Géométrique'),
        ('floral', 'Floral'),
        ('animalier', 'Animalier'),
        ('traditionnel', 'Traditionnel'),
        ('moderne', 'Moderne'),
    ]

    name = models.CharField(max_length=200)
    sku = models.CharField(max_length=100, unique=True, blank=True, null=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    unit = models.CharField(max_length=20, choices=FABRIC_UNIT_CHOICES, default='metre')
    unit_value = models.DecimalField(max_digits=6, decimal_places=2, help_text="Nombre de mètres/yards")  # Ex: 2.5 mètres
    pattern_type = models.CharField(max_length=50, choices=PATTERN_CHOICES, blank=True)
    pattern_image = models.ImageField(upload_to='products/patterns/')
    additional_images = models.JSONField(default=list, blank=True)  # Pour plusieurs images
    stock = models.PositiveIntegerField(default=0)
    is_available = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    colors = models.JSONField(default=list, help_text="Liste des couleurs disponibles")  # Ex: ["Rouge", "Bleu", "Jaune"]
    fabric_composition = models.CharField(max_length=200, blank=True, help_text="Ex: 100% coton")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def main_image(self):
        """Retourne l'image principale"""
        return self.pattern_image

    @property
    def is_in_stock(self):
        """Vérifie si le produit est en stock"""
        return self.stock > 0 and self.is_available

    @property
    def final_price(self):
        """Prix final avec promotions appliquées"""
        active_promotion = self.promotions.filter(
            is_active=True,
            start_date__lte=timezone.now(),
            end_date__gte=timezone.now()
        ).first()

        if active_promotion:
            return self.price * (1 - active_promotion.discount_percent / 100)
        return self.price

    def save(self, *args, **kwargs):
      if not self.sku:
          super().save(*args, **kwargs)
          if not self.sku:
              self.sku = f"PAG{self.id:06d}"
              super().save(update_fields=['sku'])
      else:
          super().save(*args, **kwargs)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['is_available', 'is_featured']),
            models.Index(fields=['category', 'is_available']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"{self.name} - {self.category.name}"

    def clean(self):
        if self.unit_value <= 0:
            raise ValidationError("La valeur unitaire doit être positive")



class Cart(models.Model):
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, null=True, blank=True)
    session_key = models.CharField(max_length=100, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def add_product(self, product, quantity=1):
        """Ajouter un produit au panier"""
        cart_item, created = CartItem.objects.get_or_create(
            cart=self,
            product=product,
            defaults={'quantity': quantity, 'unit_price': product.final_price}
        )
        if not created:
            cart_item.quantity += quantity
            cart_item.save()
        return cart_item

    def clear_cart(self):
        """Vider le panier"""
        self.items.all().delete()

    @property
    def total_price(self):
        return sum(item.total_price for item in self.items.all())

    @property
    def total_items(self):
        return sum(item.quantity for item in self.items.all())

    def __str__(self):
        return f"Panier {self.id} - {self.user.username if self.user else 'Session'}"

class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    added_at = models.DateTimeField(auto_now_add=True)

    @property
    def total_price(self):
        return self.unit_price * self.quantity

    class Meta:
        unique_together = ['cart', 'product']

    def __str__(self):
        return f"{self.quantity} x {self.product.name}"




class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('confirmed', 'Confirmée'),
        ('processing', 'En traitement'),
        ('shipped', 'Expédiée'),
        ('delivered', 'Livrée'),
        ('cancelled', 'Annulée'),
    ]

    PAYMENT_CHOICES = [
        ('cash', 'Paiement à la livraison'),
        ('mobile_money', 'Mobile Money'),
        ('card', 'Carte bancaire'),
    ]

    order_number = models.CharField(max_length=20, unique=True)
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES)
    payment_status = models.BooleanField(default=False)

    # Informations client
    customer_name = models.CharField(max_length=100)
    customer_email = models.EmailField()
    customer_phone = models.CharField(max_length=20)
    shipping_address = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'payment_status']),
            models.Index(fields=['user', 'created_at']),
        ]

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = f"CMD{self.created_at.strftime('%Y%m%d')}{Order.objects.count() + 1:04d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Commande {self.order_number} - {self.customer_name}"

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    product_name = models.CharField(max_length=200)  # Sauvegarde du nom au moment de la commande
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    total_price = models.DecimalField(max_digits=10, decimal_places=2)

    def save(self, *args, **kwargs):
        self.total_price = self.unit_price * self.quantity
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.quantity} x {self.product_name}"



class ProductReview(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    rating = models.PositiveIntegerField(choices=[(i, i) for i in range(1, 6)])
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['product', 'user']


class Promotion(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='promotions')
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(100)])
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    is_active = models.BooleanField(default=True)
