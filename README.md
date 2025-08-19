# fetch_git_doc

**What is this?**
Shallow/sparse sync of docs repos listed in `repos.toml`. Generates `AGENTS.md` with **absolute** docs paths. Linux, Python **3.11+**, and `git` required.

**Add a repo (TOML)**

```toml
[[repositories]]
name = "My project docs"
url = "https://example.com/my/repo.git"
description = "Docs for my project"
# branch = "main"                 # optional; omit to use the remote default
# documentation_folder = "/docs"  # optional; defaults to repo root
```

Optional global destination:

```toml
[settings]
destination_root = "/absolute/where/you/want/repositories"
```

**Run it**

```bash
python3 fetch_git_doc.py              # uses ./repos.toml
# or
python3 fetch_git_doc.py /path/to/another-repos.toml
```

**Make folders readable / Import AGENTS.md**
After it finishes, the script prints copy-paste examples showing how to (a) add the discovered docs folders to your **current project/session** and to your **global** agent configuration, and (b) import/read `AGENTS.md`.