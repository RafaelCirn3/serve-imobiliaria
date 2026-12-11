from django.contrib import admin

from .models import Property, PropertyImage, PublicationContent, CatalogOperation


@admin.register(CatalogOperation)
class CatalogOperationAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'user', 'operation', 'property_id', 'key')
    list_filter = ('operation', 'user')
    readonly_fields = tuple(field.name for field in CatalogOperation._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PublicationContent)
class PublicationContentAdmin(admin.ModelAdmin):
    list_display = ('grupo_publicacao', 'descricao_aprovada', 'unidades_disponiveis', 'estoque_valido_ate')
    search_fields = ('grupo_publicacao', 'descricao')
    readonly_fields = ('atualizado_em',)


class PropertyImageInline(admin.TabularInline):
    model = PropertyImage
    extra = 1


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ("titulo", "tipo", "finalidade", "status", "cidade", "bairro", "valor", "destaque")
    list_filter = ("status", "tipo", "finalidade", "destaque", "cidade")
    search_fields = ("titulo", "descricao", "cidade", "bairro")
    prepopulated_fields = {"slug": ("titulo",)}
    inlines = [PropertyImageInline]


@admin.register(PropertyImage)
class PropertyImageAdmin(admin.ModelAdmin):
    list_display = ("imovel", "legenda", "ordem", "imagem_capa")
    list_filter = ("imagem_capa",)
