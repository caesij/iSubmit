from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from accounts.profile_storage import save_profile_form


class FakePicture:
    def __init__(self, name, storage):
        self.name = name
        self.storage = storage


class FakeUser:
    def __init__(self, profile_picture=None):
        self.profile_picture = profile_picture
        self.saved = False

    def save(self):
        self.saved = True


class FakeProfileForm:
    def __init__(self, user, *, remove=False, new_picture=None, valid=True):
        self.instance = user
        self.cleaned_data = {"remove_profile_picture": remove}
        self.new_picture = new_picture
        self.valid = valid
        self.m2m_saved = False
        self.saved = False

    def is_valid(self):
        return self.valid

    def save(self, commit=True):
        self.saved = True
        if self.new_picture is not None:
            self.instance.profile_picture = self.new_picture
        return self.instance

    def save_m2m(self):
        self.m2m_saved = True


class SaveProfileFormTests(SimpleTestCase):
    def setUp(self):
        self.storage = Mock()
        self.old_picture = FakePicture("profile_pictures/user_1/old.jpg", self.storage)

    @patch("accounts.profile_storage.transaction.on_commit")
    def test_remove_clears_profile_picture_and_deletes_old_object_after_commit(self, on_commit):
        user = FakeUser(self.old_picture)
        form = FakeProfileForm(user, remove=True)

        saved_user = save_profile_form(form)

        self.assertIs(saved_user.profile_picture, None)
        self.assertTrue(user.saved)
        self.assertTrue(form.m2m_saved)
        self.storage.delete.assert_not_called()
        on_commit.assert_called_once()
        on_commit.call_args.args[0]()
        self.storage.delete.assert_called_once_with(self.old_picture.name)

    @patch("accounts.profile_storage.transaction.on_commit")
    def test_name_only_update_keeps_existing_picture(self, on_commit):
        user = FakeUser(self.old_picture)
        form = FakeProfileForm(user)

        save_profile_form(form)

        self.assertIs(user.profile_picture, self.old_picture)
        on_commit.assert_not_called()
        self.storage.delete.assert_not_called()

    @patch("accounts.profile_storage.transaction.on_commit")
    def test_replacing_picture_schedules_old_object_for_deletion(self, on_commit):
        new_picture = FakePicture("profile_pictures/user_1/new.jpg", self.storage)
        user = FakeUser(self.old_picture)
        form = FakeProfileForm(user, new_picture=new_picture)

        save_profile_form(form)

        self.assertIs(user.profile_picture, new_picture)
        on_commit.assert_called_once()
        on_commit.call_args.args[0]()
        self.storage.delete.assert_called_once_with(self.old_picture.name)

    @patch("accounts.profile_storage.transaction.on_commit")
    def test_removing_picture_when_none_exists_is_safe(self, on_commit):
        user = FakeUser()
        form = FakeProfileForm(user, remove=True)

        save_profile_form(form)

        self.assertIsNone(user.profile_picture)
        on_commit.assert_not_called()

    def test_invalid_form_is_not_saved(self):
        user = FakeUser(self.old_picture)
        form = FakeProfileForm(user, remove=True, valid=False)

        with self.assertRaises(ValueError):
            save_profile_form(form)

        self.assertIs(user.profile_picture, self.old_picture)
        self.assertFalse(user.saved)
        self.storage.delete.assert_not_called()

    @patch("accounts.profile_storage.transaction.on_commit")
    def test_storage_delete_failure_does_not_break_profile_removal(self, on_commit):
        self.storage.delete.side_effect = OSError("Storage unavailable")
        user = FakeUser(self.old_picture)
        form = FakeProfileForm(user, remove=True)

        save_profile_form(form)

        self.assertIsNone(user.profile_picture)
        on_commit.call_args.args[0]()
        self.storage.delete.assert_called_once_with(self.old_picture.name)
