"""Shared, single-query monthly submission trend data for dashboards."""

from datetime import timedelta

from django.db.models import Count
from django.db.models.functions import TruncMonth
from django.utils import timezone


def get_submission_trends(submissions):
    """Return the last six calendar months without issuing one query per month."""
    current_month = timezone.localdate().replace(day=1)
    start_month = current_month
    for _ in range(5):
        start_month = (start_month - timedelta(days=1)).replace(day=1)

    next_month = (current_month.replace(day=28) + timedelta(days=4)).replace(day=1)
    month_counts = (
        submissions.filter(
            initially_submitted_at__gte=start_month,
            initially_submitted_at__lt=next_month,
        )
        .annotate(month=TruncMonth('initially_submitted_at'))
        .values('month')
        .annotate(count=Count('pk'))
    )
    counts_by_month = {
        timezone.localtime(row['month']).date().replace(day=1): row['count']
        for row in month_counts
    }

    result = []
    month = start_month
    while month <= current_month:
        result.append({
            'month': month.strftime('%b'),
            'count': counts_by_month.get(month, 0),
        })
        month = (month.replace(day=28) + timedelta(days=4)).replace(day=1)

    return result
