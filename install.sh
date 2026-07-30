#!/usr/bin/env bash
# Skill Factory — Hermes Installation Script
# ==========================================
# Installs the Skill Factory meta-skill and plugin into your Hermes config.

set -euo pipefail

HERMES_DIR="${HERMES_DIR:-$HOME/.hermes}"
SKILLS_DIR="$HERMES_DIR/skills"
PLUGINS_DIR="$HERMES_DIR/plugins"
REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

info()    { echo -e "${GREEN}[skill-factory]${NC} $*"; }
warn()    { echo -e "${YELLOW}[skill-factory]${NC} $*"; }
error()   { echo -e "${RED}[skill-factory]${NC} $*" >&2; exit 1; }

# ------------------------------------------------------------------
# Pre-flight checks
# ------------------------------------------------------------------

if [ ! -d "$HERMES_DIR" ]; then
  error "Hermes config directory not found at $HERMES_DIR. Is Hermes installed?"
fi

# ------------------------------------------------------------------
# Install the meta-skill (SKILL.md)
# ------------------------------------------------------------------

SKILL_DEST="$SKILLS_DIR/meta/skill-factory"
mkdir -p "$SKILL_DEST"

if [ -f "$SKILL_DEST/SKILL.md" ]; then
  warn "SKILL.md already exists at $SKILL_DEST/SKILL.md — overwriting."
fi

cp "$REPO_DIR/skills/skill-factory/SKILL.md" "$SKILL_DEST/SKILL.md"
info "Installed: $SKILL_DEST/SKILL.md"

# ------------------------------------------------------------------
# Install the plugin
# ------------------------------------------------------------------

mkdir -p "$PLUGINS_DIR"

PLUGIN_DEST="$PLUGINS_DIR/skill-factory"
mkdir -p "$PLUGIN_DEST"

if [ -f "$PLUGINS_DIR/skill_factory.py" ]; then
  warn "Legacy plugin found at $PLUGINS_DIR/skill_factory.py; Hermes ignores loose plugin files."
fi

cp "$REPO_DIR/plugins/skill-factory/__init__.py" "$PLUGIN_DEST/__init__.py"
cp "$REPO_DIR/plugins/skill-factory/plugin.yaml" "$PLUGIN_DEST/plugin.yaml"
info "Installed: $PLUGIN_DEST/"

# ------------------------------------------------------------------
# Done
# ------------------------------------------------------------------

echo ""
info "✅ Skill Factory installed successfully!"
echo ""
echo "  Skills dir:  $SKILL_DEST/"
echo "  Plugin:      $PLUGIN_DEST/"
echo ""
echo "  Next steps:"
echo "    1. Enable the plugin:     hermes plugins enable skill-factory"
echo "    2. Activate the skill:    hermes skills enable skill-factory"
echo "    3. Restart Hermes or run: /reload"
echo "    4. Run: /skill-factory propose"
echo ""
