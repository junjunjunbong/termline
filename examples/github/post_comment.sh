set -euo pipefail
comments="repos/$GITHUB_REPOSITORY/issues/$PR_NUMBER/comments"
read -r marker < "$COMMENT_FILE"
id=$(gh api --paginate "$comments?per_page=100" | jq -sr --arg marker "$marker" '
  first(.[][] | select(.user.login == "github-actions[bot]" and (.body | startswith($marker + "\n"))) | .id) // empty')
if [[ -n "$id" ]]; then
  gh api --silent -X PATCH "repos/$GITHUB_REPOSITORY/issues/comments/$id" -F "body=@$COMMENT_FILE"
else
  gh api --silent -X POST "$comments" -F "body=@$COMMENT_FILE"
fi
