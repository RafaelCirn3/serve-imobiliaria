from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from apps.banners.customization import PublicSiteContent, AdminCustomization, AdminCustomizationUpload
from apps.common.media import uploaded_picture
from apps.accounts.views import LogoutView, ServeTokenObtainPairView
from apps.banners.views import AdminBannerViewSet, PublicBannerViewSet, HomeContentView, AdminHomeContentView, PublicPropertyCarouselViewSet, AdminPropertyCarouselViewSet, PublicSectionImageViewSet, AdminSectionImageViewSet
from apps.leads.views import AdminLeadViewSet, PublicLeadViewSet
from apps.locations.views import AdminRegionViewSet, PublicRegionViewSet
from apps.locations.views import LocationViewSet
from apps.properties.views import AdminPropertyViewSet, PublicPropertyViewSet
from apps.robot.api import MGAImportViewSet, MGAUnitViewSet
from apps.robot.external_api import RobotImportViewSet, RobotUnitViewSet
from apps.robot.mcp_proxy import RemoteMCPView
from apps.properties.catalog_api import CatalogViewSet

router = DefaultRouter()
router.register('admin/robot/imoveis', CatalogViewSet, basename='robot-imoveis')
router.register("admin/robot/mga/extracoes", MGAImportViewSet, basename="robot-mga-extracoes")
router.register("admin/robot/mga/unidades", MGAUnitViewSet, basename="robot-mga-unidades")
router.register("admin/robot/extracoes", RobotImportViewSet, basename="robot-extracoes")
router.register("admin/robot/unidades", RobotUnitViewSet, basename="robot-unidades")
router.register("localizacao", LocationViewSet, basename="localizacao")
router.register("imoveis", PublicPropertyViewSet, basename="public-imoveis")
router.register("leads", PublicLeadViewSet, basename="public-leads")
router.register("regioes", PublicRegionViewSet, basename="public-regioes")
router.register("carrosseis", PublicPropertyCarouselViewSet, basename="public-carrosseis")
router.register("admin/carrosseis", AdminPropertyCarouselViewSet, basename="admin-carrosseis")
router.register("section-images", PublicSectionImageViewSet, basename="public-section-images")
router.register("admin/section-images", AdminSectionImageViewSet, basename="admin-section-images")
router.register("banners", PublicBannerViewSet, basename="public-banners")
router.register("admin/imoveis", AdminPropertyViewSet, basename="admin-imoveis")
router.register("admin/leads", AdminLeadViewSet, basename="admin-leads")
router.register("admin/regioes", AdminRegionViewSet, basename="admin-regioes")
router.register("admin/banners", AdminBannerViewSet, basename="admin-banners")

urlpatterns = [
    path('api/admin/robot/mcp/',RemoteMCPView.as_view(),name='robot-mcp'),
    path("api/site-content/", PublicSiteContent.as_view()),
    path("api/admin/customizacao/", AdminCustomization.as_view()),
    path("api/admin/customizacao/imagens/", AdminCustomizationUpload.as_view()),
    path("admin/", admin.site.urls),
    path("api/auth/login/", ServeTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/auth/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/auth/logout/", LogoutView.as_view(), name="token_logout"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/home-content/", HomeContentView.as_view()),
    path("api/admin/home-content/", AdminHomeContentView.as_view()),
    path("api/", include(router.urls)),
]

urlpatterns += [path("media/<path:path>", uploaded_picture, name="uploaded-picture")]
