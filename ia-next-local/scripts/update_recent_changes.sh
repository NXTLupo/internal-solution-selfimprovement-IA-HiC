#!/bin/sh
# (30 Nov 2026) Writes the system guide's "Recent changes" chapter from the commit log, so the running app learns what
# changed with every commit. (2 Dec) The Intelligence Augmentation documentation set replaced the engineering chapters
# as the system guide; this changelog now belongs to the engineering record in docs/system-engineering.
# Installed as a git post-commit hook by scripts/install_guide_hook.sh. Never fails a commit.
top=$(git rev-parse --show-toplevel 2>/dev/null) || exit 0
dir="$top/ia-next-local/docs/system-engineering"
[ -d "$dir" ] || exit 0
out="$dir/recent-changes.md"
{
  echo "# Recent changes to IA Next Local"
  echo
  echo "## In plain words"
  echo
  echo "This chapter lists the latest changes made to IA Next Local, newest first, in the words of each change's own description. It is written again after every commit to the repository."
  echo
  echo "## The latest changes, newest first"
  echo
  git log -n 40 --date=format:'%d %b %Y' --format='### %ad: %s%n%n%b%n' -- ia-next-local 2>/dev/null \
    | sed -e 's/ (COMMIT_APPROVED)//' -e '/^Co-Authored-By:/d' -e 's/\xe2\x80\x94/, /g'
} > "$out.tmp" 2>/dev/null && mv "$out.tmp" "$out"
exit 0
