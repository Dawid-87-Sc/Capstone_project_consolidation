"""
Signals for the news application.

This module handles automated actions triggered by model events:
- Article approval triggers email notifications to subscribers
- Article approval triggers POST request to internal API endpoint
"""

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import strip_tags
import requests
import logging

from .models import Article

# Configure logging
logger = logging.getLogger(__name__)


@receiver(pre_save, sender=Article)
def article_pre_save_track_approval(sender, instance, **kwargs):
    """
    Capture the article's approval state *before* it hits the database.

    post_save always fires after the row has already been written, so a
    fresh query for the same pk inside post_save just returns the new
    state again - it can never see the "old" value that way. To reliably
    detect "approval just happened" we stash the previous value on the
    instance here, before save() overwrites it.
    """
    if not instance.pk:
        # Brand new, unsaved article - there is no "previous" state.
        instance._previously_approved = False
        return

    try:
        instance._previously_approved = Article.objects.get(
            pk=instance.pk
        ).approved
    except Article.DoesNotExist:
        instance._previously_approved = False


@receiver(post_save, sender=Article)
def article_approved_handler(sender, instance, created, **kwargs):
    """
    Signal handler for article approval.

    Triggered after an article is saved. If the article was just approved
    (transitioned from unapproved to approved in this save), this handler
    will:
    1. Send email notifications to subscribers of the journalist/publisher
    2. Send a POST request to the internal API endpoint (/api/approved/)

    Args:
        sender: The model class (Article)
        instance: The Article instance that was saved
        created: Boolean indicating if this is a new instance
        **kwargs: Additional keyword arguments
    """
    # Articles are never approved at creation time in this workflow.
    if created:
        return

    if not instance.approved:
        return

    # Only fire if THIS save is what flipped approved False -> True.
    # Without this, every later save of an already-approved article
    # (e.g. editing the title) would re-send notifications.
    if getattr(instance, '_previously_approved', False):
        return

    logger.info(
        f"Processing approval notification for article: {instance.title}"
    )
    
    # Send email notifications
    try:
        send_approval_notifications(instance)
    except Exception as e:
        logger.error(
            f"Failed to send email notifications: {str(e)}"
        )
    
    # Send POST request to internal API
    try:
        notify_api_endpoint(instance)
    except Exception as e:
        logger.error(
            f"Failed to notify API endpoint: {str(e)}"
        )


def send_approval_notifications(article):
    """
    Send email notifications to subscribers when an article is approved.
    
    Args:
        article: The approved Article instance
    """
    # Collect all subscriber email addresses
    subscriber_emails = set()
    
    # Add subscribers of the journalist (if article is independent)
    if not article.publisher:
        # Independent article - notify journalist's subscribers
        journalist_subscribers = article.author.subscribed_by_readers.all()
        for reader in journalist_subscribers:
            if reader.email:
                subscriber_emails.add(reader.email)
    else:
        # Publisher article - notify publisher's subscribers
        publisher_subscribers = article.publisher.subscribed_readers.all()
        for reader in publisher_subscribers:
            if reader.email:
                subscriber_emails.add(reader.email)
    
    # Also notify journalist's direct subscribers regardless of publisher
    journalist_subscribers = article.author.subscribed_by_readers.all()
    for reader in journalist_subscribers:
        if reader.email:
            subscriber_emails.add(reader.email)
    
    if not subscriber_emails:
        logger.info(
            f"No subscribers to notify for article: {article.title}"
        )
        return
    
    # Prepare email content
    subject = f"New Article Approved: {article.title}"
    
    # Create HTML email content
    html_message = render_to_string(
        'emails/article_approved.html',
        {
            'article': article,
            'author': article.author,
            'publisher': article.publisher,
        }
    )
    
    # Create plain text version
    plain_message = strip_tags(html_message)
    
    # Send email
    from_email = settings.DEFAULT_FROM_EMAIL
    
    try:
        send_mail(
            subject=subject,
            message=plain_message,
            from_email=from_email,
            recipient_list=list(subscriber_emails),
            html_message=html_message,
            fail_silently=False,
        )
        logger.info(
            f"Successfully sent approval notification to "
            f"{len(subscriber_emails)} subscribers"
        )
    except Exception as e:
        logger.error(f"Failed to send email: {str(e)}")
        raise


def notify_api_endpoint(article):
    """
    Send a POST request to the internal API endpoint to log approved article.
    
    Args:
        article: The approved Article instance
    """
    # Prepare the API endpoint URL
    if hasattr(settings, 'BASE_URL'):
        api_url = f"{settings.BASE_URL}/api/approved/"
    else:
        api_url = "http://localhost:8000/api/approved/"
    
    # Prepare the payload
    payload = {
        'article_id': article.id,
        'title': article.title,
        'author': article.author.username,
        'publisher': (
            article.publisher.name if article.publisher else None
        ),
        'approved_at': (
            article.approved_at.isoformat() if article.approved_at else None
        ),
        'approved_by': (
            article.approved_by.username if article.approved_by else None
        ),
    }
    
    try:
        # Send POST request to internal API, authenticated with the
        # shared internal secret so the endpoint isn't publicly writable.
        response = requests.post(
            api_url,
            json=payload,
            timeout=10,
            headers={
                'Content-Type': 'application/json',
                'X-Internal-Secret': getattr(
                    settings, 'INTERNAL_API_SECRET', ''
                ),
            }
        )
        
        if response.status_code in [200, 201]:
            logger.info(
                f"Successfully notified API endpoint for "
                f"article: {article.title}"
            )
        else:
            logger.warning(
                f"API endpoint returned status "
                f"{response.status_code}: {response.text}"
            )
    except requests.exceptions.RequestException as e:
        logger.error(
            f"Failed to send POST request to API: {str(e)}"
        )
        # Don't raise - email notifications are more critical
        pass
