#!/bin/sh
# Installs the post-commit hook that keeps the system guide's "Recent changes" chapter current. Run once from the
# repository: sh ia-next-local/scripts/install_guide_hook.sh . Leaves an existing post-commit hook in place and adds one line.
hooks=$(git rev-parse --git-common-dir)/hooks
line='sh "$(git rev-parse --show-toplevel)/ia-next-local/scripts/update_recent_changes.sh" >/dev/null 2>&1 || true'
# post-commit: a local commit. post-merge: a pull that brought commits in. post-checkout: a branch switch.
# post-rewrite: a rebase or an amend. The chapters themselves need no hook: the folder is mounted into the app.
for name in post-commit post-merge post-checkout post-rewrite; do
  f="$hooks/$name"
  [ -f "$f" ] || printf '#!/bin/sh\n' > "$f"
  grep -q "update_recent_changes.sh" "$f" || printf '%s\n' "$line" >> "$f"
  chmod +x "$f" 2>/dev/null
  echo "installed: $f"
done
