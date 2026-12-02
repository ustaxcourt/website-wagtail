"""Tests for home/management/commands/preregister_users.py"""

import json
import pytest
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from home.management.commands import preregister_users as preregister_users_module
from home.management.commands.preregister_users import Command

UserModel = get_user_model()


class TestGetUsersWithRolesFromSecret:
    def _make_cmd(self):
        cmd = Command.__new__(Command)
        cmd.stdout = StringIO()
        cmd.stderr = StringIO()
        cmd.style = MagicMock()
        cmd.style.ERROR = lambda s: s
        cmd.style.SUCCESS = lambda s: s
        cmd.style.WARNING = lambda s: s
        return cmd

    def test_returns_dict_when_secret_is_dict(self):
        cmd = self._make_cmd()
        data = {"Admin": ["a@example.com"]}
        with patch(
            "home.management.commands.preregister_users.get_secret_from_aws",
            return_value=data,
        ):
            result = cmd.get_users_with_roles_from_secret()
        assert result == data

    def test_returns_dict_when_secret_is_json_string(self):
        cmd = self._make_cmd()
        data = {"Editor": ["editor@example.com"]}
        with patch(
            "home.management.commands.preregister_users.get_secret_from_aws",
            return_value=json.dumps(data),
        ):
            result = cmd.get_users_with_roles_from_secret()
        assert result == data

    def test_returns_none_when_secret_is_none(self):
        cmd = self._make_cmd()
        with patch(
            "home.management.commands.preregister_users.get_secret_from_aws",
            return_value=None,
        ):
            result = cmd.get_users_with_roles_from_secret()
        assert result is None

    def test_returns_none_when_json_invalid(self):
        cmd = self._make_cmd()
        with patch(
            "home.management.commands.preregister_users.get_secret_from_aws",
            return_value="not-json",
        ):
            result = cmd.get_users_with_roles_from_secret()
        assert result is None

    def test_returns_none_when_runtime_error(self):
        cmd = self._make_cmd()
        with patch(
            "home.management.commands.preregister_users.get_secret_from_aws",
            side_effect=RuntimeError("AWS fail"),
        ):
            result = cmd.get_users_with_roles_from_secret()
        assert result is None

    def test_returns_none_when_unexpected_type(self):
        cmd = self._make_cmd()
        with patch(
            "home.management.commands.preregister_users.get_secret_from_aws",
            return_value=12345,
        ):
            result = cmd.get_users_with_roles_from_secret()
        assert result is None


@pytest.mark.django_db
class TestPreregisterUsersHandle:
    def _run(self, secret_data):
        cmd = Command()
        cmd.stdout = StringIO()
        cmd.stderr = StringIO()
        with patch(
            "home.management.commands.preregister_users.get_secret_from_aws",
            return_value=secret_data,
        ):
            cmd.handle()

    def test_handle_with_none_secret_does_not_crash(self):
        self._run(None)

    def test_handle_with_valid_data_creates_users(self):
        Group.objects.get_or_create(name="Editor")
        from django.contrib.auth.models import User

        self._run({"Editor": ["newuser@example.com"]})
        assert User.objects.filter(email="newuser@example.com").exists()

    def test_handle_skips_existing_users_with_usable_passwords(self):
        from django.contrib.auth.models import User

        User.objects.create_user(
            username="existinguser",
            email="existing@example.com",
            password="password",
        )
        Group.objects.get_or_create(name="Editor")
        self._run({"Editor": ["existing@example.com"]})
        # Should not raise, just skip

    def test_handle_with_nonexistent_group(self):
        # Group doesn't exist — should handle gracefully
        self._run({"NonExistentGroup": ["user@example.com"]})


class TestGetUsersWithRolesFromSecretExtra:
    def _make_cmd(self):
        cmd = Command.__new__(Command)
        cmd.stdout = StringIO()
        cmd.stderr = StringIO()
        cmd.style = SimpleNamespace(
            ERROR=lambda value: value, WARNING=lambda value: value
        )
        return cmd

    def test_returns_none_when_json_contains_non_dictionary(self):
        cmd = self._make_cmd()
        with patch(
            "home.management.commands.preregister_users.get_secret_from_aws",
            return_value=json.dumps(["not", "a", "mapping"]),
        ):
            assert cmd.get_users_with_roles_from_secret() is None

    def test_returns_none_when_secret_utility_raises_unexpected_exception(self):
        cmd = self._make_cmd()
        with patch(
            "home.management.commands.preregister_users.get_secret_from_aws",
            side_effect=ValueError("unexpected failure"),
        ):
            assert cmd.get_users_with_roles_from_secret() is None


class TestPreregisterUsersHandleBranches:
    @staticmethod
    def _make_cmd(user_data):
        cmd = Command.__new__(Command)
        cmd.stdout = StringIO()
        cmd.stderr = StringIO()
        cmd.style = SimpleNamespace(
            ERROR=lambda value: value,
            SUCCESS=lambda value: value,
            WARNING=lambda value: value,
            NOTICE=lambda value: value,
        )
        cmd.get_users_with_roles_from_secret = MagicMock(return_value=user_data)
        return cmd

    @staticmethod
    def _make_user(
        *,
        username="user@example.com",
        email="user@example.com",
        first_name="",
        last_name="",
        is_staff=False,
        is_superuser=False,
        current_groups=(),
    ):
        user = SimpleNamespace(
            pk=1,
            username=username,
            email=email,
            first_name=first_name,
            last_name=last_name,
            is_staff=is_staff,
            is_superuser=is_superuser,
            groups=MagicMock(),
            save=MagicMock(),
            set_unusable_password=MagicMock(),
        )
        user.groups.values_list.return_value = list(current_groups)
        return user

    def test_handle_warns_when_email_username_setting_is_disabled(self):
        cmd = self._make_cmd(None)
        with patch.object(
            preregister_users_module.settings,
            "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
            False,
            create=True,
        ):
            cmd.handle()

        assert "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL" in cmd.stdout.getvalue()
        assert "Aborting" in cmd.stderr.getvalue()

    def test_handle_returns_for_empty_roles(self):
        cmd = self._make_cmd({})
        with patch.object(
            preregister_users_module.settings,
            "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
            True,
            create=True,
        ):
            cmd.handle()

        assert "No user roles found" in cmd.stdout.getvalue()

    def test_handle_validates_data_and_creates_normalized_user(self):
        cmd = self._make_cmd(
            {
                None: ["ignored@example.com"],
                " ": ["ignored@example.com"],
                "Wrong Format": "not-a-list",
                "Editor": [None, " ", " User@Example.COM "],
                "Auditor": ["user@example.com"],
            }
        )
        user = self._make_user(is_superuser=True)
        user_model = SimpleNamespace(
            DoesNotExist=UserModel.DoesNotExist,
            MultipleObjectsReturned=UserModel.MultipleObjectsReturned,
            objects=MagicMock(),
        )
        user_model.objects.get.side_effect = [
            UserModel.DoesNotExist,
            UserModel.DoesNotExist,
        ]
        user_model.objects.create_user.return_value = user
        first_group = MagicMock()
        second_group = MagicMock()
        with (
            patch.object(preregister_users_module, "User", user_model),
            patch.object(
                preregister_users_module.Group.objects,
                "get_or_create",
                side_effect=[(first_group, True), (second_group, False)],
            ) as get_or_create,
            patch.object(
                preregister_users_module.settings,
                "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
                True,
                create=True,
            ),
        ):
            cmd.handle()

        user_model.objects.create_user.assert_called_once_with(
            username="user@example.com",
            email="user@example.com",
            first_name="",
            last_name="",
        )
        user.set_unusable_password.assert_called_once()
        assert user.is_staff is True
        assert user.is_superuser is False
        user.save.assert_called_once()
        assert get_or_create.call_count == 2
        assert user.groups.add.call_count == 2
        assert "Skipping invalid role name" in cmd.stderr.getvalue()
        assert "not a list of emails" in cmd.stderr.getvalue()
        assert "non-string item" in cmd.stderr.getvalue()
        assert "Skipping empty email entry" in cmd.stderr.getvalue()

    def test_handle_skips_user_when_email_username_collides(self):
        cmd = self._make_cmd({"Editor": ["user@example.com"]})
        user = self._make_user(username="legacy")
        user_model = SimpleNamespace(
            DoesNotExist=UserModel.DoesNotExist,
            MultipleObjectsReturned=UserModel.MultipleObjectsReturned,
            objects=MagicMock(),
        )
        user_model.objects.get.return_value = user
        user_model.objects.filter.return_value.exclude.return_value.exists.return_value = True
        with (
            patch.object(preregister_users_module, "User", user_model),
            patch.object(cmd, "assign_groups") as assign_groups,
            patch.object(
                preregister_users_module.settings,
                "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
                True,
                create=True,
            ),
        ):
            cmd.handle()

        assert user.username == "legacy"
        user.save.assert_not_called()
        assign_groups.assert_not_called()
        assert "Cannot update username" in cmd.stderr.getvalue()

    def test_handle_updates_existing_user_and_assigns_new_username(self):
        cmd = self._make_cmd({"Editor": ["user@example.com"]})
        user = self._make_user(
            username="legacy",
            first_name="Old",
            last_name="Name",
            current_groups=("Editor", "OldRole"),
        )
        user_model = SimpleNamespace(
            DoesNotExist=UserModel.DoesNotExist,
            MultipleObjectsReturned=UserModel.MultipleObjectsReturned,
            objects=MagicMock(),
        )
        user_model.objects.get.return_value = user
        user_model.objects.filter.return_value.exclude.return_value.exists.return_value = False
        old_group = MagicMock()
        with (
            patch.object(preregister_users_module, "User", user_model),
            patch.object(
                preregister_users_module.Group.objects,
                "get",
                return_value=old_group,
            ) as get_group,
            patch.object(
                preregister_users_module.settings,
                "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
                True,
                create=True,
            ),
        ):
            cmd.handle()

        assert user.username == "user@example.com"
        assert user.first_name == ""
        assert user.last_name == ""
        user.save.assert_called_once()
        user.groups.remove.assert_called_once_with(old_group)
        get_group.assert_called_once_with(name="OldRole")

    def test_handle_finds_user_by_username_and_updates_email(self):
        cmd = self._make_cmd({"Editor": ["user@example.com"]})
        user = self._make_user(
            username="user@example.com",
            email="old@example.com",
            first_name="Old",
        )
        user_model = SimpleNamespace(
            DoesNotExist=UserModel.DoesNotExist,
            MultipleObjectsReturned=UserModel.MultipleObjectsReturned,
            objects=MagicMock(),
        )
        user_model.objects.get.side_effect = [UserModel.DoesNotExist, user]
        with (
            patch.object(preregister_users_module, "User", user_model),
            patch.object(
                preregister_users_module.Group.objects,
                "get_or_create",
                return_value=(MagicMock(), False),
            ),
            patch.object(
                preregister_users_module.settings,
                "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
                True,
                create=True,
            ),
        ):
            cmd.handle()

        assert user.email == "user@example.com"
        assert user.first_name == ""
        user.save.assert_called_once()

    @pytest.mark.parametrize(
        ("lookup_error", "message"),
        [
            (
                UserModel.MultipleObjectsReturned,
                "Multiple users found with email",
            ),
            (RuntimeError, "An unexpected error occurred looking for user"),
        ],
    )
    def test_handle_skips_users_with_lookup_errors(self, lookup_error, message):
        cmd = self._make_cmd({"Editor": ["user@example.com"]})
        user_model = SimpleNamespace(
            DoesNotExist=UserModel.DoesNotExist,
            MultipleObjectsReturned=UserModel.MultipleObjectsReturned,
            objects=MagicMock(),
        )
        user_model.objects.get.side_effect = lookup_error("lookup failed")
        with (
            patch.object(preregister_users_module, "User", user_model),
            patch.object(cmd, "assign_groups") as assign_groups,
            patch.object(
                preregister_users_module.settings,
                "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
                True,
                create=True,
            ),
        ):
            cmd.handle()

        assign_groups.assert_not_called()
        assert message in cmd.stderr.getvalue()

    def test_handle_continues_when_user_creation_fails(self):
        cmd = self._make_cmd({"Editor": ["user@example.com"]})
        user_model = SimpleNamespace(
            DoesNotExist=UserModel.DoesNotExist,
            MultipleObjectsReturned=UserModel.MultipleObjectsReturned,
            objects=MagicMock(),
        )
        user_model.objects.get.side_effect = [
            UserModel.DoesNotExist,
            UserModel.DoesNotExist,
        ]
        user_model.objects.create_user.side_effect = RuntimeError("create failed")
        with (
            patch.object(preregister_users_module, "User", user_model),
            patch.object(cmd, "assign_groups") as assign_groups,
            patch.object(
                preregister_users_module.settings,
                "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
                True,
                create=True,
            ),
        ):
            cmd.handle()

        assign_groups.assert_not_called()
        assert "Error creating user" in cmd.stderr.getvalue()

    def test_handle_skips_group_assignment_when_user_save_fails(self):
        cmd = self._make_cmd({"Editor": ["user@example.com"]})
        user = self._make_user(first_name="Old")
        user.save.side_effect = RuntimeError("save failed")
        user_model = SimpleNamespace(
            DoesNotExist=UserModel.DoesNotExist,
            MultipleObjectsReturned=UserModel.MultipleObjectsReturned,
            objects=MagicMock(),
        )
        user_model.objects.get.return_value = user
        with (
            patch.object(preregister_users_module, "User", user_model),
            patch.object(cmd, "assign_groups") as assign_groups,
            patch.object(
                preregister_users_module.settings,
                "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
                True,
                create=True,
            ),
        ):
            cmd.handle()

        assign_groups.assert_not_called()
        assert "Error saving updates" in cmd.stderr.getvalue()

    def test_handle_skips_falsey_user_objects(self):
        class FalseyUser:
            def __init__(self, username):
                self.username = username

            def __bool__(self):
                return False

        cmd = self._make_cmd({"Editor": ["first@example.com", "second@example.com"]})
        user_model = SimpleNamespace(
            DoesNotExist=UserModel.DoesNotExist,
            MultipleObjectsReturned=UserModel.MultipleObjectsReturned,
            objects=MagicMock(),
        )
        user_model.objects.get.side_effect = [
            FalseyUser("first@example.com"),
            FalseyUser("second@example.com"),
        ]
        with (
            patch.object(preregister_users_module, "User", user_model),
            patch.object(cmd, "assign_groups") as assign_groups,
            patch.object(
                preregister_users_module.settings,
                "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
                True,
                create=True,
            ),
        ):
            cmd.handle()

        assert user_model.objects.get.call_count == 2
        assign_groups.assert_not_called()

    def test_handle_does_not_save_when_existing_user_needs_no_updates(self):
        cmd = self._make_cmd({"Editor": ["user@example.com"]})
        user = self._make_user(is_staff=True)
        user_model = SimpleNamespace(
            DoesNotExist=UserModel.DoesNotExist,
            MultipleObjectsReturned=UserModel.MultipleObjectsReturned,
            objects=MagicMock(),
        )
        user_model.objects.get.return_value = user
        with (
            patch.object(preregister_users_module, "User", user_model),
            patch.object(
                preregister_users_module.Group.objects,
                "get_or_create",
                return_value=(MagicMock(), False),
            ),
            patch.object(
                preregister_users_module.settings,
                "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
                True,
                create=True,
            ),
        ):
            cmd.handle()

        user.save.assert_not_called()
        user.groups.add.assert_called_once()

    def test_handle_processes_multiple_existing_users(self):
        cmd = self._make_cmd({"Editor": ["first@example.com", "second@example.com"]})
        users = [
            self._make_user(
                username="first@example.com", email="first@example.com", is_staff=True
            ),
            self._make_user(
                username="second@example.com", email="second@example.com", is_staff=True
            ),
        ]
        user_model = SimpleNamespace(
            DoesNotExist=UserModel.DoesNotExist,
            MultipleObjectsReturned=UserModel.MultipleObjectsReturned,
            objects=MagicMock(),
        )
        user_model.objects.get.side_effect = users
        with (
            patch.object(preregister_users_module, "User", user_model),
            patch.object(
                preregister_users_module.Group.objects,
                "get_or_create",
                side_effect=[(MagicMock(), False), (MagicMock(), False)],
            ),
            patch.object(
                preregister_users_module.settings,
                "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
                True,
                create=True,
            ),
        ):
            cmd.handle()

        assert user_model.objects.get.call_count == 2
        for user in users:
            user.save.assert_not_called()
            user.groups.add.assert_called_once()

    def test_handle_username_lookup_skips_email_update_when_email_matches(self):
        cmd = self._make_cmd({"Editor": ["user@example.com"]})
        user = self._make_user(
            username="user@example.com",
            email="USER@example.com",
            is_staff=True,
        )
        user_model = SimpleNamespace(
            DoesNotExist=UserModel.DoesNotExist,
            MultipleObjectsReturned=UserModel.MultipleObjectsReturned,
            objects=MagicMock(),
        )
        user_model.objects.get.side_effect = [UserModel.DoesNotExist, user]
        with (
            patch.object(preregister_users_module, "User", user_model),
            patch.object(
                preregister_users_module.Group.objects,
                "get_or_create",
                return_value=(MagicMock(), False),
            ),
            patch.object(
                preregister_users_module.settings,
                "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
                True,
                create=True,
            ),
        ):
            cmd.handle()

        assert user.email == "USER@example.com"
        user.save.assert_not_called()
        user.groups.add.assert_called_once()

    @pytest.mark.parametrize("is_superuser", [True, False])
    def test_handle_preserves_users_with_no_roles(self, is_superuser):
        class NoRoleSet(set):
            def add(self, value):
                pass

        cmd = self._make_cmd({"Editor": ["user@example.com"]})
        user = self._make_user(is_staff=True, is_superuser=is_superuser)
        user.groups.exists.return_value = False
        user_model = SimpleNamespace(
            DoesNotExist=UserModel.DoesNotExist,
            MultipleObjectsReturned=UserModel.MultipleObjectsReturned,
            objects=MagicMock(),
        )
        user_model.objects.get.return_value = user
        with (
            patch.object(preregister_users_module, "User", user_model),
            patch.object(preregister_users_module, "set", NoRoleSet, create=True),
            patch.object(
                preregister_users_module.settings,
                "SOCIAL_AUTH_USERNAME_IS_FULL_EMAIL",
                True,
                create=True,
            ),
        ):
            cmd.handle()

        assert user.is_staff is True
        assert user.is_superuser is is_superuser
        user.save.assert_not_called()


class TestAssignGroups:
    def _make_cmd(self):
        cmd = Command.__new__(Command)
        cmd.stdout = StringIO()
        cmd.stderr = StringIO()
        cmd.style = SimpleNamespace(
            ERROR=lambda value: value,
            SUCCESS=lambda value: value,
            WARNING=lambda value: value,
            NOTICE=lambda value: value,
        )
        return cmd

    @staticmethod
    def _make_user(current_groups=()):
        user = SimpleNamespace(username="user@example.com", groups=MagicMock())
        user.groups.values_list.return_value = list(current_groups)
        return user

    def test_assign_groups_rejects_non_list_role_names(self):
        cmd = self._make_cmd()
        user = self._make_user()

        cmd.assign_groups(user, "Editor")

        assert "role_names is not a list" in cmd.stderr.getvalue()
        user.groups.values_list.assert_not_called()

    @pytest.mark.parametrize(("created", "expected"), [(True, 1), (False, 1)])
    def test_assign_groups_adds_roles(self, created, expected):
        cmd = self._make_cmd()
        user = self._make_user()
        group = MagicMock()
        with patch.object(
            preregister_users_module.Group.objects,
            "get_or_create",
            return_value=(group, created),
        ) as get_or_create:
            cmd.assign_groups(user, ["Editor"])

        assert user.groups.add.call_count == expected
        get_or_create.assert_called_once_with(name="Editor")

    def test_assign_groups_catches_group_add_error(self):
        cmd = self._make_cmd()
        user = self._make_user()
        user.groups.add.side_effect = RuntimeError("add failed")
        with patch.object(
            preregister_users_module.Group.objects,
            "get_or_create",
            return_value=(MagicMock(), False),
        ):
            cmd.assign_groups(user, ["Editor"])

        assert "Error adding user" in cmd.stderr.getvalue()

    def test_assign_groups_removes_old_group(self):
        cmd = self._make_cmd()
        user = self._make_user(current_groups=("OldRole",))
        old_group = MagicMock()
        with patch.object(
            preregister_users_module.Group.objects, "get", return_value=old_group
        ) as get_group:
            cmd.assign_groups(user, [])

        get_group.assert_called_once_with(name="OldRole")
        user.groups.remove.assert_called_once_with(old_group)

    def test_assign_groups_handles_missing_group_during_removal(self):
        cmd = self._make_cmd()
        user = self._make_user(current_groups=("DeletedRole",))
        with patch.object(
            preregister_users_module.Group.objects,
            "get",
            side_effect=Group.DoesNotExist,
        ):
            cmd.assign_groups(user, [])

        assert "Attempted to remove user" in cmd.stderr.getvalue()

    def test_assign_groups_handles_unexpected_group_removal_error(self):
        cmd = self._make_cmd()
        user = self._make_user(current_groups=("OldRole",))
        with patch.object(
            preregister_users_module.Group.objects,
            "get",
            side_effect=RuntimeError("remove failed"),
        ):
            cmd.assign_groups(user, [])

        assert "Error removing user" in cmd.stderr.getvalue()
