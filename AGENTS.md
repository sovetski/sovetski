# Agent instructions

This repository is the GitHub profile README of `sovetski`.

## Commits and pull requests

- Never add `Co-Authored-By` trailers, "Generated with" lines, or any other AI or tool attribution to commit messages, pull request titles or descriptions.
- Commits are authored by the repository owner only.

## Project notes

- `scripts/generate.py` builds `assets/bento-light.svg` and `assets/bento-dark.svg` from the GitHub GraphQL API (Python standard library only). Edit the script, not the SVGs.
- Project cards come from `scripts/projects.json` (icons in `assets/icons/`, 88×88 PNG). The script writes `assets/projects/*.svg` and the block between the `projects:start` / `projects:end` markers in `README.md`; do not edit that block by hand.
- `.github/workflows/profile.yml` regenerates the cards and the contribution snake every day.
