# For each fork pushed after creation, compare with upstream main; keep ahead>0.
out=E:/temp/claude/s/601345956270/scratchpad/forks-ahead.tsv; : > $out
gh api --paginate 'repos/facebookincubator/muse-gadget-sdk/forks?per_page=100' --jq '.[] | select((.pushed_at|fromdate) - (.created_at|fromdate) > 600) | [.full_name,.default_branch] | @tsv' > E:/temp/claude/s/601345956270/scratchpad/forks-active.tsv
wc -l < E:/temp/claude/s/601345956270/scratchpad/forks-active.tsv
while IFS=$'\t' read -r name br; do
  owner=${name%%/*}
  r=$(gh api "repos/facebookincubator/muse-gadget-sdk/compare/main...$owner:$br" --jq '[.ahead_by, ([.commits[].commit.message|split("\n")[0]]|join(" | "))] | @tsv' 2>/dev/null) || continue
  a=${r%%$'\t'*}; [ "${a:-0}" -gt 0 ] 2>/dev/null && printf '%s\t%s\n' "$name" "$r" >> $out
done < E:/temp/claude/s/601345956270/scratchpad/forks-active.tsv
wc -l < $out
