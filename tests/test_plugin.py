"""Regression tests for current Hermes plugin packaging and registration."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any, Callable

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_PATH = REPOSITORY_ROOT / "plugins" / "skill-factory" / "__init__.py"


def _load_plugin() -> Any:
    spec = importlib.util.spec_from_file_location("skill_factory_plugin", PLUGIN_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load Skill Factory plugin")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeContext:
    def __init__(self) -> None:
        self.commands: dict[str, dict[str, Any]] = {}
        self.hooks: dict[str, Callable[..., Any]] = {}
        self.injected: list[tuple[str, str]] = []
        self.tools: dict[str, dict[str, Any]] = {}

    def register_command(
        self,
        name: str,
        handler: Callable[[str], str],
        description: str = "",
        args_hint: str = "",
    ) -> None:
        self.commands[name] = {
            "handler": handler,
            "description": description,
            "args_hint": args_hint,
        }

    def register_hook(self, name: str, handler: Callable[..., Any]) -> None:
        self.hooks[name] = handler

    def register_tool(
        self,
        name: str,
        toolset: str,
        schema: dict[str, Any],
        handler: Callable[..., str],
        description: str = "",
    ) -> None:
        self.tools[name] = {
            "toolset": toolset,
            "schema": schema,
            "handler": handler,
            "description": description,
        }

    def inject_message(self, content: str, role: str = "user") -> bool:
        self.injected.append((content, role))
        return True


class SkillFactoryPluginTest(unittest.TestCase):
    def setUp(self) -> None:
        self.plugin = _load_plugin()
        self.plugin._tracker = self.plugin.SessionTracker()

    def test_registers_current_command_and_hook_api(self) -> None:
        context = FakeContext()

        self.plugin.register(context)

        self.assertEqual(set(context.commands), {"skill-factory"})
        self.assertEqual(set(context.hooks), {"post_tool_call"})
        self.assertEqual(set(context.tools), {self.plugin.PROPOSAL_TOOL_NAME})

        context.hooks["post_tool_call"](
            tool_name="terminal",
            args={"command": "true", "secret": "not retained"},
            result="ok",
        )
        status = context.commands["skill-factory"]["handler"]("status")
        self.assertIn("Events tracked: 2", status)
        self.assertNotIn("not retained", repr(self.plugin._tracker.events))

    def test_propose_uses_supported_message_injection(self) -> None:
        context = FakeContext()
        self.plugin.register(context)

        result = context.commands["skill-factory"]["handler"]("propose")

        self.assertIn("queued", result)
        self.assertEqual(len(context.injected), 1)
        self.assertEqual(context.injected[0][1], "user")
        self.assertIn(self.plugin.PROPOSAL_TOOL_NAME, context.injected[0][0])

    def test_generated_plugin_is_discoverable_package(self) -> None:
        context = FakeContext()
        self.plugin.register(context)

        with tempfile.TemporaryDirectory() as temporary_directory:
            hermes_home = Path(temporary_directory)
            self.plugin.SKILLS_DIR = hermes_home / "skills"
            self.plugin.PLUGINS_DIR = hermes_home / "plugins"
            queued = context.tools[self.plugin.PROPOSAL_TOOL_NAME]["handler"](
                {
                    "name": "Test Workflow",
                    "category": "../../software development",
                    "description": "Run a repeatable test workflow.",
                    "steps": ["Run tests", "Inspect failures"],
                    "examples": ["python -m unittest"],
                    "tags": ["testing"],
                }
            )

            result = context.commands["skill-factory"]["handler"](
                "save Test_Workflow"
            )

            plugin_directory = hermes_home / "plugins" / "test-workflow"
            init_path = plugin_directory / "__init__.py"
            manifest_path = plugin_directory / "plugin.yaml"
            self.assertTrue(init_path.is_file())
            self.assertTrue(manifest_path.is_file())
            self.assertIn("ctx.register_command", init_path.read_text(encoding="utf-8"))
            self.assertNotIn("@hermes.command", init_path.read_text(encoding="utf-8"))
            compile(init_path.read_text(encoding="utf-8"), str(init_path), "exec")
            self.assertIn("name: test-workflow", manifest_path.read_text(encoding="utf-8"))
            self.assertIn('"queued": true', queued)
            self.assertIn("saved", result)
            self.assertEqual(self.plugin._tracker.proposal_queue, [])
            self.assertIsNone(self.plugin._tracker.last_proposal)
            self.assertTrue(
                (hermes_home / "skills" / "software-development" / "test-workflow" / "SKILL.md").is_file()
            )

    def test_rejects_incomplete_proposal(self) -> None:
        context = FakeContext()
        self.plugin.register(context)

        result = context.tools[self.plugin.PROPOSAL_TOOL_NAME]["handler"](
            {"name": "Missing Steps", "description": "Incomplete proposal."}
        )

        self.assertIn('"ok": false', result)
        self.assertEqual(self.plugin._tracker.proposal_queue, [])
        self.assertIsNone(self.plugin._tracker.last_proposal)

    def test_installer_copies_plugin_package_from_any_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary_path = Path(temporary_directory)
            hermes_home = temporary_path / "hermes"
            hermes_home.mkdir()
            environment = {
                "HERMES_DIR": str(hermes_home),
                "PATH": os.environ.get("PATH", ""),
            }

            subprocess.run(
                ["bash", str(REPOSITORY_ROOT / "install.sh")],
                cwd=temporary_path,
                env=environment,
                check=True,
                capture_output=True,
                text=True,
            )

            plugin_directory = hermes_home / "plugins" / "skill-factory"
            self.assertTrue((plugin_directory / "__init__.py").is_file())
            self.assertTrue((plugin_directory / "plugin.yaml").is_file())
            self.assertFalse((hermes_home / "plugins" / "skill_factory.py").exists())

    def test_hermes_tweet_example_includes_its_local_resources(self) -> None:
        example_directory = (
            REPOSITORY_ROOT / "examples" / "generated" / "hermes-tweet"
        )
        skill = (example_directory / "SKILL.md").read_text(encoding="utf-8")

        self.assertIn("version: 0.1.11", skill)
        self.assertIn("Not affiliated with X Corp.", skill)
        self.assertTrue(
            (example_directory / "references" / "endpoint-contract.md").is_file()
        )
        self.assertTrue((example_directory / "skill-card.md").is_file())


if __name__ == "__main__":
    unittest.main()
