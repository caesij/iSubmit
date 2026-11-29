import logging

from celery import shared_task

from notifications.deadline_reminders import send_two_day_deadline_reminders

logger = logging.getLogger(__name__)


@shared_task(name='notifications.send_two_day_deadline_reminders', ignore_result=True)
def send_two_day_deadline_reminders_task():
    try:
        notified_count = send_two_day_deadline_reminders()
        logger.info('Sent %s upcoming-deadline reminder(s).', notified_count)
        return {'status': 'completed', 'notified_count': notified_count}
    except Exception:
        logger.exception('Automatic deadline reminders could not be sent.')
        raise
