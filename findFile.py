#!/usr/bin/env python
"""
Git File Finder - Find a specific file in all versions of a git repository.

This script finds all matching files (even if filename changed but contents are same)
in any path in the repository history.

Requires: gitpython module
Install: sudo pip install gitpython --upgrade
"""

import argparse
import os
import sys

import git


def find_file_in_repo(repo_path, file_path, search_all_branches=False, verbose=False):
    """
    Find a file by its content hash in git repository history.

    Args:
        repo_path: Path to the git repository
        file_path: Path to the file to search for
        search_all_branches: If True, search all branches; if False, search only HEAD
        verbose: If True, show progress information

    Returns:
        List of tuples (commit_sha, file_path) where the file was found
    """
    # Validate git repository
    try:
        repo = git.Repo(repo_path)
    except git.exc.InvalidGitRepositoryError:
        print(f"Error: '{repo_path}' is not a valid git repository", file=sys.stderr)
        sys.exit(1)
    except git.exc.NoSuchPathError:
        print(f"Error: Path '{repo_path}' does not exist", file=sys.stderr)
        sys.exit(1)

    # Validate file exists
    if not os.path.exists(file_path):
        print(f"Error: File '{file_path}' does not exist", file=sys.stderr)
        sys.exit(1)

    if not os.path.isfile(file_path):
        print(f"Error: '{file_path}' is not a file", file=sys.stderr)
        sys.exit(1)

    # Get Git command interface
    git_cmd = git.Git(repo_path)

    # Hash the file to find
    try:
        file_hash = git_cmd.hash_object(file_path)
    except git.exc.GitCommandError as e:
        print(f"Error: Failed to hash file: {e}", file=sys.stderr)
        sys.exit(1)

    if verbose:
        print(f"Searching for file with hash: {file_hash}")

    # Get commits to search
    try:
        if search_all_branches:
            if verbose:
                print("Searching across all branches...")
            commit_output = git_cmd.rev_list(["--all"])
        else:
            if verbose:
                print("Searching in HEAD lineage...")
            # Check if repository has any commits
            try:
                git_cmd.rev_parse("HEAD")
                commit_output = git_cmd.rev_list(["HEAD"])
            except git.exc.GitCommandError:
                print("Error: Repository has no commits", file=sys.stderr)
                sys.exit(1)

        commits = commit_output.split("\n") if commit_output else []
    except git.exc.GitCommandError as e:
        print(f"Error: Failed to get commit list: {e}", file=sys.stderr)
        sys.exit(1)

    if not commits:
        print("Error: No commits found in repository", file=sys.stderr)
        sys.exit(1)

    if verbose:
        print(f"Scanning {len(commits)} commits...")

    # Search through commits
    matches = []
    processed = 0

    for commit in commits:
        if not commit:  # Skip empty lines
            continue

        try:
            ls_tree_output = git_cmd.ls_tree(["-r", commit])
            lines = ls_tree_output.split("\n")

            for line in lines:
                if not line:  # Skip empty lines
                    continue

                # Parse ls-tree output: "<mode> <type> <hash>\t<path>"
                try:
                    fields = line.split('\t')
                    if len(fields) < 2:
                        continue

                    file_path_in_tree = fields[1]
                    blob_info = fields[0].split()

                    if len(blob_info) < 3:
                        continue

                    blob_hash = blob_info[2]

                    if blob_hash == file_hash:
                        matches.append((commit, file_path_in_tree))
                        print(f"commit:{commit} file:{file_path_in_tree}")

                except (IndexError, ValueError) as e:
                    # Skip malformed lines
                    if verbose:
                        print(f"Warning: Could not parse line in commit {commit[:7]}: {line}", file=sys.stderr)
                    continue

            processed += 1
            if verbose and processed % 100 == 0:
                print(f"Progress: {processed}/{len(commits)} commits scanned...", file=sys.stderr)

        except git.exc.GitCommandError as e:
            if verbose:
                print(f"Warning: Could not process commit {commit[:7]}: {e}", file=sys.stderr)
            continue

    return matches


def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description="Find a file by its content in git repository history",
        epilog="Example: %(prog)s /path/to/repo /path/to/file.txt"
    )

    parser.add_argument(
        "repo_path",
        help="Path to the git repository"
    )

    parser.add_argument(
        "file_path",
        help="Path to the file to search for"
    )

    parser.add_argument(
        "-a", "--all",
        action="store_true",
        dest="search_all",
        help="Search all branches (not just HEAD lineage)"
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Show verbose progress information"
    )

    args = parser.parse_args()

    # Find the file
    matches = find_file_in_repo(
        args.repo_path,
        args.file_path,
        search_all_branches=args.search_all,
        verbose=args.verbose
    )

    # Report results
    if not matches:
        print("\nNo matches found.")
        sys.exit(0)
    else:
        if args.verbose:
            print(f"\nFound {len(matches)} match(es).", file=sys.stderr)


if __name__ == "__main__":
    main()
