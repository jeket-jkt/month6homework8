from rest_framework.routers import DefaultRouter
from django.urls import path, include
from .views import TagViewSet, IngredientViewSet, RecipeViewSet, CommentViewSet, ShoppingListView

router = DefaultRouter()
router.register(r'tags', TagViewSet, basename='tag')
router.register(r'ingredients', IngredientViewSet, basename='ingredient')
router.register(r'recipes', RecipeViewSet, basename='recipe')
router.register(r'comments', CommentViewSet, basename='comment')

urlpatterns = [
    path('', include(router.urls)),
    path('shopping-list/', ShoppingListView.as_view({'post':'create'}), name='shopping-list'),
]