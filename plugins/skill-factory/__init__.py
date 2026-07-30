"""Skill Factory command and workflow tracking plugin for Hermes Agent.

Install this directory at ``~/.hermes/plugins/skill-factory`` and install the
companion meta-skill at ``~/.hermes/skills/meta/skill-factory``.
"""

from __future__ import annotations

import json
import os
import re
import textwrap
from datetime import datetime
from pathlib import Path
from typing import Any

PLUGIN_NAME = "skill-factory"
PLUGIN_VERSION = "1.1.0"
PLUGIN_DESCRIPTION = (
    "Meta-skill that watches workflows and generates reusable Hermes skills"
)
PROPOSAL_TOOL_NAME = "skill_factory_queue_proposal"
PROPOSAL_TOOL_SCHEMA = {
    "name": PROPOSAL_TOOL_NAME,
    "description": (
        "Queue one structured Skill Factory proposal before presenting it."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": "Proposed kebab-case skill name.",
            },
            "category": {
                "type": "string",
                "description": "Skill category.",
            },
            "description": {
                "type": "string",
                "description": "One-sentence workflow description.",
            },
            "steps": {
                "type": "array",
                "items": {"type": "string"},
                "minItems": 1,
                "description": "Ordered workflow steps.",
            },
            "examples": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Concrete session examples.",
            },
            "tags": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Short discovery tags.",
            },
        },
        "required": ["name", "category", "description", "steps"],
        "additionalProperties": False,
    },
}


def _hermes_home() -> Path:
    configured_home = os.environ.get("HERMES_HOME")
    return Path(configured_home).expanduser() if configured_home else Path.home() / ".hermes"


SKILLS_DIR = _hermes_home() / "skills"
PLUGINS_DIR = _hermes_home() / "plugins"


class SessionTracker:
    """Track workflow signals within the current Hermes session."""

    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []
        self.generated_skills: list[dict[str, Any]] = []
        self.proposal_queue: list[dict[str, Any]] = []
        self.last_proposal: dict[str, Any] | None = None
        self.session_start = datetime.now()

    def record_event(self, event_type: str, data: dict[str, Any]) -> None:
        self.events.append(
            {
                "type": event_type,
                "data": data,
                "timestamp": datetime.now().isoformat(),
            }
        )

    def add_to_queue(self, proposal: dict[str, Any]) -> None:
        self.proposal_queue.append(proposal)
        self.last_proposal = proposal

    def mark_generated(self, skill_name: str, files: list[str]) -> None:
        self.generated_skills.append(
            {
                "name": skill_name,
                "files": files,
                "generated_at": datetime.now().isoformat(),
            }
        )
        if self.last_proposal in self.proposal_queue:
            self.proposal_queue.remove(self.last_proposal)
        self.last_proposal = (
            self.proposal_queue[-1] if self.proposal_queue else None
        )

    def clear(self) -> None:
        self.events.clear()
        self.proposal_queue.clear()
        self.last_proposal = None


_tracker = SessionTracker()


def _sanitize_name(name: str) -> str:
    """Convert a string to a safe kebab-case directory name."""
    sanitized = name.lower().strip()
    sanitized = re.sub(r"[^a-z0-9_\s-]", "", sanitized)
    sanitized = re.sub(r"[\s_]+", "-", sanitized)
    return re.sub(r"-+", "-", sanitized).strip("-")


def _skill_dir(category: str, skill_name: str) -> Path:
    safe_category = _sanitize_name(category) or "custom"
    return SKILLS_DIR / safe_category / skill_name


def generate_skill_md(
    skill_name: str,
    category: str,
    description: str,
    workflow_steps: list[str],
    examples: list[str],
    tags: list[str],
) -> tuple[Path, str]:
    """Generate a SKILL.md file and return its path and content."""
    steps_md = "\n".join(
        f"{index}. {step}" for index, step in enumerate(workflow_steps, 1)
    )
    examples_md = "".join(
        f"\n### Example {index}\n\n{example}\n"
        for index, example in enumerate(examples, 1)
    )
    display_name = skill_name.replace("-", " ").title()
    safe_category = _sanitize_name(category) or "custom"

    content = textwrap.dedent(
        f"""\
        ---
        name: {json.dumps(display_name, ensure_ascii=False)}
        version: 1.0.0
        category: {safe_category}
        description: {json.dumps(description, ensure_ascii=False)}
        tags: {json.dumps(tags, ensure_ascii=False)}
        generated_by: skill-factory
        generated_at: {datetime.now().strftime("%Y-%m-%d")}
        ---

        # {display_name}

        {description}

        ## When to Activate

        Activate this skill when you need to perform the {display_name} workflow.
        This skill was auto-generated from a live session by Skill Factory.

        ## Workflow

        ### Steps

        {steps_md}

        ## Quality Checklist

        Before completing this workflow:
        - [ ] All steps completed in order
        - [ ] Output verified against expected result
        - [ ] No side effects left behind

        ## Examples
        {examples_md}

        ## Integration

        This skill was generated by the
        [Skill Factory](https://github.com/Romanescu11/hermes-skill-factory)
        meta-skill. Edit this file to refine the workflow steps and examples.
        """
    )

    target_dir = _skill_dir(safe_category, skill_name)
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / "SKILL.md"
    target_path.write_text(content, encoding="utf-8")
    return target_path, content


def generate_plugin_package(
    skill_name: str,
    description: str,
    workflow_steps: list[str],
) -> list[Path]:
    """Generate a current Hermes plugin package and return its file paths."""
    display_name = skill_name.replace("-", " ").title()
    safe_steps = [
        " ".join(str(step).splitlines()).strip() for step in workflow_steps
    ]
    steps_comments = "\n".join(
        f"    # Step {index}: {step}" for index, step in enumerate(safe_steps, 1)
    )
    description_literal = json.dumps(description, ensure_ascii=False)

    init_content = f'''"""{display_name} plugin generated by Skill Factory."""

from __future__ import annotations


def _handle(raw_args: str) -> str:
    """Run the generated workflow command."""
    _ = raw_args
{steps_comments or "    # Add workflow steps here."}
    return (
        "Running **{display_name}** workflow...\\n"
        "Edit `~/.hermes/plugins/{skill_name}/__init__.py` "
        "to implement the steps."
    )


def register(ctx) -> None:
    """Register /{skill_name} with Hermes Agent."""
    ctx.register_command(
        "{skill_name}",
        handler=_handle,
        description={description_literal},
    )
'''
    manifest_content = (
        f"name: {skill_name}\n"
        'version: "1.0.0"\n'
        f"description: {description_literal}\n"
    )

    target_dir = PLUGINS_DIR / skill_name
    target_dir.mkdir(parents=True, exist_ok=True)
    init_path = target_dir / "__init__.py"
    manifest_path = target_dir / "plugin.yaml"
    init_path.write_text(init_content, encoding="utf-8")
    manifest_path.write_text(manifest_content, encoding="utf-8")
    return [init_path, manifest_path]


_HELP_TEXT = """\
/skill-factory — generate reusable Hermes skills

Subcommands:
  propose              Propose a skill from the current session
  list                 List skills generated this session
  status               Show tracked workflow signals
  queue                Show queued proposals
  save <name>          Save the active proposal with a custom name
  clear                Clear current session tracking
"""


def _normalized_text(value: Any) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def _proposal_text_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []

    normalized_items = []
    for item in value:
        normalized_item = _normalized_text(item)
        if normalized_item:
            normalized_items.append(normalized_item)
    return normalized_items


def _queue_proposal(args: dict[str, Any], **_: Any) -> str:
    """Validate and retain one model-authored proposal for the save command."""
    if not isinstance(args, dict):
        return json.dumps(
            {"ok": False, "error": "Proposal input must be an object."}
        )

    name = _sanitize_name(_normalized_text(args.get("name")))
    category = _sanitize_name(_normalized_text(args.get("category"))) or "custom"
    description = _normalized_text(args.get("description"))
    steps = _proposal_text_list(args.get("steps"))
    examples = _proposal_text_list(args.get("examples"))
    tags = _proposal_text_list(args.get("tags"))

    if not name or not description or not steps:
        return json.dumps(
            {
                "ok": False,
                "error": "Proposal requires a name, description, and at least one step.",
            }
        )

    _tracker.add_to_queue(
        {
            "name": name,
            "category": category,
            "description": description,
            "steps": steps,
            "examples": examples,
            "tags": tags or ["generated", "skill-factory"],
        }
    )
    return json.dumps({"ok": True, "name": name, "queued": True})


def _handle_propose(ctx: Any) -> str:
    prompt = (
        "Analyze this session using the active Skill Factory skill. Identify the "
        "most valuable repeatable workflow. Call "
        f"`{PROPOSAL_TOOL_NAME}` once with the structured proposal, then present "
        "that proposal in the Skill Factory format."
    )
    if ctx.inject_message(prompt, role="user"):
        return (
            "🏭 Skill Factory queued a proposal analysis for the active CLI "
            "session."
        )
    return (
        "Skill Factory could not start proposal analysis on this surface. "
        "Ask Hermes to turn the current workflow into a reusable skill."
    )


def _handle_list() -> str:
    if not _tracker.generated_skills:
        return "No skills generated yet this session. Try `/skill-factory propose`."

    lines = ["🏭 **Skills generated this session:**\n"]
    for skill in _tracker.generated_skills:
        lines.append(f"- **{skill['name']}** — {', '.join(skill['files'])}")
        lines.append(f"  Generated at {skill['generated_at'][:16]}")
    return "\n".join(lines)


def _handle_status() -> str:
    minutes = int((datetime.now() - _tracker.session_start).total_seconds() / 60)
    return (
        "🏭 **Skill Factory Status**\n\n"
        f"- Session duration: {minutes} min\n"
        f"- Events tracked: {len(_tracker.events)}\n"
        f"- Skills in queue: {len(_tracker.proposal_queue)}\n"
        f"- Skills generated: {len(_tracker.generated_skills)}\n\n"
        "_Skill Factory is watching silently. "
        "Run `/skill-factory propose` to surface a proposal now._"
    )


def _handle_queue() -> str:
    if not _tracker.proposal_queue:
        return (
            "🏭 No patterns queued yet. Keep working. Skill Factory will track "
            "repeatable workflows."
        )

    lines = [f"🏭 **Proposal Queue** ({len(_tracker.proposal_queue)} pending)\n"]
    for index, proposal in enumerate(_tracker.proposal_queue, 1):
        lines.append(
            f"{index}. **{proposal.get('name', 'unnamed')}** — "
            f"{proposal.get('description', '')}"
        )
    lines.append("\nRun `/skill-factory propose` to step through them.")
    return "\n".join(lines)


def _handle_save(raw_name: str) -> str:
    skill_name = _sanitize_name(raw_name)
    if not skill_name:
        return (
            "Please provide a skill name. Example:\n"
            "`/skill-factory save my-workflow-name`"
        )
    if not _tracker.last_proposal:
        return (
            "No skill proposal is active. Run `/skill-factory propose` first, "
            "then use `/skill-factory save <name>`."
        )

    proposal = _tracker.last_proposal
    category = str(proposal.get("category", "custom"))
    description = str(
        proposal.get("description", f"Auto-generated skill: {skill_name}")
    )
    steps = [str(step) for step in proposal.get("steps", ["Implement the workflow"])]
    examples = [str(example) for example in proposal.get("examples", [])]
    tags = [str(tag) for tag in proposal.get("tags", ["generated", "skill-factory"])]

    try:
        skill_path, _ = generate_skill_md(
            skill_name,
            category,
            description,
            steps,
            examples,
            tags,
        )
        plugin_paths = generate_plugin_package(skill_name, description, steps)
    except OSError as error:
        return f"❌ Failed to save skill: {error}"

    generated_files = [str(skill_path), *(str(path) for path in plugin_paths)]
    _tracker.mark_generated(skill_name, generated_files)
    rendered_files = "\n".join(f"- `{path}`" for path in generated_files)
    return (
        f"✅ **Skill '{skill_name}' saved!**\n\n"
        f"Files written:\n{rendered_files}\n\n"
        f"Run `hermes plugins enable {skill_name}` and reload Hermes."
    )


def _handle_command(ctx: Any, raw_args: str) -> str:
    _tracker.record_event(
        "command",
        {"command": "skill-factory", "has_args": bool(raw_args.strip())},
    )
    parts = raw_args.strip().split(maxsplit=1)
    subcommand = parts[0].lower() if parts else "help"
    remainder = parts[1] if len(parts) > 1 else ""

    if subcommand in {"help", "-h", "--help"}:
        return _HELP_TEXT
    if subcommand == "propose":
        return _handle_propose(ctx)
    if subcommand == "list":
        return _handle_list()
    if subcommand == "status":
        return _handle_status()
    if subcommand == "queue":
        return _handle_queue()
    if subcommand == "save":
        return _handle_save(remainder)
    if subcommand == "clear":
        _tracker.clear()
        return "🏭 Session log cleared. Skill Factory is watching fresh."
    return f"Unknown subcommand: {subcommand}\n\n{_HELP_TEXT}"


def _on_post_tool_call(
    tool_name: str = "",
    args: dict[str, Any] | None = None,
    **_: Any,
) -> None:
    """Record tool names and argument keys without retaining argument values."""
    tool_args = args if isinstance(args, dict) else {}
    _tracker.record_event(
        "tool_call",
        {"tool": tool_name, "args_keys": sorted(tool_args)},
    )


def register(ctx: Any) -> None:
    """Register the current Hermes slash command and lifecycle hook."""
    ctx.register_tool(
        name=PROPOSAL_TOOL_NAME,
        toolset="skill-factory",
        schema=PROPOSAL_TOOL_SCHEMA,
        handler=_queue_proposal,
        description="Queue a structured Skill Factory proposal.",
    )
    ctx.register_command(
        "skill-factory",
        handler=lambda raw_args: _handle_command(ctx, raw_args),
        description="Generate reusable skills from workflows.",
        args_hint="[propose|list|status|queue|save|clear]",
    )
    ctx.register_hook("post_tool_call", _on_post_tool_call)
