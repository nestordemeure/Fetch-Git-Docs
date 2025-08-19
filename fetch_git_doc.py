#!/usr/bin/env python3

import tomllib
import subprocess
import sys
import os
import shutil
import re
import textwrap
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Any


def check_python_version():
    if sys.version_info < (3, 11):
        print("Error: Python 3.11+ is required. Current version:", sys.version_info)
        sys.exit(1)


def slugify(name: str) -> str:
    slug = re.sub(r'[^a-zA-Z0-9]+', '-', name.lower())
    slug = re.sub(r'-+', '-', slug)
    return slug.strip('-')


def run_git(args: List[str], cwd: Optional[Path] = None) -> Tuple[int, str, str]:
    try:
        result = subprocess.run(
            ['git'] + args,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=300
        )
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        return 1, "", "Git command timed out"
    except Exception as e:
        return 1, "", str(e)


def detect_remote_default_branch(cwd: Path) -> str:
    rc, out, err = run_git(['remote', 'set-head', 'origin', '-a'], cwd)
    if rc != 0:
        return "main"
    
    rc, out, err = run_git(['symbolic-ref', '--short', 'refs/remotes/origin/HEAD'], cwd)
    if rc == 0 and out:
        return out.replace('origin/', '')
    return "main"


def ensure_sparse(cwd: Path, doc_folder: Optional[str]) -> None:
    run_git(['sparse-checkout', 'init', '--cone'], cwd)
    
    if doc_folder:
        doc_folder = doc_folder.lstrip('/')
        run_git(['sparse-checkout', 'set', doc_folder], cwd)
    else:
        run_git(['sparse-checkout', 'set', '.'], cwd)


def abs_docs_path(dest: Path, doc_folder: Optional[str]) -> Path:
    if doc_folder:
        doc_folder = doc_folder.lstrip('/')
        return dest / doc_folder
    return dest


def sync_repository(repo_config: Dict[str, Any], destination_root: Path) -> Dict[str, Any]:
    name = repo_config['name']
    url = repo_config['url']
    description = repo_config['description']
    branch = repo_config.get('branch')
    doc_folder = repo_config.get('documentation_folder')
    
    slug = slugify(name)
    dest = destination_root / slug
    
    result = {
        'name': name,
        'description': description,
        'slug': slug,
        'dest': dest,
        'doc_folder': doc_folder,
        'success': False,
        'action': '',
        'error': '',
        'docs_path': abs_docs_path(dest, doc_folder),
        'docs_exists': False
    }
    
    try:
        if (dest / '.git').exists():
            result['action'] = 'updated'
            
            rc, _, err = run_git(['remote', 'set-url', 'origin', url], dest)
            if rc != 0:
                result['error'] = f"Failed to set remote URL: {err}"
                return result
            
            target_branch = branch
            if not target_branch:
                target_branch = detect_remote_default_branch(dest)
            
            ensure_sparse(dest, doc_folder)
            
            rc, _, err = run_git(['fetch', '--depth', '1', 'origin', target_branch], dest)
            if rc != 0:
                result['error'] = f"Failed to fetch: {err}"
                return result
            
            rc, _, err = run_git(['reset', '--hard', f'origin/{target_branch}'], dest)
            if rc != 0:
                result['error'] = f"Failed to reset: {err}"
                return result
        
        else:
            if dest.exists() and not (dest / '.git').exists():
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                backup_path = dest.parent / f"{dest.name}.bak-{timestamp}"
                shutil.move(str(dest), str(backup_path))
            
            result['action'] = 'cloned'
            
            clone_args = ['clone', '--filter=blob:none', '--no-checkout', '--depth', '1']
            
            if branch:
                clone_args.extend(['--single-branch', '--branch', branch])
            
            clone_args.extend([url, str(dest)])
            
            rc, _, err = run_git(clone_args)
            if rc != 0:
                result['error'] = f"Failed to clone: {err}"
                return result
            
            ensure_sparse(dest, doc_folder)
            
            target_branch = branch if branch else detect_remote_default_branch(dest)
            rc, _, err = run_git(['switch', '-f', target_branch], dest)
            if rc != 0:
                result['error'] = f"Failed to checkout branch: {err}"
                return result
        
        result['success'] = True
        result['docs_exists'] = result['docs_path'].exists()
        
    except Exception as e:
        result['error'] = str(e)
    
    return result


def load_config(config_path: Path) -> Dict[str, Any]:
    if not config_path.exists():
        print(f"Error: Config file not found: {config_path}")
        sys.exit(1)
    
    try:
        with open(config_path, 'rb') as f:
            return tomllib.load(f)
    except Exception as e:
        print(f"Error: Failed to parse config file: {e}")
        sys.exit(1)


def write_agents_md(results: List[Dict[str, Any]], output_path: Path) -> None:
    successful_results = [r for r in results if r['success']]
    
    content = "# Available Documentation\n\n"
    content += "You can check the following folders for documentation:\n\n"
    
    for result in successful_results:
        content += f"- **{result['name']}** — {result['description']}\n"
        content += f"  Docs path: `{result['docs_path']}`\n\n"
    
    with open(output_path, 'w') as f:
        f.write(content)


def print_integration_banner(results: List[Dict[str, Any]], agents_md_path: Path, individual_docs_paths: bool, destination_root: Path) -> None:
    successful_results = [r for r in results if r['success']]
    failed_count = len([r for r in results if not r['success']])
    
    print(f"All set! {len(successful_results)} succeeded, {failed_count} failed.")
    print(f"AGENTS.md written to: {agents_md_path}")
    existing_docs_paths = [str(r['docs_path']) for r in successful_results if r['docs_exists']]
    
    if existing_docs_paths:
        if individual_docs_paths:
            print("Docs folders:")
            for path in existing_docs_paths:
                print(f"  {path}")
        else:
            print(f"Docs folders: {str(destination_root)}")
        
        if individual_docs_paths:
            paths_json = ', '.join(f'"{p}"' for p in existing_docs_paths)
            
            print("\n# Claude Code")
            print()
            print(f"Import AGENTS.md: @{agents_md_path}")
            print()
            print("One-off:")
            print(f"  claude --add-dir {' '.join(f'"{p}"' for p in existing_docs_paths)}")
            print()
            print("Config (.claude/settings.json):")
            print(f'  {{ "permissions": {{ "additionalDirectories": [{paths_json}] }} }}')
            
            print("\n# Gemini CLI")
            print()
            print(f"Import AGENTS.md: @{agents_md_path}")
            print()
            print("One-off:")
            print(f"  gemini --include-directories {','.join(existing_docs_paths)}")
            print()
            print("Config (.gemini/settings.json):")
            print(f'  {{ "includeDirectories": [{paths_json}], "loadMemoryFromIncludeDirectories": true }}')
        
        else:
            repo_root = str(destination_root)
            
            print("\n# Claude Code")
            print()
            print(f"Import AGENTS.md: @{agents_md_path}")
            print()
            print("One-off:")
            print(f'  claude --add-dir "{repo_root}"')
            print()
            print("Config (.claude/settings.json):")
            print(f'  {{ "permissions": {{ "additionalDirectories": ["{repo_root}"] }} }}')
            
            print("\n# Gemini CLI")
            print()
            print(f"Import AGENTS.md: @{agents_md_path}")
            print()
            print("One-off:")
            print(f'  gemini --include-directories {repo_root}')
            print()
            print("Config (.gemini/settings.json):")
            print(f'  {{ "includeDirectories": ["{repo_root}"], "loadMemoryFromIncludeDirectories": true }}')


def main():
    check_python_version()
    
    config_path = Path('./repos.toml')
    if len(sys.argv) > 1:
        config_path = Path(sys.argv[1])
    
    config = load_config(config_path)
    
    settings = config.get('settings', {})
    destination_root = Path(settings.get('destination_root', './repositories')).resolve()
    individual_docs_paths = settings.get('individual_docs_paths', False)
    
    repositories = config.get('repositories', [])
    if not repositories:
        print("No repositories configured")
        sys.exit(0)
    
    destination_root.mkdir(parents=True, exist_ok=True)
    
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as executor:
        futures = [
            executor.submit(sync_repository, repo, destination_root)
            for repo in repositories
        ]
        results = [future.result() for future in futures]
    
    for result in results:
        if result['success']:
            symbol = "✔"
            message = f"{result['action']} {result['name']}"
            if not result['docs_exists'] and result['doc_folder']:
                print(f"⚠ {result['name']}: docs folder not found ({result['docs_path']})")
        else:
            symbol = "✖"
            message = f"failed {result['name']}: {result['error']}"
        
        print(f"{symbol} {message}")
    
    agents_md_path = Path('./AGENTS.md').resolve()
    write_agents_md(results, agents_md_path)
    
    successful_count = len([r for r in results if r['success']])
    print(f"Generated AGENTS.md with {successful_count} entries")
    
    print_integration_banner(results, agents_md_path, individual_docs_paths, destination_root)
    
    failed_count = len([r for r in results if not r['success']])
    sys.exit(1 if failed_count > 0 else 0)


if __name__ == '__main__':
    main()