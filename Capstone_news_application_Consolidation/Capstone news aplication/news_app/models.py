"""
Models for the news application.

This module defines the core data models for the news application including:
- CustomUser: Extended user model with role-based access
- Publisher: Publishing house with editors and journalists
- Article: News articles with approval workflow
- Newsletter: Curated collections of articles
"""

from django.db import models
from django.contrib.auth.models import AbstractUser, Group
from django.utils import timezone


class CustomUser(AbstractUser):
    """
    Custom user model with role-based access control.

    Roles:
    - Reader: Can view articles and newsletters, subscribe to
      publishers/journalists
    - Editor: Can view, update, and delete articles and newsletters,
      approve articles
    - Journalist: Can create, view, update, and delete articles and
      newsletters
    """

    ROLE_CHOICES = (
        ('reader', 'Reader'),
        ('editor', 'Editor'),
        ('journalist', 'Journalist'),
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='reader',
        help_text=(
            'User role determining access permissions'
        )
    )

    # Reader-specific fields
    subscribed_publishers = models.ManyToManyField(
        'Publisher',
        related_name='subscribed_readers',
        blank=True,
        help_text=(
            'Publishers this reader is subscribed to (Reader role only)'
        )
    )

    subscribed_journalists = models.ManyToManyField(
        'self',
        symmetrical=False,
        related_name='subscribed_by_readers',
        blank=True,
        help_text=(
            'Journalists this reader is subscribed to (Reader role only)'
        )
    )

    # Journalist-specific fields (reverse relations from Article and
    # Newsletter)

    class Meta:
        verbose_name = 'User'
        verbose_name_plural = 'Users'
        ordering = ['username']

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

    def save(self, *args, **kwargs):
        """
        Override save to ensure role-specific fields are properly managed.

        If user is a journalist, clear reader-specific fields.

        IMPORTANT: Many-to-many managers (like subscribed_publishers)
        cannot be touched until the instance has a primary key - doing so
        raises ValueError. So we must call super().save() *first* to
        guarantee a pk exists, and only then touch the M2M fields.
        """
        super().save(*args, **kwargs)

        if self.role == 'journalist':
            # Clear reader-specific subscriptions for journalists.
            self.subscribed_publishers.clear()
            self.subscribed_journalists.clear()

        # Assign user to appropriate group based on role
        self.assign_to_group()

    def assign_to_group(self):
        """Assign user to the appropriate group based on their role."""
        # Clear existing groups
        self.groups.clear()

        # Get or create the appropriate group
        group_name = self.get_role_display()
        group, _ = Group.objects.get_or_create(name=group_name)

        # Add user to the group
        self.groups.add(group)


class Publisher(models.Model):
    """
    Publisher model representing a publishing house.

    Publishers can have multiple editors and journalists.
    Articles can be associated with publishers.
    """

    name = models.CharField(
        max_length=200,
        unique=True,
        help_text='Name of the publishing house'
    )

    description = models.TextField(
        help_text='Description of the publisher'
    )

    editors = models.ManyToManyField(
        CustomUser,
        related_name='editing_publishers',
        limit_choices_to={'role': 'editor'},
        help_text='Editors associated with this publisher'
    )

    journalists = models.ManyToManyField(
        CustomUser,
        related_name='journalist_publishers',
        limit_choices_to={'role': 'journalist'},
        help_text='Journalists associated with this publisher'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text='Timestamp when publisher was created'
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        help_text='Timestamp when publisher was last updated'
    )

    class Meta:
        verbose_name = 'Publisher'
        verbose_name_plural = 'Publishers'
        ordering = ['name']

    def __str__(self):
        return self.name


class Article(models.Model):
    """
    Article model representing a news article.

    Articles can be created by journalists either independently or
    associated with a publisher. Articles require editor approval
    before being published.
    """

    title = models.CharField(
        max_length=200,
        help_text='Title of the article'
    )

    content = models.TextField(
        help_text='Content of the article'
    )

    # Author can be either a journalist (independent) or associated
    # with a publisher
    author = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='articles',
        limit_choices_to={'role': 'journalist'},
        help_text='Journalist who wrote the article'
    )

    publisher = models.ForeignKey(
        Publisher,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='articles',
        help_text=(
            'Publisher associated with this article '
            '(optional for independent articles)'
        )
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text='Timestamp when article was created'
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        help_text='Timestamp when article was last updated'
    )

    approved = models.BooleanField(
        default=False,
        help_text='Whether the article has been approved by an editor'
    )

    approved_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_articles',
        limit_choices_to={'role': 'editor'},
        help_text='Editor who approved this article'
    )

    approved_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Timestamp when article was approved'
    )

    class Meta:
        verbose_name = 'Article'
        verbose_name_plural = 'Articles'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['approved', '-created_at']),
            models.Index(fields=['author', '-created_at']),
            models.Index(fields=['publisher', '-created_at']),
        ]

    def __str__(self):
        publisher_info = (
            f" ({self.publisher.name})" if self.publisher else " (Independent)"
        )
        status = "✓ Approved" if self.approved else "⏳ Pending"
        return (
            f"{self.title} by {self.author.username}"
            f"{publisher_info} - {status}"
        )

    def approve(self, editor):
        """
        Approve the article.

        Args:
            editor: The CustomUser (editor) approving the article
        """
        self.approved = True
        self.approved_by = editor
        self.approved_at = timezone.now()
        self.save()


class Newsletter(models.Model):
    """
    Newsletter model representing a curated collection of articles.

    Newsletters are created by journalists and can include multiple articles.
    They can be viewed by readers and edited by journalists and editors.
    """

    title = models.CharField(
        max_length=200,
        help_text='Title of the newsletter'
    )

    description = models.TextField(
        help_text='Description of the newsletter content'
    )

    author = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='newsletters',
        limit_choices_to={'role': 'journalist'},
        help_text='Journalist who created the newsletter'
    )

    articles = models.ManyToManyField(
        Article,
        related_name='newsletters',
        help_text='Articles included in this newsletter'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text='Timestamp when newsletter was created'
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        help_text='Timestamp when newsletter was last updated'
    )

    class Meta:
        verbose_name = 'Newsletter'
        verbose_name_plural = 'Newsletters'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} by {self.author.username}"
