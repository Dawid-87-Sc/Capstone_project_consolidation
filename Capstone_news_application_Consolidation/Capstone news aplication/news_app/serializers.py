"""
Serializers for the news application REST API.

This module provides serializers for converting model instances to/from
JSON format for the REST API endpoints.
"""

from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import Article, Publisher, Newsletter

# Get the custom user model
User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """
    Serializer for the CustomUser model.
    
    Provides serialization for user data including role-specific fields.
    """
    
    # Display role as readable string
    role_display = serializers.CharField(source='get_role_display', read_only=True)
    
    # Related fields
    subscribed_publishers_names = (
        serializers.SerializerMethodField()
    )
    subscribed_journalists_names = (
        serializers.SerializerMethodField()
    )
    
    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'role',
            'role_display',
            'subscribed_publishers',
            'subscribed_journalists',
            'subscribed_publishers_names',
            'subscribed_journalists_names',
            'date_joined',
            'is_active',
        ]
        read_only_fields = ['id', 'date_joined', 'is_active']
        extra_kwargs = {
            'password': {'write_only': True},
        }
    
    def get_subscribed_publishers_names(self, obj):
        """Get list of publisher names the user is subscribed to."""
        if obj.role == 'reader':
            return [pub.name for pub in obj.subscribed_publishers.all()]
        return []
    
    def get_subscribed_journalists_names(self, obj):
        """Get list of journalist usernames the user is subscribed to."""
        if obj.role == 'reader':
            return [journ.username for journ in obj.subscribed_journalists.all()]
        return []
    
    def validate_role(self, value):
        """Validate that role is one of the allowed choices."""
        valid_roles = [choice[0] for choice in User.ROLE_CHOICES]
        if value not in valid_roles:
            raise serializers.ValidationError(
                f"Invalid role. Must be one of: "
                f"{', '.join(valid_roles)}"
            )
        return value


class PublisherSerializer(serializers.ModelSerializer):
    """
    Serializer for the Publisher model.
    
    Provides serialization for publisher data including related editors
    and journalists.
    """
    
    # Display related user information
    editors_info = UserSerializer(
        source='editors',
        many=True,
        read_only=True
    )
    journalists_info = UserSerializer(
        source='journalists',
        many=True,
        read_only=True
    )
    
    # Article count
    article_count = serializers.SerializerMethodField()
    subscriber_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Publisher
        fields = [
            'id',
            'name',
            'description',
            'editors',
            'journalists',
            'editors_info',
            'journalists_info',
            'article_count',
            'subscriber_count',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_article_count(self, obj):
        """Get the number of articles published by this publisher."""
        return obj.articles.count()
    
    def get_subscriber_count(self, obj):
        """Get the number of readers subscribed to this publisher."""
        return obj.subscribed_readers.count()


class ArticleSerializer(serializers.ModelSerializer):
    """
    Serializer for the Article model.
    
    Provides serialization for article data including author and publisher
    information.
    """
    
    # Display related information
    author_name = serializers.CharField(source='author.username', read_only=True)
    author_role = serializers.CharField(source='author.role', read_only=True)
    publisher_name = serializers.CharField(
        source='publisher.name',
        read_only=True
    )
    approved_by_name = serializers.CharField(
        source='approved_by.username',
        read_only=True
    )
    
    # Related counts
    newsletter_count = (
        serializers.SerializerMethodField()
    )
    
    class Meta:
        model = Article
        fields = [
            'id',
            'title',
            'content',
            'author',
            'author_name',
            'author_role',
            'publisher',
            'publisher_name',
            'approved',
            'approved_by',
            'approved_by_name',
            'approved_at',
            'created_at',
            'updated_at',
            'newsletter_count',
        ]
        read_only_fields = [
            'id',
            'created_at',
            'updated_at',
            'approved_at',
            'author_name',
            'author_role',
            'publisher_name',
            'approved_by_name',
            'newsletter_count',
        ]
    
    def get_newsletter_count(self, obj):
        """Get the number of newsletters this article is in."""
        return obj.newsletters.count()
    
    def validate(self, attrs):
        """
        Validate article data.
        
        Ensures that the author is a journalist and that the article
        has appropriate publisher association.
        """
        # Get the author from the request context
        request = self.context.get('request')
        if request and request.method in ['POST', 'PUT', 'PATCH']:
            # For creation/update, validate author is a journalist
            author = attrs.get('author')
            if author and author.role != 'journalist':
                raise serializers.ValidationError(
                    "Article author must be a "
                    "journalist."
                )
        
        return attrs
    
    def create(self, validated_data):
        """
        Create a new article.
        
        Sets the author to the current user if not provided.
        """
        request = self.context.get('request')
        if request and not validated_data.get('author'):
            validated_data['author'] = request.user
        
        return super().create(validated_data)


class NewsletterSerializer(serializers.ModelSerializer):
    """
    Serializer for the Newsletter model.
    
    Provides serialization for newsletter data including articles
    and author information.
    """
    
    # Display related information
    author_name = serializers.CharField(source='author.username', read_only=True)
    author_role = serializers.CharField(source='author.role', read_only=True)
    
    # Article details
    articles_detail = ArticleSerializer(
        source='articles',
        many=True,
        read_only=True
    )
    
    # Article count
    article_count = (
        serializers.SerializerMethodField()
    )
    
    class Meta:
        model = Newsletter
        fields = [
            'id',
            'title',
            'description',
            'author',
            'author_name',
            'author_role',
            'articles',
            'articles_detail',
            'article_count',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'created_at',
            'updated_at',
            'author_name',
            'author_role',
            'articles_detail',
            'article_count',
        ]
    
    def get_article_count(self, obj):
        """Get the number of articles in this newsletter."""
        return obj.articles.count()
    
    def validate(self, attrs):
        """
        Validate newsletter data.
        
        Ensures that the author is a journalist.
        """
        request = self.context.get('request')
        if request and request.method in ['POST', 'PUT', 'PATCH']:
            author = attrs.get('author')
            if author and author.role != 'journalist':
                raise serializers.ValidationError(
                    "Newsletter author must be a "
                    "journalist."
                )
        
        return attrs
    
    def create(self, validated_data):
        """
        Create a new newsletter.
        
        Sets the author to the current user if not provided.
        """
        request = self.context.get('request')
        if request and not validated_data.get('author'):
            validated_data['author'] = request.user
        
        return super().create(validated_data)


class ArticleApprovalSerializer(serializers.ModelSerializer):
    """
    Serializer for article approval operations.
    
    Used specifically for the approval workflow by editors.
    """
    
    class Meta:
        model = Article
        fields = ['id', 'approved', 'approved_by', 'approved_at']
        read_only_fields = ['id', 'approved_by', 'approved_at']
    
    def update(self, instance, validated_data):
        """
        Update article approval status.
        
        Sets the approved_by field to the current user (editor)
        and approved_at to the current timestamp.
        """
        request = self.context.get('request')
        
        if validated_data.get('approved'):
            instance.approved = True
            instance.approved_by = request.user
            instance.approved_at = timezone.now()
        else:
            instance.approved = False
            instance.approved_by = None
            instance.approved_at = None
        
        instance.save()
        return instance