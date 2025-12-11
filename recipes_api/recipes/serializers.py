from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Tag, Ingredient, Recipe, RecipeIngredient, Favorite, Comment, Rating
from django.db import transaction
from decimal import Decimal

class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ['id', 'name']

class IngredientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ingredient
        fields = ['id', 'name', 'unit']

class RecipeIngredientSerializer(serializers.ModelSerializer):
    ingredient = IngredientSerializer()

    class Meta:
        model = RecipeIngredient
        fields = ['ingredient', 'amount']

class RecipeIngredientCreateSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)

class RecipeReadSerializer(serializers.ModelSerializer):
    author = serializers.ReadOnlyField(source='author.username')
    tags = TagSerializer(many=True)
    ingredients = serializers.SerializerMethodField()
    avg_rating = serializers.SerializerMethodField()
    is_favorited = serializers.SerializerMethodField()
    comments_count = serializers.SerializerMethodField()

    class Meta:
        model = Recipe
        fields = ['id','author','title','description','tags','ingredients','steps','time_minutes','created_at','avg_rating','is_favorited','comments_count']

    def get_ingredients(self, obj):
        qs = obj.recipe_ingredients.select_related('ingredient').all()
        return [{'id': ri.ingredient.id, 'name': ri.ingredient.name, 'unit': ri.ingredient.unit, 'amount': str(ri.amount)} for ri in qs]

    def get_avg_rating(self, obj):
        agg = obj.ratings.aggregate_avg = obj.ratings.aggregate_avg if False else None
        qs = obj.ratings.all()
        if not qs.exists():
            return None
        return round(sum(r.value for r in qs) / qs.count(), 2)

    def get_is_favorited(self, obj):
        user = self.context.get('request').user
        if not user or not user.is_authenticated:
            return False
        return obj.favorited_by.filter(user=user).exists()

    def get_comments_count(self, obj):
        return obj.comments.count()

class RecipeCreateUpdateSerializer(serializers.ModelSerializer):
    tags = serializers.ListField(child=serializers.CharField(), write_only=True)
    ingredients = RecipeIngredientCreateSerializer(many=True, write_only=True)
    steps = serializers.ListField(child=serializers.CharField())

    class Meta:
        model = Recipe
        fields = ['id','title','description','tags','ingredients','steps','time_minutes']

    def validate_time_minutes(self, value):
        if value < 1 or value > 600:
            raise serializers.ValidationError("time_minutes must be between 1 and 600.")
        return value

    def validate_ingredients(self, value):
        if not value or len(value) == 0:
            raise serializers.ValidationError("At least one ingredient is required.")
        ids = [item['id'] for item in value]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Duplicate ingredients are not allowed.")
        for item in value:
            if Decimal(item['amount']) < Decimal('0.1'):
                raise serializers.ValidationError("Ingredient amount must be >= 0.1")
        return value

    def validate_tags(self, value):
        if not value or len(value) == 0:
            raise serializers.ValidationError("At least one tag is required.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        tags = validated_data.pop('tags')
        ingredients = validated_data.pop('ingredients')
        author = self.context['request'].user
        recipe = Recipe.objects.create(author=author, **validated_data)
        tag_objs = []
        for t in tags:
            obj, _ = Tag.objects.get_or_create(name=t)
            tag_objs.append(obj)
        recipe.tags.set(tag_objs)
        for ing in ingredients:
            ingredient = Ingredient.objects.get(pk=ing['id'])
            RecipeIngredient.objects.create(recipe=recipe, ingredient=ingredient, amount=ing['amount'])
        return recipe

    @transaction.atomic
    def update(self, instance, validated_data):
        tags = validated_data.pop('tags', None)
        ingredients = validated_data.pop('ingredients', None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if tags is not None:
            tag_objs = []
            for t in tags:
                obj, _ = Tag.objects.get_or_create(name=t)
                tag_objs.append(obj)
            instance.tags.set(tag_objs)
        if ingredients is not None:
            instance.recipe_ingredients.all().delete()
            for ing in ingredients:
                ingredient = Ingredient.objects.get(pk=ing['id'])
                RecipeIngredient.objects.create(recipe=instance, ingredient=ingredient, amount=ing['amount'])
        return instance

class CommentSerializer(serializers.ModelSerializer):
    author = serializers.ReadOnlyField(source='author.username')

    class Meta:
        model = Comment
        fields = ['id','recipe','author','text','created_at','updated_at']
        read_only_fields = ['author','created_at','updated_at']

    def validate_text(self, value):
        if not value.strip():
            raise serializers.ValidationError("Comment text cannot be empty.")
        return value

class RatingSerializer(serializers.ModelSerializer):
    user = serializers.ReadOnlyField(source='user.username')

    class Meta:
        model = Rating
        fields = ['id','user','recipe','value']
        read_only_fields = ['user']

    def validate_value(self, v):
        if v < 1 or v > 5:
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return v