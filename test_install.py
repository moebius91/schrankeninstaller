import contextlib
import base64
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import install


class BootstrapTest(unittest.TestCase):
    def test_terminal_check_update_reports_latest_without_refreshing_or_preparing(self):
        tag = "v1.28.0"
        manifest = {"release": tag, "api_major": 2,
                    "versions": {"schrankeneinausfahrt": "3.20.0", "schrankenserver": "2.23.1"},
                    "tags": {"schrankeneinausfahrt": "v3.20.0"},
                    "commits": {"schrankeneinausfahrt": "a" * 40}}
        contents = {"encoding": "base64", "content": base64.b64encode(json.dumps(manifest).encode()).decode()}
        for current, expected in (("3.19.0", "Update verfügbar"), ("3.20.0", "Aktuell"),
                                  ("3.21.0", "Installierter Stand ist neuer")):
            output = io.StringIO()
            with self.subTest(current=current), patch.object(install, "installed_terminal_version", return_value=current), \
                    patch.object(install, "stored_token", return_value="fixture"), \
                    patch.object(install, "published_release_tags", return_value=[tag]), \
                    patch.object(install, "tagged_commit", return_value="b" * 40), \
                    patch.object(install, "api_json", return_value=contents), \
                    patch.object(install, "public_versions", return_value={(1, 5, 0): ("c" * 40, "refs/tags/v1.5.0")}), \
                    patch.object(install, "refresh_public_installer") as refresh, \
                    patch.object(install, "terminal_installer") as activate, \
                    patch.object(install, "save_token") as save, contextlib.redirect_stdout(output):
                install.main("terminal", ["--check-update"])
            self.assertIn(f"Terminal: installiert {current} | verfügbar 3.20.0 | {expected}", output.getvalue())
            self.assertIn("Installer: installiert 1.5.0 | verfügbar 1.5.0 | Aktuell", output.getvalue())
            refresh.assert_not_called()
            activate.assert_not_called()
            save.assert_not_called()

    def test_public_checkout_updates_in_place_to_newer_annotated_tag(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            source = root / "source"
            checkout = root / "checkout"
            subprocess.run(["git", "init", "-q", source], check=True)

            def commit_version(value):
                (source / "VERSION").write_text(value + "\n")
                subprocess.run(["git", "-C", source, "add", "VERSION"], check=True)
                git = ["git", "-C", source, "-c", "user.name=Installer Test", "-c", "user.email=test@example.invalid"]
                subprocess.run([*git, "commit", "-qm", value], check=True)
                subprocess.run([*git, "tag", "-am", value, f"v{value}"], check=True)

            commit_version("1.2.0")
            url = source.as_uri()
            subprocess.run(["git", "clone", "-q", "--depth", "1", url, checkout], check=True)
            commit_version("1.2.1")
            with patch.object(install, "PUBLIC_URL", url), contextlib.redirect_stdout(io.StringIO()):
                self.assertTrue(install.refresh_public_installer(checkout))
                self.assertFalse(install.refresh_public_installer(checkout))
            self.assertEqual((checkout / "VERSION").read_text().strip(), "1.2.1")

    def test_terminal_command_dispatch_uses_same_flags_and_target(self):
        with patch.object(install, "refresh_public_installer", return_value=False), \
                patch.object(install, "terminal_installer") as terminal:
            install.main("terminal", ["--prepare-update", "--target", "v1.26.0"])
            terminal.assert_called_once_with("2", "v1.26.0", service_confirmed=False)
        with patch.object(install, "refresh_public_installer", return_value=True), \
                patch.object(install.os, "execv", side_effect=SystemExit(0)) as restart:
            with self.assertRaises(SystemExit):
                install.main("terminal", ["--apply-update"])
            self.assertEqual(restart.call_args.args[1][-1], "--apply-update")

    def test_service_update_requires_explicit_target_and_passes_confirmation(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            install.main("terminal", ["--apply-update", "--service-confirmed"])
        with patch.object(install, "refresh_public_installer", return_value=False), \
                patch.object(install, "terminal_installer") as terminal:
            install.main("terminal", ["--apply-update", "--target", "v1.34.0", "--service-confirmed"])
            terminal.assert_called_once_with("3", "v1.34.0", service_confirmed=True)

    def test_public_terminal_command_dispatches_planned_update_and_status(self):
        with tempfile.TemporaryDirectory() as work:
            directory = Path(work)
            helper = directory / "service-helper"
            helper.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
            helper.chmod(0o755)
            wrapper = directory / "schrankenanlage"
            wrapper.write_text((Path(install.__file__).parent / "terminal-command.sh").read_text().replace(
                "/usr/local/sbin/schranken-service-control", str(helper)))
            for args, expected in ((["--schedule-update"], ["schedule"]),
                                   (["--schedule-update", "--target", "v1.36.0"], ["schedule", "--target", "v1.36.0"]),
                                   (["--update-status"], ["status", "terminal"])):
                self.assertEqual(expected, subprocess.check_output(["bash", wrapper, *args], text=True).splitlines())

    def test_free_component_selection_is_canonical_and_rejects_image_without_gui(self):
        with patch("builtins.input", return_value="3 1"), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(install.select_components(), ("server", "alpr"))
        with patch("builtins.input", return_value="4"), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, "benötigt die Kassen-GUI"):
                install.select_components()

    def test_selected_install_calls_the_private_installer_with_only_selected_roles(self):
        def clone(_tag, _token, checkout):
            checkout.mkdir()
            (checkout / "install.sh").touch()
            (checkout / "runtime").mkdir()
            (checkout / "runtime/component_selection.py").touch()
            return {"schrankenserver": "2.23.1", "schrankengui": "2.20.0",
                    "schrankeneinausfahrt": "3.18.0", "setup": "1.16.0"}

        with (
            patch.object(os, "geteuid", return_value=0),
            patch.object(install, "stored_token", return_value="fixture"),
            patch.object(install, "select_release", return_value="v1.25.0"),
            patch.object(install, "checkout_release", side_effect=clone),
            patch("builtins.input", side_effect=["3", "1 3", "ja"]),
            contextlib.redirect_stdout(io.StringIO()),
            patch.object(install, "save_token"),
            patch.object(subprocess, "run") as run,
        ):
            install.install()
        self.assertEqual(run.call_args.args[0][-2:], ["--components", "server,alpr"])

    def test_terminal_checkout_is_pinned_to_the_manifest_commit(self):
        manifest = {"api_major": 2, "versions": {"schrankeneinausfahrt": "3.18.0"},
                    "tags": {"schrankeneinausfahrt": "v3.18.0"},
                    "commits": {"schrankeneinausfahrt": "a" * 40}}
        with tempfile.TemporaryDirectory() as work:
            package = Path(work) / "terminal"
            with patch.object(install, "checkout_tag", side_effect=lambda *args: package.mkdir()) as checkout:
                entry = install.checkout_terminal(manifest, "fixture", package)
            checkout.assert_called_once_with("v3.18.0", "fixture", package,
                                             install.TERMINAL_REPOSITORY, "a" * 40)
            self.assertEqual(entry, package / "install/install.sh")
            self.assertIn("a" * 40, (package / "build-info.json").read_text())
        manifest["tags"]["schrankeneinausfahrt"] = "v3.18.1"
        with self.assertRaisesRegex(ValueError, "stabilen Terminal-Tag"):
            install.checkout_terminal(manifest, "fixture", Path("/unused"))

    def test_selects_highest_stable_release_as_default(self):
        release = {"draft": False, "prerelease": False}
        output = io.StringIO()
        with patch.object(install, "api_json", side_effect=[
            {**release, "tag_name": "v1.24.0"},
            [{**release, "tag_name": "v1.24.10"}, {**release, "tag_name": "v1.99.0", "prerelease": True}],
        ]), patch("builtins.input", return_value="") as prompt, contextlib.redirect_stdout(output):
            self.assertEqual(install.select_release("fixture"), "v1.24.10")
        self.assertIn("Verfügbare Anlagenversionen: v1.24.10", output.getvalue())
        prompt.assert_called_once_with("Gewünschte Anlagenversion [v1.24.10, q zum Abbrechen]: ")

    def test_terminal_menu_can_quit_before_github_access_or_activation(self):
        output = io.StringIO()
        with patch.object(install, "installed_terminal_version", return_value="3.16.0"), \
                patch.object(install, "terminal_token") as token, patch.object(subprocess, "run") as run, \
                patch("builtins.input", return_value="q") as prompt, contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit) as result:
                install.run_terminal_menu()
        self.assertEqual(result.exception.code, 0)
        prompt.assert_called_once_with("Auswahl [1, q zum Abbrechen]: ")
        self.assertIn("Installer beendet.", output.getvalue())
        token.assert_not_called()
        run.assert_not_called()

    def test_checkout_rejects_mismatched_commit(self):
        release = {"tag": "v1.24.0", "object": {"type": "commit", "sha": "a" * 40}}
        reference = {"object": {"type": "tag", "sha": "b" * 40}}
        with tempfile.TemporaryDirectory() as work, patch.object(
            install, "api_json", side_effect=[reference, release]
        ), patch.object(subprocess, "run") as git, patch.object(subprocess, "check_output", return_value="c" * 40):
            with self.assertRaisesRegex(ValueError, "ausgecheckte Commit"):
                install.checkout_release("v1.24.0", "fixture", Path(work) / "checkout")
        self.assertNotIn("fixture", " ".join(map(str, git.call_args.args[0])))

    def test_token_is_private_and_existing_token_is_preserved(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "private" / "github-token"
            install.save_token(path, "fixture")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.read_text().strip(), "fixture")
            with patch.object(os, "fstat", return_value=SimpleNamespace(st_uid=0, st_mode=path.stat().st_mode)):
                with self.assertRaisesRegex(ValueError, "inzwischen angelegt"):
                    install.save_token(path, "different")
                install.save_token(path, "new_token", previous_token="fixture")
            self.assertEqual(path.read_text().strip(), "new_token")
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_declined_install_does_not_save_token_or_start_private_entry(self):
        def clone(_tag, _token, checkout):
            checkout.mkdir()
            (checkout / "install.sh").touch()
            return {"schrankenserver": "2.23.1", "schrankengui": "2.20.0", "schrankeneinausfahrt": "3.18.0"}

        with (
            patch.object(os, "geteuid", return_value=0),
            patch.object(Path, "exists", return_value=False),
            patch.object(install, "stored_token", return_value="fixture"),
            patch.object(install, "select_release", return_value="v1.24.0"),
            patch.object(install, "checkout_release", side_effect=clone),
            patch("builtins.input", side_effect=["", "n"]),
            contextlib.redirect_stdout(io.StringIO()),
            patch.object(install, "save_token") as save,
            patch.object(subprocess, "run") as run,
        ):
            install.install()
        save.assert_not_called()
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
