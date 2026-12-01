import logging

from django.db import transaction

logger = logging.getLogger(__name__)


def _delete_replaced_picture(storage, file_name):
    try:
        storage.delete(file_name)
    except Exception:
        logger.exception(
            "Failed to delete replaced profile picture: %s",
            file_name,
        )


def save_profile_form(form):
    """Save a valid profile form and clean up an obsolete picture after commit."""
    if not form.is_valid():
        raise ValueError("Cannot save an invalid profile form.")

    previous_picture = form.instance.profile_picture
    previous_name = previous_picture.name if previous_picture else None
    previous_storage = previous_picture.storage if previous_name else None

    user = form.save(commit=False)
    if form.cleaned_data.get("remove_profile_picture"):
        user.profile_picture = None

    user.save()
    form.save_m2m()

    current_picture = user.profile_picture
    current_name = current_picture.name if current_picture else None

    if previous_name and previous_name != current_name:
        transaction.on_commit(
            lambda storage=previous_storage, name=previous_name: (
                _delete_replaced_picture(storage, name)
            )
        )

    return user
