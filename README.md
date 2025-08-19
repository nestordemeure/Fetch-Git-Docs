# Fetch Git Docs

A utility that efficiently syncs documentation from Git repositories using shallow clones and sparse checkouts, then generates an index for use with AI coding assistants.

## Adding Repositories

Add repositories to your `repos.toml` file:

```toml
[[repositories]]
name = "My project docs"
url = "https://example.com/my/repo.git"
description = "Docs for my project"
# branch = "main"                 # optional; omit to use the remote default
# documentation_folder = "/docs"  # optional; defaults to repo root
```

Optionally specify where to save all documentation repositories:

```toml
[settings]
destination_root = "/absolute/where/you/want/repositories"
```

## Importing Repositories

Run the script (requires Linux, Python 3.11+, and `git` on PATH):

```bash
python3 fetch_git_doc.py              # uses ./repos.toml
# or
python3 fetch_git_doc.py /path/to/another-repos.toml
```

The script will clone/update repositories and generate `AGENTS.md` with absolute paths to documentation folders.

## Integrating with Coding Agents

### Claude Code

To import `AGENTS.md`, use Claude's import syntax in your `CLAUDE.md` file:

```
@./AGENTS.md
```

Global config (`~/.claude/settings.json`):

```json
{
  "permissions": {
    "additionalDirectories": ["/path/to/docs1", "/path/to/docs2"]
  }
}
```

Project-local config (`.claude/settings.json`):

```json
{
  "permissions": {
    "additionalDirectories": ["/path/to/docs1", "/path/to/docs2"]
  }
}
```

One-off for this project/session:

```bash
claude --add-dir "/path/to/docs1" "/path/to/docs2"
```

### Gemini CLI

To import `AGENTS.md`, reference it relatively from your project directory or use Gemini's import syntax in your prompts:

```
@/absolute/path/to/AGENTS.md
```

Global config (`~/.gemini/settings.json`):

```json
{
  "includeDirectories": ["/path/to/docs1", "/path/to/docs2"],
  "loadMemoryFromIncludeDirectories": true
}
```

Project-local config (`.gemini/settings.json`):

```json
{
  "includeDirectories": ["/path/to/docs1", "/path/to/docs2"],
  "loadMemoryFromIncludeDirectories": true
}
```

One-off for this session:

```bash
gemini --include-directories /path/to/docs1,/path/to/docs2
```
