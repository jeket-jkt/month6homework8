from django.contrib import admin
from .models import Tag, Ingredient, Recipe, RecipeIngredient, Favorite, Comment, Rating

class RecipeIngredientInline(admin.TabularInline):
    model = RecipeIngredient
    extra = 1

@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    inlines = [RecipeIngredientInline]
    list_display = ('id','title','author','time_minutes','created_at')
    list_filter = ('tags',)

admin.site.register(Tag)
admin.site.register(Ingredient)
admin.site.register(Favorite)
admin.site.register(Comment)
admin.site.register(Rating)