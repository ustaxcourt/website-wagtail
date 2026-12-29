from django.test import TestCase
from wagtail.images.tests.utils import Image, get_test_image_file
from wagtail.models import Collection

from home.management.commands.pages.page_initializer import PageInitializer


class _Initializer(PageInitializer):
    def create(self):
        pass


class TestPageInitializer(TestCase):
    TITLE = "Login Screen Test Petitioner"
    FILENAME = "login-screen-test-petitioner.jpg"

    def setUp(self):
        if Collection.get_first_root_node() is None:
            Collection.add_root(name="Root")

    def test_load_image_from_images_dir_reuses_oldest_image_when_titles_are_duplicated(
        self,
    ):
        """Duplicate titles (as on dev-web) must not raise MultipleObjectsReturned."""
        oldest = Image.objects.create(title=self.TITLE, file=get_test_image_file())
        Image.objects.create(title=self.TITLE, file=get_test_image_file())

        image = _Initializer().load_image_from_images_dir(
            subdirectory="dawson", filename=self.FILENAME, title=self.TITLE
        )

        self.assertEqual(image.pk, oldest.pk)
        self.assertEqual(Image.objects.filter(title=self.TITLE).count(), 2)

    def test_load_image_from_images_dir_creates_image_when_title_is_new(self):
        image = _Initializer().load_image_from_images_dir(
            subdirectory="dawson", filename=self.FILENAME, title=self.TITLE
        )

        self.assertIsNotNone(image)
        self.assertEqual(Image.objects.filter(title=self.TITLE).count(), 1)
