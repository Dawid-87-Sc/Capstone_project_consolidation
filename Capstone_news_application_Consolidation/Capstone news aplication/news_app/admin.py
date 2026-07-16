"""
Admin configuration for the news application.

This module configures the Django admin interface for managing
users, articles, publishers, and newsletters.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser, Publisher, Article, Newsletter


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """
    Admin interface for CustomUser model.
    
    Extends Django's UserAdmin to include custom fields.
    """
    
    # Fields to display in the user list
    list_display = [
        'username', 'email', 'first_name', 'last_name',
        'role', 'is_active', 'date_joined'
    ]
    
    # Fields that can be filtered
    list_filter = ['role', 'is_active', 'is_staff', 'date_joined']
    
    # Fields that can be searched
    search_fields = ['username', 'email', 'first_name', 'last_name']
    
    # Fields to display in the detail view
    fieldsets = UserAdmin.fieldsets + (
        ('Role Information', {
            'fields': ('role',),
        }),
        ('Subscriptions (Reader)', {
            'fields': ('subscribed_publishers', 'subscribed_journalists'),
            'classes': ('collapse',),
        }),
    )
    
    # Fields to display in the add user form
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Role Information', {
            'fields': ('role',),
        }),
    )
    
    # Filter horizontal fields for many-to-many relationships
    filter_horizontal = ['subscribed_publishers', 'subscribed_journalists']


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    """
    Admin interface for Publisher model.
    """
    
    list_display = ['name', 'article_count', 'subscriber_count', 'created_at']
    list_filter = ['created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'description'),
        }),
        ('Personnel', {
            'fields': ('editors', 'journalists'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )
    
    filter_horizontal = ['editors', 'journalists']
    
    def article_count(self, obj):
        """Display the number of articles from this publisher."""
        return obj.articles.count()
    
    article_count.short_description = 'Articles'
    
    def subscriber_count(self, obj):
        """Display the number of readers subscribed to this publisher."""
        return obj.subscribed_readers.count()
    
    subscriber_count.short_description = 'Subscribers'


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    """
    Admin interface for Article model.
    """
    
    list_display = [
        'title', 'author', 'publisher', 'approved',
        'approved_by', 'created_at'
    ]
    list_filter = [
        'approved', 'created_at', 'approved_at',
        'author__role', 'publisher'
    ]
    search_fields = ['title', 'content', 'author__username']
    readonly_fields = ['created_at', 'updated_at', 'approved_at']
    
    fieldsets = (
        ('Article Information', {
            'fields': ('title', 'content', 'author', 'publisher'),
        }),
        ('Approval Status', {
            'fields': ('approved', 'approved_by', 'approved_at'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )
    
    # Enable filtering by publisher
    list_select_related = ['author', 'publisher', 'approved_by']
    
    # Actions
    actions = ['approve_articles', 'unapprove_articles']
    
    def approve_articles(self, request, queryset):
        """
        Bulk approve selected articles.

        Goes through Article.approve() rather than queryset.update() so
        that approved_by/approved_at get set correctly and the approval
        signal (notifications + webhook) actually fires for each article -
        QuerySet.update() bypasses save() entirely and would silently
        skip both.
        """
        count = 0
        for article in queryset.filter(approved=False):
            article.approve(request.user)
            count += 1
        self.message_user(
            request,
            f'{count} article(s) were successfully approved.'
        )
    approve_articles.short_description = "Approve selected articles"

    def unapprove_articles(self, request, queryset):
        """Bulk unapprove selected articles."""
        updated = queryset.update(
            approved=False, approved_by=None, approved_at=None
        )
        self.message_user(
            request,
            f'{updated} article(s) were successfully unapproved.'
        )
    unapprove_articles.short_description = "Unapprove selected articles"


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    """
    Admin interface for Newsletter model.
    """
    
    list_display = [
        'title', 'author', 'article_count', 'created_at'
    ]
    list_filter = ['created_at', 'author__role']
    search_fields = ['title', 'description', 'author__username']
    readonly_fields = ['created_at', 'updated_at']
    filter_horizontal = ['articles']
    
    fieldsets = (
        ('Newsletter Information', {
            'fields': ('title', 'description', 'author'),
        }),
        ('Articles', {
            'fields': ('articles',),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )
    
    def article_count(self, obj):
        """Display the number of articles in the newsletter."""
        return obj.articles.count()
    article_count.short_description = 'Articles'