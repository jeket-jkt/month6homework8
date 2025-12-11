from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.shortcuts import get_object_or_404
from django.db.models import Avg
from .models import Tag, Ingredient, Recipe, RecipeIngredient, Favorite, Comment, Rating
from .serializers import (
    TagSerializer, IngredientSerializer, RecipeReadSerializer,
    RecipeCreateUpdateSerializer, CommentSerializer, RatingSerializer
)
from .permissions import IsAuthorOrReadOnly, IsCommentAuthorOrReadOnly
from django_filters.rest_framework import DjangoFilterBackend

class TagViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = [AllowAny]

class IngredientViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Ingredient.objects.all()
    serializer_class = IngredientSerializer
    permission_classes = [AllowAny]
    filter_backends = [filters.SearchFilter]
    search_fields = ['name']

class RecipeViewSet(viewsets.ModelViewSet):
    queryset = Recipe.objects.all().select_related('author').prefetch_related('tags','recipe_ingredients__ingredient','comments','ratings','favorited_by')
    permission_classes = [IsAuthorOrReadOnly]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['author']
    search_fields = ['title']
    ordering_fields = ['time_minutes','created_at']

    def get_serializer_class(self):
        if self.action in ['list','retrieve']:
            return RecipeReadSerializer
        return RecipeCreateUpdateSerializer

    def get_permissions(self):
        if self.action in ['list','retrieve']:
            return [AllowAny()]
        if self.action in ['create']:
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsAuthorOrReadOnly()]

    def get_queryset(self):
        qs = super().get_queryset()
        fav = self.request.query_params.get('favorited')
        if fav and self.request.user.is_authenticated:
            if fav in ['1','true','True']:
                qs = qs.filter(favorited_by__user=self.request.user)
        return qs

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    @action(detail=True, methods=['post','delete'], permission_classes=[IsAuthenticated])
    def favorite(self, request, pk=None):
        recipe = self.get_object()
        if request.method == 'POST':
            obj, created = Favorite.objects.get_or_create(user=request.user, recipe=recipe)
            if created:
                return Response({'detail':'Added to favorites'}, status=status.HTTP_201_CREATED)
            return Response({'detail':'Already in favorites'}, status=status.HTTP_200_OK)
        else:
            Favorite.objects.filter(user=request.user, recipe=recipe).delete()
            return Response({'detail':'Removed from favorites'}, status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['post','delete'], permission_classes=[IsAuthenticated])
    def rating(self, request, pk=None):
        recipe = self.get_object()
        if request.method == 'POST':
            serializer = RatingSerializer(data={'recipe':recipe.id, 'value': request.data.get('value')}, context={'request':request})
            serializer.is_valid(raise_exception=True)
            rating_obj, created = Rating.objects.update_or_create(user=request.user, recipe=recipe, defaults={'value':serializer.validated_data['value']})
            return Response({'detail': 'Rated', 'value': rating_obj.value}, status=status.HTTP_200_OK)
        else:
            Rating.objects.filter(user=request.user, recipe=recipe).delete()
            return Response({'detail':'Rating removed'}, status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['get','post'], permission_classes=[AllowAny,])
    def comments(self, request, pk=None):
        recipe = self.get_object()
        if request.method == 'GET':
            qs = recipe.comments.all().select_related('author').order_by('-created_at')
            serializer = CommentSerializer(qs, many=True)
            return Response(serializer.data)
        else:
            if not request.user.is_authenticated:
                return Response({'detail':'Authentication credentials were not provided.'}, status=status.HTTP_401_UNAUTHORIZED)
            data = request.data.copy()
            data['recipe'] = recipe.id
            serializer = CommentSerializer(data=data, context={'request':request})
            serializer.is_valid(raise_exception=True)
            serializer.save(author=request.user, recipe=recipe)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

class CommentViewSet(viewsets.ModelViewSet):
    queryset = Comment.objects.all().select_related('author','recipe')
    serializer_class = CommentSerializer
    permission_classes = [IsCommentAuthorOrReadOnly]

    def get_permissions(self):
        if self.action in ['list','retrieve']:
            return [AllowAny()]
        if self.action in ['create']:
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsCommentAuthorOrReadOnly()]

class ShoppingListView(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    def create(self, request):
        user = request.user
        favorites = Favorite.objects.filter(user=user).select_related('recipe')
        if not favorites.exists():
            return Response([], status=200)
        agg = {}
        for fav in favorites:
            recipe = fav.recipe
            for ri in recipe.recipe_ingredients.select_related('ingredient').all():
                key = (ri.ingredient.name, ri.ingredient.unit)
                agg[key] = agg.get(key, 0) + float(ri.amount)
        result = [{'ingredient': k[0], 'unit': k[1], 'amount': v} for k,v in agg.items()]
        return Response(result, status=200)