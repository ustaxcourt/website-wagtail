from abc import ABC, abstractmethod
import os
from wagtail.documents import get_document_model
from wagtail.models import Collection, CollectionViewRestriction
from wagtail.images import get_image_model
from django.core.files import File
from django.conf import settings
from django.utils.text import get_valid_filename
from home.utils.document_collection_and_tag_assignment import get_tags_for_document
from home.utils.document_collection_and_tag_assignment import (
    get_collection_for_document,
)
from taggit.models import Tag, TaggedItem
from wagtail.models import ContentType

import logging

logger = logging.getLogger(__name__)


class PageInitializer(ABC):
    DOCUMENTS_BASE_PATH = "home/management/documents"
    IMAGES_BASE_PATH = "home/management/images"

    def __init__(self):
        pass

    @abstractmethod
    def create(self):
        pass

    def get_or_create_collection_with_login_restriction(
        self,
        collection_name: str,
        restriction_type: str = "none",  # Add restriction_type parameter
    ) -> Collection:
        """
        Ensures a collection with the given name exists, and that it is restricted
        based on the restriction_type. Returns the collection instance.
        """
        # Get the root collection (top-level)
        root_collection = Collection.get_first_root_node()

        if not collection_name:
            return root_collection

        # See if there's an existing collection by that name
        collection = Collection.objects.filter(name=collection_name).first()
        if not collection:
            # Create a new child collection under the root
            collection = root_collection.add_child(name=collection_name)

        # Ensure it has the specified restriction
        if restriction_type is None:
            restriction_type = "none"  # Set default restriction type if None

        restriction = CollectionViewRestriction.objects.filter(
            collection=collection, restriction_type=restriction_type
        )
        if not restriction.exists():
            # If there's no existing restriction, create one
            CollectionViewRestriction.objects.create(
                collection=collection,
                restriction_type=restriction_type,
            )

        return collection

    def load_document_from_documents_dir(
        self, subdirectory, filename, title, collection=None, restriction_type=None
    ):
        """
        Load a document from the documents directory and create a Wagtail Document instance.

        Args:
            subdirectory (str): Subdirectory under DOCUMENTS_BASE_PATH
            filename (str): Name of the file to load
            title (str): Title for the document.

        Returns:
            Document: The created document instance or None if file not found or already exists
        """
        if subdirectory:
            file_path = os.path.join(
                settings.BASE_DIR, self.DOCUMENTS_BASE_PATH, subdirectory, filename
            )
        else:
            file_path = os.path.join(
                settings.BASE_DIR, self.DOCUMENTS_BASE_PATH, filename
            )

        if not os.path.exists(file_path):
            logger.warning(f"Document file not found at {file_path}")
            raise FileNotFoundError(f"Document file not found: {file_path}")

        Document = get_document_model()

        wagtail_filename = get_valid_filename(filename)

        # Check if the document already exists
        if Document.objects.filter(file=f"documents/{wagtail_filename}").exists():
            logger.info(f"Document of {filename} already exists.")
            return Document.objects.get(file=f"documents/{wagtail_filename}")

        collection_obj = self.get_or_create_collection_with_login_restriction(
            collection, restriction_type
        )

        with open(file_path, "rb") as doc_file:
            document = Document(
                title=title,
                file=File(doc_file, name=filename),
                collection=collection_obj,
            )
            document.save()
            logger.debug(f"Document created: {document}")

            # assign tags to document
            document_tags = get_tags_for_document(document.title)

            doc_content_type = ContentType.objects.get(
                app_label="wagtaildocs", model="document"
            )

            for tag_name in document_tags:
                tag = Tag.objects.get(name=tag_name)
                if not TaggedItem.objects.filter(
                    tag_id=tag.pk,
                    object_id=document.pk,
                    content_type_id=doc_content_type.pk,
                ).exists():
                    TaggedItem.objects.create(
                        tag_id=tag.pk,
                        object_id=document.pk,
                        content_type_id=doc_content_type.pk,
                    )

            # assign collection
            collection_name = get_collection_for_document(document.title, document_tags)
            if collection_name:
                try:
                    collection = Collection.objects.get(name=collection_name)
                    document.collection = collection
                    document.save()
                except Collection.DoesNotExist:
                    logger.warning(
                        f"Collection '{collection_name}' not found for document '{document.title}'"
                    )
            return document

    def load_image_from_images_dir(self, subdirectory, filename, title=None):
        """
        Load an image from the images directory and create a Wagtail Image instance.

        Args:
            subdirectory (str): Subdirectory under IMAGES_BASE_PATH
            filename (str): Name of the file to load
            title (str, optional): Title for the image. If None, uses filename without extension

        Returns:
            Image: The created image instance or None if file not found
        """
        file_path = os.path.join(
            settings.BASE_DIR, self.IMAGES_BASE_PATH, subdirectory, filename
        )

        if not os.path.exists(file_path):
            logger.warning(f"Image file not found at {file_path}")
            return None

        if title is None:
            # Use filename without extension as title
            title = os.path.splitext(filename)[0].replace("_", " ")

        Image = get_image_model()
        # Titles aren't unique, so more than one image can share this title;
        # reuse the oldest one instead of raising MultipleObjectsReturned.
        existing_image = Image.objects.filter(title=title).order_by("pk").first()
        if existing_image:
            logger.warning(
                f"Image file already exists: {filename}. Choose a different file or title."
            )
            return existing_image

        with open(file_path, "rb") as image_file:
            image = Image(
                title=title,
                file=File(image_file, name=filename),
            )
            image.save()
            logger.debug(f"Image created: {image}")
            return image
