"""
Views for the news application.

This module provides views for both the web interface and REST API:
- Web views for article viewing, approval, and management
- API views for RESTful endpoints
"""

import logging

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import (
    LoginRequiredMixin, UserPassesTestMixin
)
from django.views.generic import (
    ListView, DetailView, CreateView, UpdateView, DeleteView
)
from django.contrib import messages
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator

from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.exceptions import PermissionDenied

from .models import Article, Publisher, Newsletter, CustomUser
from .serializers import (
    ArticleSerializer, PublisherSerializer, NewsletterSerializer,
    UserSerializer
)
from .forms import RegistrationForm
from .permissions import (
    IsJournalist, IsEditorOrJournalist, IsOwnerJournalistOrEditor
)

logger = logging.getLogger(__name__)


# ============================================================================
# Web Interface Views
# ============================================================================

# accounts/views.py


def register(request):
    """Handle user registration with role selection."""
    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)  # optional auto-login
            return redirect("home")  # adjust to your desired redirect
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})


def register_view(request):
    """
    Public self-registration view.

    Only Readers can sign up via this form. Editor and Journalist accounts
    must be created by staff via Django admin.
    """
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                f'Welcome, {user.username}! Your Reader account '
                f'has been created.'
            )
            return redirect('home')
    else:
        form = RegistrationForm()

    return render(
        request, 'news_app/register.html',
        {'form': form, 'page_title': 'Sign Up'}
    )


def login_view(request):
    """Web (session-based) login view."""
    if request.user.is_authenticated:
        return redirect('home')

    from django.contrib.auth import authenticate

    error = None
    if request.method == 'POST':
        username = request.POST.get('username', '')
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            next_url = request.POST.get('next') or 'home'
            return redirect(next_url)
        error = 'Invalid username or password.'

    return render(
        request, 'news_app/login.html',
        {'error': error, 'page_title': 'Log In'}
    )


@login_required
def logout_view(request):
    """Log the current user out (accepts GET for simplicity in nav link)."""
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('home')


def home_view(request):
    """
    Home page view.

    Displays approved articles to all users.
    """
    # Get approved articles, ordered by creation date
    articles = Article.objects.filter(
        approved=True
    ).order_by('-created_at')[:10]

    # Get recent newsletters
    newsletters = Newsletter.objects.all().order_by('-created_at')[:5]

    context = {
        'articles': articles,
        'newsletters': newsletters,
        'page_title': 'News Home',
    }

    return render(request, 'news_app/home.html', context)


class ArticleListView(ListView):
    """
    List view for articles.

    Shows approved articles to all users.
    """
    model = Article
    template_name = 'news_app/article_list.html'
    context_object_name = 'articles'
    paginate_by = 20

    def get_queryset(self):
        """
        Get the list of articles.

        Returns approved articles for regular users.
        Editors and journalists can see all articles.
        """
        queryset = Article.objects.all().order_by('-created_at')

        # Filter by approval status based on user role
        if self.request.user.is_authenticated:
            if self.request.user.role in ['editor', 'journalist']:
                # Editors and journalists can see all articles
                return queryset
            else:
                # Readers can only see approved articles
                return queryset.filter(approved=True)
        else:
            # Anonymous users can only see approved articles
            return queryset.filter(approved=True)

    def get_context_data(self, **kwargs):
        """Add additional context data."""
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Articles'
        return context


class ArticleDetailView(DetailView):
    """
    Detail view for a single article.

    Shows article details to authorized users.
    """
    model = Article
    template_name = 'news_app/article_detail.html'
    context_object_name = 'article'

    def get_queryset(self):
        """Filter articles based on user role."""
        queryset = Article.objects.all()

        if self.request.user.is_authenticated:
            if self.request.user.role in ['editor', 'journalist']:
                return queryset
            else:
                return queryset.filter(approved=True)
        else:
            return queryset.filter(approved=True)

    def get_context_data(self, **kwargs):
        """Add additional context data."""
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title
        return context


class ArticleCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    """
    Create view for articles.

    Only journalists can create articles. UserPassesTestMixin is what
    actually enforces test_func() below - without it, test_func is just
    a dead method and any logged-in user could create articles.
    """
    model = Article
    template_name = 'news_app/article_form.html'
    fields = ['title', 'content', 'publisher']
    success_url = reverse_lazy('article_list')

    def test_func(self):
        """Only allow journalists to create articles."""
        return self.request.user.role == 'journalist'

    def form_valid(self, form):
        """Set the author to the current user."""
        form.instance.author = self.request.user
        messages.success(self.request, 'Article created successfully!')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        """Add additional context data."""
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Create Article'
        context['form_action'] = 'Create'
        return context


class ArticleUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    """
    Update view for articles.

    Only the author (journalist) or editors can update articles.
    """
    model = Article
    template_name = 'news_app/article_form.html'
    fields = ['title', 'content', 'publisher']

    def test_func(self):
        """Only allow the author or editors to update."""
        article = self.get_object()
        return (self.request.user.role in ['editor', 'journalist'] and
                (self.request.user == article.author or
                 self.request.user.role == 'editor'))

    def form_valid(self, form):
        """Show success message."""
        messages.success(self.request, 'Article updated successfully!')
        return super().form_valid(form)

    def get_success_url(self):
        """Redirect to article detail page."""
        return reverse_lazy('article_detail', kwargs={'pk': self.object.pk})

    def get_context_data(self, **kwargs):
        """Add additional context data."""
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Edit Article'
        context['form_action'] = 'Update'
        return context


class ArticleDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    """
    Delete view for articles.

    Journalists can delete their own articles. Editors can delete any article.
    """
    model = Article
    template_name = 'news_app/article_confirm_delete.html'
    success_url = reverse_lazy('article_list')

    def test_func(self):
        """Allow journalists and editors to delete articles."""
        article = self.get_object()
        return (self.request.user.role in ['editor', 'journalist'] and
                (self.request.user == article.author or
                 self.request.user.role == 'editor'))

    def delete(self, request, *args, **kwargs):
        """Show success message after deletion."""
        messages.success(self.request, 'Article deleted successfully!')
        return super().delete(request, *args, **kwargs)


@login_required
def approve_article_view(request, pk):
    """
    View for editors to approve articles.

    Args:
        request: HTTP request
        pk: Primary key of the article to approve
    """
    # Check if user is an editor
    if request.user.role != 'editor':
        messages.error(request, 'Only editors can approve articles.')
        return redirect('article_list')

    # Get the article
    article = get_object_or_404(Article, pk=pk)

    # Approve the article
    article.approve(request.user)

    messages.success(
        request,
        f'Article "{article.title}" has been approved successfully!'
    )

    return redirect('article_list')


@login_required
def toggle_publisher_subscription_view(request, pk):
    """
    Toggle subscription to a publisher.

    Only readers can subscribe to publishers.

    Args:
        request: HTTP request
        pk: Primary key of the publisher
    """
    if request.user.role != 'reader':
        messages.error(request, 'Only readers can subscribe to publishers.')
        return redirect('publisher_list')

    publisher = get_object_or_404(Publisher, pk=pk)

    if publisher in request.user.subscribed_publishers.all():
        request.user.subscribed_publishers.remove(publisher)
        messages.success(
            request,
            f'You have unsubscribed from {publisher.name}.'
        )
    else:
        request.user.subscribed_publishers.add(publisher)
        messages.success(
            request,
            f'You have subscribed to {publisher.name}!'
        )

    return redirect('publisher_detail', pk=pk)


@login_required
def toggle_journalist_subscription_view(request, pk):
    """
    Toggle subscription to a journalist.

    Only readers can subscribe to journalists.

    Args:
        request: HTTP request
        pk: Primary key of the journalist user
    """
    if request.user.role != 'reader':
        messages.error(request, 'Only readers can subscribe to journalists.')
        return redirect('article_list')

    journalist = get_object_or_404(CustomUser, pk=pk, role='journalist')

    if journalist in request.user.subscribed_journalists.all():
        request.user.subscribed_journalists.remove(journalist)
        messages.success(
            request,
            f'You have unsubscribed from {journalist.username}.'
        )
    else:
        request.user.subscribed_journalists.add(journalist)
        messages.success(
            request,
            f'You have subscribed to {journalist.username}!'
        )

    return redirect('article_list')


@method_decorator(login_required, name='dispatch')
class NewsletterListView(ListView):
    """
    List view for newsletters.
    """
    model = Newsletter
    template_name = 'news_app/newsletter_list.html'
    context_object_name = 'newsletters'
    paginate_by = 20

    def get_queryset(self):
        """Get all newsletters ordered by creation date."""
        return Newsletter.objects.all().order_by('-created_at')

    def get_context_data(self, **kwargs):
        """Add additional context data."""
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Newsletters'
        return context


class NewsletterDetailView(DetailView):
    """
    Detail view for a single newsletter.
    """
    model = Newsletter
    template_name = 'news_app/newsletter_detail.html'
    context_object_name = 'newsletter'

    def get_context_data(self, **kwargs):
        """Add additional context data."""
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title
        return context


class NewsletterCreateView(
    LoginRequiredMixin, UserPassesTestMixin, CreateView
):
    """
    Create view for newsletters.

    Only journalists can create newsletters.
    """
    model = Newsletter
    template_name = 'news_app/newsletter_form.html'
    fields = ['title', 'description', 'articles']
    success_url = reverse_lazy('newsletter_list')

    def test_func(self):
        """Only allow journalists to create newsletters."""
        return self.request.user.role == 'journalist'

    def form_valid(self, form):
        """Set the author to the current user."""
        form.instance.author = self.request.user
        messages.success(self.request, 'Newsletter created successfully!')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        """Add additional context data."""
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Create Newsletter'
        context['form_action'] = 'Create'
        return context


class NewsletterUpdateView(
    LoginRequiredMixin, UserPassesTestMixin, UpdateView
):
    """
    Update view for newsletters.

    Only the author (journalist) or editors can update newsletters.
    """
    model = Newsletter
    template_name = 'news_app/newsletter_form.html'
    fields = ['title', 'description', 'articles']

    def test_func(self):
        """Only allow the author or editors to update."""
        newsletter = self.get_object()
        return (self.request.user.role in ['editor', 'journalist'] and
                (self.request.user == newsletter.author or
                 self.request.user.role == 'editor'))

    def form_valid(self, form):
        """Show success message."""
        messages.success(self.request, 'Newsletter updated successfully!')
        return super().form_valid(form)

    def get_success_url(self):
        """Redirect to newsletter detail page."""
        return reverse_lazy('newsletter_detail', kwargs={'pk': self.object.pk})

    def get_context_data(self, **kwargs):
        """Add additional context data."""
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Edit Newsletter'
        context['form_action'] = 'Update'
        return context


class NewsletterDeleteView(
    LoginRequiredMixin, UserPassesTestMixin, DeleteView
):
    """
    Delete view for newsletters.

    Only journalists (author) and editors can delete newsletters.
    """
    model = Newsletter
    template_name = 'news_app/newsletter_confirm_delete.html'
    success_url = reverse_lazy('newsletter_list')

    def test_func(self):
        """Allow journalists and editors to delete."""
        newsletter = self.get_object()
        return (self.request.user.role in ['editor', 'journalist'] and
                (self.request.user == newsletter.author or
                 self.request.user.role == 'editor'))

    def delete(self, request, *args, **kwargs):
        """Show success message after deletion."""
        messages.success(self.request, 'Newsletter deleted successfully!')
        return super().delete(request, *args, **kwargs)


# ============================================================================
# Publisher Web Views
# ============================================================================


class PublisherListView(LoginRequiredMixin, ListView):
    """
    List view for publishers.

    Shows all publishers that readers can subscribe to.
    """
    model = Publisher
    template_name = 'news_app/publisher_list.html'
    context_object_name = 'publishers'
    paginate_by = 20

    def get_queryset(self):
        """Get all publishers ordered by name."""
        return Publisher.objects.all().order_by('name')

    def get_context_data(self, **kwargs):
        """Add additional context data."""
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Publishers'
        return context


class PublisherDetailView(LoginRequiredMixin, DetailView):
    """
    Detail view for a single publisher.
    """
    model = Publisher
    template_name = 'news_app/publisher_detail.html'
    context_object_name = 'publisher'

    def get_context_data(self, **kwargs):
        """Add articles by this publisher to context."""
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.name
        context['articles'] = Article.objects.filter(
            publisher=self.object, approved=True
        ).order_by('-created_at')[:10]
        return context


class PublisherCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    """
    Create view for publishers.

    Only editors can create publishers.
    """
    model = Publisher
    template_name = 'news_app/publisher_form.html'
    fields = ['name', 'description', 'editors', 'journalists']
    success_url = reverse_lazy('publisher_list')

    def test_func(self):
        """Only allow editors to create publishers."""
        return self.request.user.role == 'editor'

    def form_valid(self, form):
        """Show success message."""
        messages.success(self.request, 'Publisher created successfully!')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        """Add additional context data."""
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Create Publisher'
        context['form_action'] = 'Create'
        return context


class PublisherUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    """
    Update view for publishers.

    Only editors can update publishers.
    """
    model = Publisher
    template_name = 'news_app/publisher_form.html'
    fields = ['name', 'description', 'editors', 'journalists']

    def test_func(self):
        """Only allow editors to update publishers."""
        return self.request.user.role == 'editor'

    def form_valid(self, form):
        """Show success message."""
        messages.success(self.request, 'Publisher updated successfully!')
        return super().form_valid(form)

    def get_success_url(self):
        """Redirect to publisher detail page."""
        return reverse_lazy('publisher_detail', kwargs={'pk': self.object.pk})

    def get_context_data(self, **kwargs):
        """Add additional context data."""
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Edit Publisher'
        context['form_action'] = 'Update'
        return context


class PublisherDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    """
    Delete view for publishers.

    Only editors can delete publishers.
    """
    model = Publisher
    template_name = 'news_app/publisher_confirm_delete.html'
    success_url = reverse_lazy('publisher_list')

    def test_func(self):
        """Only allow editors to delete publishers."""
        return self.request.user.role == 'editor'

    def delete(self, request, *args, **kwargs):
        """Show success message after deletion."""
        messages.success(self.request, 'Publisher deleted successfully!')
        return super().delete(request, *args, **kwargs)


# ============================================================================
# REST API Views
# ============================================================================


class ArticleViewSet(viewsets.ModelViewSet):
    """
    ViewSet for Article model.

    Provides CRUD operations for articles with role-based access control.
    """
    queryset = Article.objects.all()
    serializer_class = ArticleSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """
        Filter articles based on user role.

        Returns:
            QuerySet: Filtered articles based on user role
        """
        user = self.request.user

        # Base queryset
        queryset = Article.objects.all().order_by('-created_at')

        # Editors and journalists can see all articles
        if user.role in ['editor', 'journalist']:
            return queryset

        # Readers can only see approved articles
        if user.role == 'reader':
            return queryset.filter(approved=True)

        # Default: return only approved articles
        return queryset.filter(approved=True)

    def perform_create(self, serializer):
        """
        Create a new article.

        Only journalists can create articles.
        Sets the author to the current user.
        """
        if self.request.user.role != 'journalist':
            raise PermissionDenied(
                "Only journalists can create articles."
            )

        serializer.save(author=self.request.user)

    def get_permissions(self):
        """
        Get permissions based on action.

        Returns:
            list: List of permission classes
        """
        if self.action == 'create':
            # Only journalists can create
            return [IsAuthenticated(), IsJournalist()]
        elif self.action in ['update', 'partial_update', 'destroy']:
            # Editors and journalists can update/delete (object-level
            # check below restricts journalists to their own articles)
            return [
                IsAuthenticated(),
                IsEditorOrJournalist(),
                IsOwnerJournalistOrEditor(),
            ]
        else:
            # Anyone authenticated can view
            return [IsAuthenticated()]

    def check_object_permissions(self, request, obj):
        """
        Check object-level permissions.

        Args:
            request: HTTP request
            obj: Article object
        """
        # Journalists can only modify their own articles
        if request.method in ['PUT', 'PATCH', 'DELETE']:
            if (request.user.role == 'journalist'
                    and obj.author != request.user):
                raise PermissionDenied(
                    "You can only modify your own articles."
                )

        super().check_object_permissions(request, obj)

    @action(detail=False, methods=['get'])
    def subscribed(self, request):
        """
        Get articles from subscribed publishers and journalists.

        Returns:
            Response: List of subscribed articles
        """
        user = request.user

        if user.role != 'reader':
            raise PermissionDenied(
                "Only readers can view subscribed articles."
            )

        # Get articles from subscribed publishers
        publisher_articles = Article.objects.filter(
            publisher__in=user.subscribed_publishers.all(),
            approved=True
        )

        # Get articles from subscribed journalists
        journalist_articles = Article.objects.filter(
            author__in=user.subscribed_journalists.all(),
            approved=True
        )

        # Combine and serialize
        articles = (publisher_articles |
                    journalist_articles).distinct().order_by('-created_at')

        serializer = self.get_serializer(articles, many=True)
        return Response(serializer.data)


class PublisherViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for Publisher model.

    Provides read-only access to publishers.
    """
    queryset = Publisher.objects.all()
    serializer_class = PublisherSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Get all publishers."""
        return Publisher.objects.all().order_by('name')


class NewsletterViewSet(viewsets.ModelViewSet):
    """
    ViewSet for Newsletter model.

    Provides CRUD operations for newsletters with role-based access control.
    """
    queryset = Newsletter.objects.all()
    serializer_class = NewsletterSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """
        Filter newsletters based on user role.

        Returns:
            QuerySet: Filtered newsletters
        """
        user = self.request.user

        # Editors and journalists can see all newsletters
        if user.role in ['editor', 'journalist']:
            return Newsletter.objects.all().order_by('-created_at')

        # Readers can see all newsletters (they're curated content)
        return Newsletter.objects.all().order_by('-created_at')

    def perform_create(self, serializer):
        """
        Create a new newsletter.

        Only journalists can create newsletters.
        """
        if self.request.user.role != 'journalist':
            raise PermissionDenied(
                "Only journalists can create newsletters."
            )

        serializer.save(author=self.request.user)

    def get_permissions(self):
        """
        Get permissions based on action.

        Returns:
            list: List of permission classes
        """
        if self.action == 'create':
            # Newsletters "created by journalists" per spec
            return [IsAuthenticated(), IsJournalist()]
        elif self.action in ['update', 'partial_update', 'destroy']:
            # "edited ... by journalists and editors" per spec
            return [IsAuthenticated(), IsEditorOrJournalist()]
        else:
            return [IsAuthenticated()]


class UserViewSet(viewsets.ModelViewSet):
    """
    ViewSet for CustomUser model.

    Provides limited access to user information.
    """
    queryset = CustomUser.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """
        Filter users based on role.

        Returns:
            QuerySet: Filtered users
        """
        user = self.request.user

        # Editors and journalists can see all users
        if user.role in ['editor', 'journalist']:
            return CustomUser.objects.all().order_by('username')

        # Readers can only see journalists (who they might subscribe to).
        return CustomUser.objects.filter(
            role='journalist'
        ).order_by('username')


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def approve_article_api(request, pk):
    """
    API endpoint for approving articles.

    Only editors can approve articles.

    Args:
        request: HTTP request
        pk: Primary key of the article to approve

    Returns:
        Response: API response with updated article data
    """
    # Check if user is an editor
    if request.user.role != 'editor':
        return Response(
            {'error': 'Only editors can approve articles.'},
            status=status.HTTP_403_FORBIDDEN
        )

    # Get the article
    try:
        article = Article.objects.get(pk=pk)
    except Article.DoesNotExist:
        return Response(
            {'error': 'Article not found.'},
            status=status.HTTP_404_NOT_FOUND
        )

    # Approve the article
    article.approve(request.user)

    # Serialize and return the updated article
    serializer = ArticleSerializer(article)

    return Response({
        'message': f'Article approved successfully! "{article.title}"',
        'article': serializer.data
    }, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([])
def approved_webhook(request):
    """
    Webhook endpoint for logging approved articles.

    This endpoint receives POST requests from the signal handler when
    articles are approved. It is not tied to a logged-in user (the
    signal handler calls it from server-side code, not a browser), so
    instead of user auth it requires a shared secret header that only
    our own server knows, preventing it from being spammed publicly.

    Returns:
        Response: API response confirming receipt
    """
    from django.conf import settings

    provided_secret = request.headers.get('X-Internal-Secret', '')
    expected_secret = getattr(settings, 'INTERNAL_API_SECRET', '')

    if not expected_secret or provided_secret != expected_secret:
        return Response(
            {'error': 'Invalid or missing internal secret.'},
            status=status.HTTP_403_FORBIDDEN
        )

    data = request.data

    logger.info("Approved article webhook received: %s", data)

    return Response({
        'message': 'Approved article logged successfully.',
        'data': data
    }, status=status.HTTP_201_CREATED)


class ObtainAuthTokenView(ObtainAuthToken):
    """
    Custom token authentication view.

    Extends DRF's ObtainAuthToken to provide additional user information.
    """

    def post(self, request, *args, **kwargs):
        """
        Get or create authentication token.

        Returns:
            Response: Token and user information
        """
        response = super().post(request, *args, **kwargs)
        token = Token.objects.get(key=response.data['token'])
        user = token.user

        return Response({
            'token': token.key,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': user.role,
                'role_display': user.get_role_display(),
            }
        })
