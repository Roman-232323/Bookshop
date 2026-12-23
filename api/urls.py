from django.urls import include, path
from rest_framework.routers import SimpleRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views

router = SimpleRouter()
router.register("catalog/products", views.Products, basename="product")
router.register("manager/books", views.ManagerBooks, basename="manage-book")
router.register("orders", views.Orders, basename="order")
router.register("manager/orders", views.ManagerOrders, basename="manage-order")

urlpatterns = [
    path("auth/register/", views.Register.as_view()),
    path("auth/token/", TokenObtainPairView.as_view()),
    path("auth/token/refresh/", TokenRefreshView.as_view()),
    path("auth/me/", views.Profile.as_view()),
    path("catalog/references/", views.References.as_view()),
    path("catalog/genres/", views.References.as_view(section="genres")),
    path("catalog/authors/", views.References.as_view(section="authors")),
    path("manager/reports/", views.Report.as_view()),
    path("manager/reports/csv/", views.Report.as_view(csv=True)),
    path("", include(router.urls)),
]
