"""
Comprehensive unit tests for the news application.

This module contains automated tests for:
- REST API endpoints
- Authentication and authorization
- Role-based access control
- Article approval workflow
- Newsletter functionality
- Signal handlers (with mocking)
"""

from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase, APIClient, force_authenticate
from rest_framework.authtoken.models import Token
from rest_framework import status

from .models import Article, Publisher, Newsletter

# Get the custom user model
User = get_user_model()


# ============================================================================
# Model Tests
# ============================================================================


class CustomUserModelTests(TestCase):
    """Tests for the CustomUser model."""
    
    def setUp(self):
        """Set up test data."""
        self.reader = User.objects.create_user(
            username='reader1',
            email='reader1@example.com',
            password='testpass123',
            role='reader'
        )
        self.editor = User.objects.create_user(
            username='editor1',
            email='editor1@example.com',
            password='testpass123',
            role='editor'
        )
        self.journalist = User.objects.create_user(
            username='journalist1',
            email='journalist1@example.com',
            password='testpass123',
            role='journalist'
        )
    
    def test_user_creation(self):
        """Test user creation with different roles."""
        self.assertEqual(self.reader.role, 'reader')
        self.assertEqual(self.editor.role, 'editor')
        self.assertEqual(self.journalist.role, 'journalist')
    
    def test_user_string_representation(self):
        """Test user string representation."""
        self.assertEqual(
            str(self.reader),
            'reader1 (Reader)'
        )
    
    def test_user_group_assignment(self):
        """Test that users are assigned to correct groups."""
        # Reader should be in Reader group
        self.assertTrue(
            self.reader.groups.filter(name='Reader').exists()
        )
        # Editor should be in Editor group
        self.assertTrue(
            self.editor.groups.filter(name='Editor').exists()
        )
        # Journalist should be in Journalist group
        self.assertTrue(
            self.journalist.groups.filter(name='Journalist').exists()
        )

    def test_creating_journalist_does_not_raise(self):
        """
        Regression test: creating a brand-new journalist user must not
        raise ValueError. This previously crashed because save() tried
        to touch a many-to-many manager (subscribed_publishers) before
        the instance had a primary key.
        """
        journalist = User.objects.create_user(
            username='fresh_journalist',
            email='fresh@example.com',
            password='testpass123',
            role='journalist',
        )
        self.assertIsNotNone(journalist.pk)
        self.assertEqual(journalist.role, 'journalist')

    def test_updating_existing_user_to_journalist_clears_subscriptions(self):
        """Switching an existing reader to journalist clears their
        reader-only subscription fields."""
        publisher = Publisher.objects.create(
            name='Some Publisher', description='desc'
        )
        self.reader.subscribed_publishers.add(publisher)
        self.assertEqual(self.reader.subscribed_publishers.count(), 1)

        self.reader.role = 'journalist'
        self.reader.save()

        self.assertEqual(self.reader.subscribed_publishers.count(), 0)


class PublisherModelTests(TestCase):
    """Tests for the Publisher model."""
    
    def setUp(self):
        """Set up test data."""
        self.editor = User.objects.create_user(
            username='editor1',
            email='editor1@example.com',
            password='testpass123',
            role='editor'
        )
        self.journalist = User.objects.create_user(
            username='journalist1',
            email='journalist1@example.com',
            password='testpass123',
            role='journalist'
        )
        self.publisher = Publisher.objects.create(
            name='Test Publisher',
            description='A test publisher'
        )
        self.publisher.editors.add(self.editor)
        self.publisher.journalists.add(self.journalist)
    
    def test_publisher_creation(self):
        """Test publisher creation."""
        self.assertEqual(self.publisher.name, 'Test Publisher')
        self.assertEqual(self.publisher.editors.count(), 1)
        self.assertEqual(self.publisher.journalists.count(), 1)
    
    def test_publisher_string_representation(self):
        """Test publisher string representation."""
        self.assertEqual(str(self.publisher), 'Test Publisher')


class ArticleModelTests(TestCase):
    """Tests for the Article model."""
    
    def setUp(self):
        """Set up test data."""
        self.journalist = User.objects.create_user(
            username='journalist1',
            email='journalist1@example.com',
            password='testpass123',
            role='journalist'
        )
        self.editor = User.objects.create_user(
            username='editor1',
            email='editor1@example.com',
            password='testpass123',
            role='editor'
        )
        self.publisher = Publisher.objects.create(
            name='Test Publisher',
            description='A test publisher'
        )
        self.article = Article.objects.create(
            title='Test Article',
            content='This is a test article content.',
            author=self.journalist,
            publisher=self.publisher,
            approved=False
        )
    
    def test_article_creation(self):
        """Test article creation."""
        self.assertEqual(self.article.title, 'Test Article')
        self.assertEqual(self.article.author, self.journalist)
        self.assertEqual(self.article.publisher, self.publisher)
        self.assertFalse(self.article.approved)
    
    def test_article_approval(self):
        """Test article approval workflow."""
        self.assertFalse(self.article.approved)
        self.assertIsNone(self.article.approved_by)
        self.assertIsNone(self.article.approved_at)
        
        # Approve the article
        self.article.approve(self.editor)
        
        # Refresh from database
        self.article.refresh_from_db()
        
        self.assertTrue(self.article.approved)
        self.assertEqual(self.article.approved_by, self.editor)
        self.assertIsNotNone(self.article.approved_at)
    
    def test_article_string_representation(self):
        """Test article string representation."""
        expected = f"Test Article by journalist1 ({self.publisher.name}) - ⏳ Pending"
        self.assertEqual(str(self.article), expected)


class NewsletterModelTests(TestCase):
    """Tests for the Newsletter model."""
    
    def setUp(self):
        """Set up test data."""
        self.journalist = User.objects.create_user(
            username='journalist1',
            email='journalist1@example.com',
            password='testpass123',
            role='journalist'
        )
        self.article = Article.objects.create(
            title='Test Article',
            content='This is a test article content.',
            author=self.journalist,
            approved=True
        )
        self.newsletter = Newsletter.objects.create(
            title='Test Newsletter',
            description='A test newsletter',
            author=self.journalist
        )
        self.newsletter.articles.add(self.article)
    
    def test_newsletter_creation(self):
        """Test newsletter creation."""
        self.assertEqual(self.newsletter.title, 'Test Newsletter')
        self.assertEqual(self.newsletter.author, self.journalist)
        self.assertEqual(self.newsletter.articles.count(), 1)
    
    def test_newsletter_string_representation(self):
        """Test newsletter string representation."""
        self.assertEqual(
            str(self.newsletter),
            'Test Newsletter by journalist1'
        )


# ============================================================================
# API Authentication Tests
# ============================================================================


class AuthenticationAPITests(APITestCase):
    """Tests for API authentication endpoints."""
    
    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            role='reader'
        )
    
    def test_obtain_auth_token(self):
        """Test obtaining authentication token."""
        response = self.client.post(
            '/api/token/',
            {'username': 'testuser', 'password': 'testpass123'},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)
        self.assertIn('user', response.data)
        self.assertEqual(response.data['user']['username'], 'testuser')
        self.assertEqual(response.data['user']['role'], 'reader')
    
    def test_obtain_auth_token_invalid_credentials(self):
        """Test obtaining token with invalid credentials."""
        response = self.client.post(
            '/api/token/',
            {'username': 'testuser', 'password': 'wrongpass'},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
    
    def test_api_access_without_token(self):
        """Test API access without authentication token."""
        response = self.client.get('/api/articles/')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_api_access_with_token(self):
        """Test API access with authentication token."""
        # Get token
        token = Token.objects.create(user=self.user)
        
        # Authenticate
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        
        # Access API
        response = self.client.get('/api/articles/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)


# ============================================================================
# Article API Tests
# ============================================================================


class ArticleAPITests(APITestCase):
    """Tests for Article API endpoints."""
    
    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        
        # Create users
        self.reader = User.objects.create_user(
            username='reader1',
            email='reader1@example.com',
            password='testpass123',
            role='reader'
        )
        self.editor = User.objects.create_user(
            username='editor1',
            email='editor1@example.com',
            password='testpass123',
            role='editor'
        )
        self.journalist = User.objects.create_user(
            username='journalist1',
            email='journalist1@example.com',
            password='testpass123',
            role='journalist'
        )
        
        # Create publisher
        self.publisher = Publisher.objects.create(
            name='Test Publisher',
            description='A test publisher'
        )
        
        # Create articles
        self.approved_article = Article.objects.create(
            title='Approved Article',
            content='This is an approved article.',
            author=self.journalist,
            publisher=self.publisher,
            approved=True
        )
        self.pending_article = Article.objects.create(
            title='Pending Article',
            content='This is a pending article.',
            author=self.journalist,
            approved=False
        )
        
        # Create tokens
        self.reader_token = Token.objects.create(user=self.reader)
        self.editor_token = Token.objects.create(user=self.editor)
        self.journalist_token = Token.objects.create(user=self.journalist)
    
    def test_get_all_articles_reader(self):
        """Test reader can only see approved articles."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.reader_token.key}'
        )
        response = self.client.get('/api/articles/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Reader should only see approved articles
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(
            response.data['results'][0]['title'],
            'Approved Article'
        )
    
    def test_get_all_articles_editor(self):
        """Test editor can see all articles."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.editor_token.key}'
        )
        response = self.client.get('/api/articles/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Editor should see all articles
        self.assertEqual(len(response.data['results']), 2)
    
    def test_get_all_articles_journalist(self):
        """Test journalist can see all articles."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.journalist_token.key}'
        )
        response = self.client.get('/api/articles/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Journalist should see all articles
        self.assertEqual(len(response.data['results']), 2)
    
    def test_get_single_article(self):
        """Test retrieving a single article."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.reader_token.key}'
        )
        response = self.client.get(
            f'/api/articles/{self.approved_article.id}/'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], 'Approved Article')
    
    def test_create_article_journalist(self):
        """Test journalist can create an article."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.journalist_token.key}'
        )
        
        data = {
            'title': 'New Article',
            'content': 'This is a new article.',
            'publisher': self.publisher.id
        }
        
        response = self.client.post('/api/articles/', data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['title'], 'New Article')
        self.assertEqual(response.data['author'], self.journalist.id)
    
    def test_create_article_reader_forbidden(self):
        """Test reader cannot create an article."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.reader_token.key}'
        )
        
        data = {
            'title': 'New Article',
            'content': 'This is a new article.',
            'publisher': self.publisher.id
        }
        
        response = self.client.post('/api/articles/', data, format='json')
        
        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )
    
    def test_update_article_own_article(self):
        """Test journalist can update their own article."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.journalist_token.key}'
        )
        
        data = {
            'title': 'Updated Article Title',
            'content': 'Updated content.'
        }
        
        response = self.client.put(
            f'/api/articles/{self.pending_article.id}/',
            data,
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data['title'],
            'Updated Article Title'
        )
    
    def test_delete_article_editor(self):
        """Test editor can delete an article."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.editor_token.key}'
        )
        
        response = self.client.delete(
            f'/api/articles/{self.pending_article.id}/'
        )
        
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            Article.objects.filter(id=self.pending_article.id).exists()
        )
    
    def test_get_subscribed_articles_reader(self):
        """Test reader can get subscribed articles."""
        # Subscribe reader to publisher
        self.reader.subscribed_publishers.add(self.publisher)
        
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.reader_token.key}'
        )
        
        response = self.client.get('/api/articles/subscribed/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should see approved article from subscribed publisher
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['title'], 'Approved Article')
    
    def test_get_subscribed_articles_editor_forbidden(self):
        """Test editor cannot access subscribed articles endpoint."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.editor_token.key}'
        )
        
        response = self.client.get('/api/articles/subscribed/')
        
        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )


# ============================================================================
# Article Approval API Tests
# ============================================================================


class ArticleApprovalAPITests(APITestCase):
    """Tests for article approval functionality."""
    
    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        
        # Create users
        self.editor = User.objects.create_user(
            username='editor1',
            email='editor1@example.com',
            password='testpass123',
            role='editor'
        )
        self.journalist = User.objects.create_user(
            username='journalist1',
            email='journalist1@example.com',
            password='testpass123',
            role='journalist'
        )
        
        # Create article
        self.article = Article.objects.create(
            title='Test Article',
            content='This is a test article.',
            author=self.journalist,
            approved=False
        )
        
        # Create token
        self.editor_token = Token.objects.create(user=self.editor)
    
    @override_settings(EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend')
    def test_approve_article_api(self):
        """Test article approval via API."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.editor_token.key}'
        )
        
        response = self.client.post(
            f'/api/articles/{self.article.id}/approve/'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('message', response.data)
        self.assertIn('Article approved', response.data['message'])
        
        # Verify article was approved
        self.article.refresh_from_db()
        self.assertTrue(self.article.approved)
        self.assertEqual(self.article.approved_by, self.editor)
    
    def test_approve_article_reader_forbidden(self):
        """Test reader cannot approve articles."""
        reader = User.objects.create_user(
            username='reader1',
            email='reader1@example.com',
            password='testpass123',
            role='reader'
        )
        reader_token = Token.objects.create(user=reader)
        
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {reader_token.key}'
        )
        
        response = self.client.post(
            f'/api/articles/{self.article.id}/approve/'
        )
        
        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )
    
    def test_approved_webhook(self):
        """Test the approved webhook endpoint with a valid secret."""
        from django.conf import settings

        response = self.client.post(
            '/api/approved/',
            {
                'article_id': self.article.id,
                'title': self.article.title,
                'author': self.journalist.username
            },
            format='json',
            HTTP_X_INTERNAL_SECRET=settings.INTERNAL_API_SECRET,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('message', response.data)

    def test_approved_webhook_rejects_missing_secret(self):
        """Webhook should reject requests without the internal secret."""
        response = self.client.post(
            '/api/approved/',
            {
                'article_id': self.article.id,
                'title': self.article.title,
                'author': self.journalist.username
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_approved_webhook_rejects_wrong_secret(self):
        """Webhook should reject requests with an incorrect secret."""
        response = self.client.post(
            '/api/approved/',
            {'article_id': self.article.id},
            format='json',
            HTTP_X_INTERNAL_SECRET='not-the-right-secret',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


# ============================================================================
# Newsletter API Tests
# ============================================================================


class NewsletterAPITests(APITestCase):
    """Tests for Newsletter API endpoints."""
    
    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        
        # Create users
        self.reader = User.objects.create_user(
            username='reader1',
            email='reader1@example.com',
            password='testpass123',
            role='reader'
        )
        self.journalist = User.objects.create_user(
            username='journalist1',
            email='journalist1@example.com',
            password='testpass123',
            role='journalist'
        )
        
        # Create article
        self.article = Article.objects.create(
            title='Test Article',
            content='This is a test article.',
            author=self.journalist,
            approved=True
        )
        
        # Create newsletter
        self.newsletter = Newsletter.objects.create(
            title='Test Newsletter',
            description='A test newsletter',
            author=self.journalist
        )
        self.newsletter.articles.add(self.article)
        
        # Create tokens
        self.reader_token = Token.objects.create(user=self.reader)
        self.journalist_token = Token.objects.create(user=self.journalist)
    
    def test_get_newsletters_reader(self):
        """Test reader can view newsletters."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.reader_token.key}'
        )
        response = self.client.get('/api/newsletters/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
    
    def test_create_newsletter_journalist(self):
        """Test journalist can create a newsletter."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.journalist_token.key}'
        )
        
        data = {
            'title': 'New Newsletter',
            'description': 'A new newsletter',
            'articles': [self.article.id]
        }
        
        response = self.client.post(
            '/api/newsletters/',
            data,
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['title'], 'New Newsletter')
        self.assertEqual(response.data['author'], self.journalist.id)
    
    def test_create_newsletter_reader_forbidden(self):
        """Test reader cannot create a newsletter."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.reader_token.key}'
        )
        
        data = {
            'title': 'New Newsletter',
            'description': 'A new newsletter',
            'articles': [self.article.id]
        }
        
        response = self.client.post(
            '/api/newsletters/',
            data,
            format='json'
        )
        
        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )


# ============================================================================
# Publisher API Tests
# ============================================================================


class PublisherAPITests(APITestCase):
    """Tests for Publisher API endpoints."""
    
    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        
        self.reader = User.objects.create_user(
            username='reader1',
            email='reader1@example.com',
            password='testpass123',
            role='reader'
        )
        
        self.publisher = Publisher.objects.create(
            name='Test Publisher',
            description='A test publisher'
        )
        
        self.reader_token = Token.objects.create(user=self.reader)
    
    def test_get_publishers(self):
        """Test retrieving publishers."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.reader_token.key}'
        )
        response = self.client.get('/api/publishers/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(
            response.data['results'][0]['name'],
            'Test Publisher'
        )


# ============================================================================
# Web Interface Tests
# ============================================================================


class WebInterfaceTests(TestCase):
    """Tests for web interface views."""
    
    def setUp(self):
        """Set up test data."""
        self.client = Client()
        
        # Create users
        self.reader = User.objects.create_user(
            username='reader1',
            email='reader1@example.com',
            password='testpass123',
            role='reader'
        )
        self.editor = User.objects.create_user(
            username='editor1',
            email='editor1@example.com',
            password='testpass123',
            role='editor'
        )
        self.journalist = User.objects.create_user(
            username='journalist1',
            email='journalist1@example.com',
            password='testpass123',
            role='journalist'
        )
        
        # Create article
        self.article = Article.objects.create(
            title='Test Article',
            content='This is a test article.',
            author=self.journalist,
            approved=True
        )
    
    def test_home_view(self):
        """Test home page view."""
        response = self.client.get(reverse('home'))
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTemplateUsed(response, 'news_app/home.html')
        self.assertIn('articles', response.context)
    
    def test_article_list_view(self):
        """Test article list view."""
        response = self.client.get(reverse('article_list'))
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTemplateUsed(response, 'news_app/article_list.html')
    
    def test_article_detail_view(self):
        """Test article detail view."""
        response = self.client.get(
            reverse('article_detail', kwargs={'pk': self.article.pk})
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTemplateUsed(response, 'news_app/article_detail.html')
        self.assertEqual(response.context['article'], self.article)
    
    def test_article_create_view_journalist(self):
        """Test journalist can access article creation page."""
        self.client.login(username='journalist1', password='testpass123')
        response = self.client.get(reverse('article_create'))
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTemplateUsed(response, 'news_app/article_form.html')
    
    def test_article_create_view_reader_redirect(self):
        """Test reader is redirected from article creation page."""
        self.client.login(username='reader1', password='testpass123')
        response = self.client.get(reverse('article_create'))
        
        # Should redirect (403 or redirect to login)
        self.assertIn(
            response.status_code,
            [status.HTTP_302_FOUND, status.HTTP_403_FORBIDDEN]
        )
    
    def test_approve_article_view_editor(self):
        """Test editor can approve articles."""
        # Create unapproved article
        unapproved_article = Article.objects.create(
            title='Unapproved Article',
            content='This is an unapproved article.',
            author=self.journalist,
            approved=False
        )
        
        self.client.login(username='editor1', password='testpass123')
        response = self.client.get(
            reverse('article_approve', kwargs={'pk': unapproved_article.pk})
        )
        
        # Should redirect after approval
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        
        # Verify article was approved
        unapproved_article.refresh_from_db()
        self.assertTrue(unapproved_article.approved)
    
    def test_approve_article_view_reader_forbidden(self):
        """Test reader cannot approve articles."""
        unapproved_article = Article.objects.create(
            title='Unapproved Article',
            content='This is an unapproved article.',
            author=self.journalist,
            approved=False
        )
        
        self.client.login(username='reader1', password='testpass123')
        response = self.client.get(
            reverse('article_approve', kwargs={'pk': unapproved_article.pk})
        )
        
        # Should redirect with error message
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        
        # Verify article was not approved
        unapproved_article.refresh_from_db()
        self.assertFalse(unapproved_article.approved)


# ============================================================================
# Web Authentication Tests (register / login / logout)
# ============================================================================


class WebAuthViewTests(TestCase):
    """Tests for the self-service register/login/logout web views."""

    def setUp(self):
        self.client = Client()
        self.existing_user = User.objects.create_user(
            username='existing_reader',
            email='existing@example.com',
            password='testpass123',
            role='reader'
        )

    def test_register_page_loads(self):
        """Registration page should load for anonymous visitors."""
        response = self.client.get(reverse('register'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTemplateUsed(response, 'news_app/register.html')

    def test_register_creates_reader_and_logs_in(self):
        """Signing up should create a Reader account and log the user in."""
        response = self.client.post(reverse('register'), {
            'username': 'newreader',
            'email': 'newreader@example.com',
            'first_name': 'New',
            'last_name': 'Reader',
            'password1': 'SuperSecret123!',
            'password2': 'SuperSecret123!',
        })

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)

        new_user = User.objects.get(username='newreader')
        self.assertEqual(new_user.role, 'reader')
        self.assertTrue(new_user.groups.filter(name='Reader').exists())

        # User should now be logged in (authenticated session).
        response = self.client.get(reverse('home'))
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_register_cannot_grant_elevated_role(self):
        """
        Even if 'role' is smuggled into the POST data, sign-up must only
        ever create Readers - it's not a form field, so it's ignored.
        """
        self.client.post(reverse('register'), {
            'username': 'sneaky',
            'email': 'sneaky@example.com',
            'password1': 'SuperSecret123!',
            'password2': 'SuperSecret123!',
            'role': 'editor',
        })

        new_user = User.objects.get(username='sneaky')
        self.assertEqual(new_user.role, 'reader')

    def test_login_page_loads(self):
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTemplateUsed(response, 'news_app/login.html')

    def test_login_with_valid_credentials(self):
        response = self.client.post(reverse('login'), {
            'username': 'existing_reader',
            'password': 'testpass123',
        })
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        response = self.client.get(reverse('home'))
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_login_with_invalid_credentials(self):
        response = self.client.post(reverse('login'), {
            'username': 'existing_reader',
            'password': 'wrong-password',
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_logout(self):
        self.client.login(
            username='existing_reader', password='testpass123'
        )
        response = self.client.post(reverse('logout'))
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)

        response = self.client.get(reverse('home'))
        self.assertFalse(response.wsgi_request.user.is_authenticated)


# ============================================================================
# Signal Handler Tests (with mocking)
# ============================================================================


class SignalHandlerTests(TestCase):
    """Tests for signal handlers with mocking."""
    
    def setUp(self):
        """Set up test data."""
        self.editor = User.objects.create_user(
            username='editor1',
            email='editor1@example.com',
            password='testpass123',
            role='editor'
        )
        self.journalist = User.objects.create_user(
            username='journalist1',
            email='journalist1@example.com',
            password='testpass123',
            role='journalist'
        )
        
        # Create a reader subscriber
        self.reader = User.objects.create_user(
            username='reader1',
            email='reader1@example.com',
            password='testpass123',
            role='reader'
        )
        self.reader.subscribed_journalists.add(self.journalist)
    
    @override_settings(EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend')
    def test_article_approval_sends_email(self):
        """Test that article approval triggers email notification."""
        from django.core import mail
        
        # Create article
        article = Article.objects.create(
            title='Test Article',
            content='This is a test article.',
            author=self.journalist,
            approved=False
        )
        
        # Approve article (this should trigger the signal)
        article.approve(self.editor)
        
        # Check that email was sent
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('New Article Approved', mail.outbox[0].subject)
        self.assertIn('reader1@example.com', mail.outbox[0].to)
    
    def test_article_approval_api_call(self):
        """Test that article approval triggers API call."""
        from unittest.mock import patch, MagicMock
        
        # Create article
        article = Article.objects.create(
            title='Test Article',
            content='This is a test article.',
            author=self.journalist,
            approved=False
        )
        
        # Mock the requests.post call
        with patch('news_app.signals.requests.post') as mock_post:
            # Configure mock
            mock_response = MagicMock()
            mock_response.status_code = 201
            mock_post.return_value = mock_response
            
            # Approve article
            article.approve(self.editor)
            
            # Verify API call was made
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            
            # Verify the endpoint
            self.assertIn('/api/approved/', call_args[0][0])
            
            # Verify payload
            payload = call_args[1]['json']
            self.assertEqual(payload['article_id'], article.id)
            self.assertEqual(payload['title'], article.title)
            self.assertEqual(payload['author'], self.journalist.username)
    
    def test_no_signal_on_article_creation(self):
        """Test that signal is not triggered on article creation."""
        from django.core import mail
        
        # Create article (should not trigger signal)
        Article.objects.create(
            title='Test Article',
            content='This is a test article.',
            author=self.journalist,
            approved=False
        )
        
        # No email should be sent
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend'
    )
    def test_no_duplicate_notification_on_later_edit(self):
        """
        Editing an already-approved article (e.g. fixing a typo) must not
        re-trigger approval notifications - only the approval transition
        itself should.
        """
        from django.core import mail

        article = Article.objects.create(
            title='Test Article',
            content='This is a test article.',
            author=self.journalist,
            approved=False
        )

        article.approve(self.editor)
        self.assertEqual(len(mail.outbox), 1)

        # Now edit the already-approved article.
        article.title = 'Test Article (typo fixed)'
        article.save()

        # Still just the one email from the original approval.
        self.assertEqual(len(mail.outbox), 1)


# ============================================================================
# Integration Tests
# ============================================================================


class IntegrationTests(APITestCase):
    """Integration tests for complete workflows."""
    
    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        
        # Create users
        self.reader = User.objects.create_user(
            username='reader1',
            email='reader1@example.com',
            password='testpass123',
            role='reader'
        )
        self.editor = User.objects.create_user(
            username='editor1',
            email='editor1@example.com',
            password='testpass123',
            role='editor'
        )
        self.journalist = User.objects.create_user(
            username='journalist1',
            email='journalist1@example.com',
            password='testpass123',
            role='journalist'
        )
        
        # Create publisher
        self.publisher = Publisher.objects.create(
            name='Test Publisher',
            description='A test publisher'
        )
        
        # Create tokens
        self.reader_token = Token.objects.create(user=self.reader)
        self.editor_token = Token.objects.create(user=self.editor)
        self.journalist_token = Token.objects.create(user=self.journalist)
    
    def test_complete_article_workflow(self):
        """Test complete article workflow: create -> approve -> view."""
        # Step 1: Journalist creates article
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.journalist_token.key}'
        )
        
        article_data = {
            'title': 'Integration Test Article',
            'content': 'This is an integration test article.',
            'publisher': self.publisher.id
        }
        
        create_response = self.client.post(
            '/api/articles/',
            article_data,
            format='json'
        )
        
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        article_id = create_response.data['id']
        
        # Step 2: Editor approves article
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.editor_token.key}'
        )
        
        approve_response = self.client.post(
            f'/api/articles/{article_id}/approve/'
        )
        
        self.assertEqual(approve_response.status_code, status.HTTP_200_OK)
        
        # Step 3: Reader views approved article
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.reader_token.key}'
        )
        
        # Subscribe reader to publisher
        self.reader.subscribed_publishers.add(self.publisher)
        
        view_response = self.client.get('/api/articles/subscribed/')
        
        self.assertEqual(view_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(view_response.data), 1)
        self.assertEqual(
            view_response.data[0]['title'],
            'Integration Test Article'
        )
    
    def test_complete_newsletter_workflow(self):
        """Test complete newsletter workflow."""
        # Step 1: Create approved article
        article = Article.objects.create(
            title='Newsletter Article',
            content='This article will be in a newsletter.',
            author=self.journalist,
            approved=True
        )
        
        # Step 2: Journalist creates newsletter
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.journalist_token.key}'
        )
        
        newsletter_data = {
            'title': 'Test Newsletter',
            'description': 'A test newsletter',
            'articles': [article.id]
        }
        
        create_response = self.client.post(
            '/api/newsletters/',
            newsletter_data,
            format='json'
        )
        
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        newsletter_id = create_response.data['id']
        
        # Step 3: Reader views newsletter
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.reader_token.key}'
        )
        
        view_response = self.client.get(
            f'/api/newsletters/{newsletter_id}/'
        )
        
        self.assertEqual(view_response.status_code, status.HTTP_200_OK)
        self.assertEqual(view_response.data['title'], 'Test Newsletter')
        self.assertEqual(
            len(view_response.data['articles']),
            1
        )


# ============================================================================
# Error Handling Tests
# ============================================================================


class ErrorHandlingTests(APITestCase):
    """Tests for error handling and edge cases."""
    
    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        
        self.journalist = User.objects.create_user(
            username='journalist1',
            email='journalist1@example.com',
            password='testpass123',
            role='journalist'
        )
        
        self.journalist_token = Token.objects.create(user=self.journalist)
    
    def test_get_nonexistent_article(self):
        """Test retrieving a non-existent article."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.journalist_token.key}'
        )
        
        response = self.client.get('/api/articles/99999/')
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
    
    def test_delete_nonexistent_article(self):
        """Test deleting a non-existent article."""
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {self.journalist_token.key}'
        )
        
        response = self.client.delete('/api/articles/99999/')
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
    
    def test_approve_nonexistent_article(self):
        """Test approving a non-existent article."""
        editor = User.objects.create_user(
            username='editor1',
            email='editor1@example.com',
            password='testpass123',
            role='editor'
        )
        editor_token = Token.objects.create(user=editor)
        
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {editor_token.key}'
        )
        
        response = self.client.post('/api/articles/99999/approve/')
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)