"""
upload_to_github.py

Simple script to upload the current workspace to a GitHub repository using a Personal Access Token (PAT).

Usage examples:
  - Export token and run:
      setx GITHUB_TOKEN "ghp_..."   # Windows example (persistent)
      $env:GITHUB_TOKEN = "ghp_..." # PowerShell current session
      python upload_to_github.py --repo ericdomah/football_ai_predictor

  - Or pass token directly (less secure):
      python upload_to_github.py --repo ericdomah/football_ai_predictor --token ghp_...

Notes:
  - This script uses the Contents API and will create/update files one-by-one (separate commits per file).
  - It skips common large and generated folders: .git, myenv, __pycache__, cache, models, .vscode
"""

import os
import sys
import argparse
import base64
import json
import requests
from urllib.parse import urlparse

SKIP_DIRS = {'.git', 'myenv', '__pycache__', 'cache', 'models', '.vscode'}
MAX_FILE_SIZE = 8 * 1024 * 1024  # 8 MB per-file skip threshold

API_URL = 'https://api.github.com'


def parse_repo(repo_arg_or_url):
    # Accept owner/repo or full URL
    if '/' in repo_arg_or_url and not repo_arg_or_url.startswith('http'):
        return repo_arg_or_url.strip()
    try:
        p = urlparse(repo_arg_or_url)
        if p.netloc and p.path:
            parts = p.path.strip('/').split('/')
            if len(parts) >= 2:
                return f"{parts[0]}/{parts[1]}"
    except Exception:
        pass
    raise ValueError('Invalid repo format. Use owner/repo or full repo URL')


def should_skip(path, root):
    rel = os.path.relpath(path, root)
    parts = rel.split(os.sep)
    for p in parts:
        if p in SKIP_DIRS:
            return True
    return False


def read_token(provided_token):
    token = provided_token or os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
    if not token:
        print('\nError: No GitHub token provided. Set GITHUB_TOKEN or pass --token.\n')
        sys.exit(1)
    return token


def get_file_sha(session, owner, repo, path, branch='main'):
    url = f"{API_URL}/repos/{owner}/{repo}/contents/{path}"
    resp = session.get(url, params={'ref': branch})
    if resp.status_code == 200:
        data = resp.json()
        return data.get('sha')
    return None


def upload_file(session, owner, repo, workspace_root, file_path, branch='main'):
    rel_path = os.path.relpath(file_path, workspace_root).replace(os.sep, '/')

    size = os.path.getsize(file_path)
    if size > MAX_FILE_SIZE:
        print(f"- Skipping large file: {rel_path} ({size} bytes)")
        return False

    with open(file_path, 'rb') as f:
        content_b64 = base64.b64encode(f.read()).decode('utf-8')

    sha = get_file_sha(session, owner, repo, rel_path, branch=branch)
    url = f"{API_URL}/repos/{owner}/{repo}/contents/{rel_path}"

    payload = {
        'message': f'Add {rel_path}',
        'content': content_b64,
        'branch': branch
    }
    if sha:
        payload['sha'] = sha

    resp = session.put(url, json=payload)
    if resp.status_code in (200, 201):
        print(f"+ Uploaded: {rel_path}")
        return True
    else:
        print(f"! Failed {rel_path}: {resp.status_code} {resp.text}")
        return False


def gather_files(root):
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        # mutate dirnames in-place to skip large dirs
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            full = os.path.join(dirpath, fn)
            if should_skip(full, root):
                continue
            files.append(full)
    return files


def main():
    parser = argparse.ArgumentParser(description='Upload project files to GitHub via REST API')
    parser.add_argument('--repo', required=True, help='Target repo as owner/repo or URL')
    parser.add_argument('--token', help='GitHub Personal Access Token (or set GITHUB_TOKEN env var)')
    parser.add_argument('--branch', default='main', help='Target branch (default: main)')
    parser.add_argument('--root', default='.', help='Workspace root to upload (default: current dir)')
    args = parser.parse_args()

    repo = parse_repo(args.repo)
    owner, repo_name = repo.split('/')
    token = read_token(args.token)
    workspace_root = os.path.abspath(args.root)

    session = requests.Session()
    session.headers.update({
        'Authorization': f'token {token}',
        'Accept': 'application/vnd.github.v3+json'
    })

    # Quick check: can we access repo?
    repo_url = f"{API_URL}/repos/{owner}/{repo_name}"
    r = session.get(repo_url)
    if r.status_code == 404:
        print(f"Error: Repository {repo} not found or you do not have access.")
        sys.exit(1)
    elif r.status_code == 401:
        print("Error: Unauthorized. Check your token scopes (need repo or public_repo).")
        sys.exit(1)
    elif r.status_code not in (200,):
        print(f"Error checking repo: {r.status_code} {r.text}")
        sys.exit(1)

    files = gather_files(workspace_root)
    if not files:
        print('No files found to upload.')
        sys.exit(0)

    print(f"Found {len(files)} files (filtered). Starting upload to {repo} on branch '{args.branch}'...\n")

    success_count = 0
    fail_count = 0

    for fpath in files:
        # Skip the uploader itself if uploading from same dir
        if os.path.abspath(fpath) == os.path.abspath(__file__):
            continue
        ok = upload_file(session, owner, repo_name, workspace_root, fpath, branch=args.branch)
        if ok:
            success_count += 1
        else:
            fail_count += 1

    print(f"\nUpload complete. Success: {success_count}, Failed: {fail_count}")
    if fail_count == 0:
        print('All files uploaded. Verify repository on GitHub to confirm.')


if __name__ == '__main__':
    main()
