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


from .models import PublicationValidationProfile, CommercialEvidence, CommercialReview, CatalogTask, CatalogQueue
from django.db import transaction
from django.utils import timezone
from django.forms.models import model_to_dict
from uuid import uuid4


@admin.register(PublicationValidationProfile)
class PublicationValidationProfileAdmin(admin.ModelAdmin):
    list_display = ('code','version','approved','approved_by','approved_at')
    readonly_fields = ('approved','approved_by','approved_at')
    actions = ('approve_policy','revoke_policy')

    def has_module_permission(self,request):
        return request.user.is_superuser

    def has_change_permission(self,request,obj=None):
        return request.user.is_superuser

    def has_add_permission(self,request):
        return request.user.is_superuser

    def has_delete_permission(self,request,obj=None):
        return False

    def receipt(self,request,obj,operation,before):
        from .catalog_api import plain
        CatalogOperation.objects.create(user=request.user,key='policy:'+uuid4().hex,operation=operation,
            fingerprint=uuid4().hex,resource=f'politica:{obj.pk}',agent='django-admin',
            correlation_id=uuid4().hex,before=plain(before),after=plain(model_to_dict(obj)),
            response={'id':obj.pk,'approved':obj.approved})

    @admin.action(description='Aprovar explicitamente a política de publicação selecionada')
    def approve_policy(self,request,queryset):
        if not request.user.is_superuser: return
        with transaction.atomic():
            from .catalog_queue import lock_catalog
            lock_catalog()
            for obj in queryset.select_for_update():
                before=model_to_dict(obj);obj.approved=True;obj.approved_by=request.user;obj.approved_at=timezone.now()
                obj.full_clean();obj.save();self.receipt(request,obj,'aprovar_politica',before)

    @admin.action(description='Revogar aprovação da política selecionada')
    def revoke_policy(self,request,queryset):
        if not request.user.is_superuser: return
        with transaction.atomic():
            from .catalog_queue import lock_catalog
            lock_catalog()
            for obj in queryset.select_for_update():
                before=model_to_dict(obj);obj.approved=False;obj.save();self.receipt(request,obj,'revogar_politica',before)

    def save_model(self,request,obj,form,change):
        with transaction.atomic():
            from .catalog_queue import lock_catalog
            lock_catalog()
            before=model_to_dict(type(obj).objects.get(pk=obj.pk)) if change else {}
            obj.full_clean();super().save_model(request,obj,form,change)
            self.receipt(request,obj,'propor_politica',before)


class CatalogReadOnlyAdmin(admin.ModelAdmin):
    def get_readonly_fields(self,request,obj=None):
        return tuple(f.name for f in self.model._meta.fields)

    def has_add_permission(self,request): return False
    def has_change_permission(self,request,obj=None): return False
    def has_delete_permission(self,request,obj=None): return False


for model in (CommercialEvidence,CommercialReview,CatalogTask,CatalogQueue):
    admin.site.register(model,CatalogReadOnlyAdmin)
