from unittest import mock

from django.test import SimpleTestCase, override_settings

from home.management.commands import update_pages


class FakeInitializer:
    runs = 0

    def run(self):
        FakeInitializer.runs += 1


class SandboxFakeFixup(FakeInitializer):
    pass


class TestSandboxGating(SimpleTestCase):
    def setUp(self):
        FakeInitializer.runs = 0

    def _handle(self):
        command = update_pages.Command()
        with (
            mock.patch.object(
                update_pages,
                "pages_to_update",
                [FakeInitializer, SandboxFakeFixup],
            ),
            mock.patch.object(update_pages, "create_file_hash_for_documents"),
            mock.patch.object(update_pages, "create_file_hash_for_images"),
        ):
            command.handle()

    def test_all_sandbox_fixups_are_recognised(self):
        sandbox_classes = [
            cls
            for cls in update_pages.pages_to_update
            if cls.__name__.startswith("Sandbox")
        ]
        self.assertTrue(sandbox_classes)
        for cls in sandbox_classes:
            self.assertTrue(update_pages.is_sandbox_only(cls))
        self.assertFalse(update_pages.is_sandbox_only(FakeInitializer))

    @override_settings(ENVIRONMENT="sandbox")
    def test_sandbox_runs_sandbox_fixups(self):
        self._handle()
        self.assertEqual(FakeInitializer.runs, 2)

    def test_other_environments_skip_sandbox_fixups(self):
        for environment in ("local", "dev", "qa", "train", "production"):
            with self.subTest(environment=environment):
                FakeInitializer.runs = 0
                with override_settings(ENVIRONMENT=environment):
                    self._handle()
                self.assertEqual(FakeInitializer.runs, 1)
