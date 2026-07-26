"""
URL configuration for the news application.

This module defines URL patterns for both web interface and REST API endpoints.
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework.authtoken.views import obtain_auth_token

from . import views


# Create a router for the REST API
router = DefaultRouter()

# Register ViewSets with the router
router.register(r'articles', views.ArticleViewSet, basename='article')
router.register(r'publishers', views.PublisherViewSet, basename='publisher')
router.register(r'newsletters', views.NewsletterViewSet, basename='newsletter')
router.register(r'users', views.UserViewSet, basename='user')

# URL patterns for the application
urlpatterns = [
    # Web interface URLs
    path('', views.home_view, name='home'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path(
        'articles/',
        views.ArticleListView.as_view(),
        name='article_list'
    ),
    path(
        'articles/<int:pk>/',
        views.ArticleDetailView.as_view(),
        name='article_detail'
    ),
    path(
        'articles/create/',
        views.ArticleCreateView.as_view(),
        name='article_create'
    ),
    path(
        'articles/<int:pk>/update/',
        views.ArticleUpdateView.as_view(),
        name='article_update'
    ),
    path(
        'articles/<int:pk>/delete/',
        views.ArticleDeleteView.as_view(),
        name='article_delete'
    ),
    path(
        'articles/<int:pk>/approve/',
        views.approve_article_view,
        name='article_approve'
    ),
    
    # Newsletter URLs
    path(
        'newsletters/',
        views.NewsletterListView.as_view(),
        name='newsletter_list'
    ),
    path(
        'newsletters/<int:pk>/',
        views.NewsletterDetailView.as_view(),
        name='newsletter_detail'
    ),
    path(
        'newsletters/create/',
        views.NewsletterCreateView.as_view(),
        name='newsletter_create'
    ),
    path(
        'newsletters/<int:pk>/update/',
        views.NewsletterUpdateView.as_view(),
        name='newsletter_update'
    ),
    path(
        'newsletters/<int:pk>/delete/',
        views.NewsletterDeleteView.as_view(),
        name='newsletter_delete'
    ),
    
    # Publisher management URLs (web interface)
    path(
        'publishers/',
        views.PublisherListView.as_view(),
        name='publisher_list'
    ),
    path(
        'publishers/<int:pk>/',
        views.PublisherDetailView.as_view(),
        name='publisher_detail'
    ),
    path(
        'publishers/create/',
        views.PublisherCreateView.as_view(),
        name='publisher_create'
    ),
    path(
        'publishers/<int:pk>/update/',
        views.PublisherUpdateView.as_view(),
        name='publisher_update'
    ),
    path(
        'publishers/<int:pk>/delete/',
        views.PublisherDeleteView.as_view(),
        name='publisher_delete'
    ),
    path(
        'publishers/<int:pk>/subscribe/',
        views.toggle_publisher_subscription_view,
        name='toggle_publisher_subscription'
    ),
    
    # Journalist subscription URL
    path(
        'journalists/<int:pk>/subscribe/',
        views.toggle_journalist_subscription_view,
        name='toggle_journalist_subscription'
    ),
    
    # REST API URLs
    path('api/', include(router.urls)),
    
    # Custom API endpoints
    path(
        'api/articles/<int:pk>/approve/',
        views.approve_article_api,
        name='api_article_approve'
    ),
    path(
        'api/approved/',
        views.approved_webhook,
        name='api_approved_webhook'
    ),
    
    # Authentication endpoints
    path(
        'api/token/',
        views.ObtainAuthTokenView.as_view(),
        name='api_token_auth'
    ),
    path('api/login/', obtain_auth_token, name='api_login'),
]