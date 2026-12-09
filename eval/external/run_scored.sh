#!/bin/zsh
# Scored runs registered in eval/PROTOCOL.md Amendments 6-9: the given conditions of every CLI on the given pairs.
# Usage: eval/external/run_scored.sh wmt25_track1 en-ru en-de en-es
#        eval/external/run_scored.sh wmt21_enko en-ko
#        IDS=pilot BATCH=1 eval/external/run_scored.sh wmt25_track2 en-zh_2015 ...   (Track 2 pilot, then IDS=rest)
#        CLIS=claude ... runs only the named CLIs (for a rerun after a stopped attempt).
#        CONDS="inject termline2 inject-repair" CLIS="codex grok" ... runs Amendment 8's conditions.
#        CONDS="none glossary oracle inject termline3" CLIS=meta ... runs Amendment 9's.
# Each CLI runs its conditions in parallel and the pairs in order; inject-repair starts once that pair's inject run
# has finished, because it revises it. Outputs go under
# data/raw/external/runs/<benchmark>/<pair>/<stage>/<cli>-medium/<condition>/ (never committed), where the stage is
# `scored` for all rows or the name of the ids file (IDS=pilot reads <pair>/pilot.json).
set -u
cd "$(dirname "$0")/../.."
bench=$1; shift
ids=${IDS:-all}; batch=${BATCH:-20}; stage=$( [ $ids = all ] && echo scored || echo $ids )
conds=(${=CONDS:-none glossary oracle termline})
launch() {  # cli model pair condition
  local dir=data/raw/external/runs/$bench/$3/$stage/$1-medium out=data/raw/external/runs/$bench/$3/$stage/$1-medium/$4
  [ -f $out/translations.jsonl ] && return   # finished earlier; never overwrite a scored run
  local extra=()
  if [ $4 = inject-repair ]; then
    [ -f $dir/inject/translations.jsonl ] || { echo "skip $out: no finished inject run" >&2; return; }
    extra=(--base $dir/inject)
  fi
  # A stopped attempt is kept beside the rerun and reported with it (Amendment 6, Runs).
  local ts=$(date +%Y%m%d%H%M%S)
  [ -d $out ] && mv $out $out.stopped-$ts && { mv $out.log $out.stopped-$ts.log 2>/dev/null || true; }
  mkdir -p $out
  uv run --frozen python eval/external/cli_translate.py --cli $1 --model $2 --effort medium --condition $4 \
    --pair data/raw/external/$bench/$3 --ids $( [ $ids = all ] && echo all || echo data/raw/external/$bench/$3/$ids.json ) \
    --batch $batch --out $out $extra > $out.log 2>&1
}
run_cli() {  # cli model pairs...
  for pair in "${@[3,-1]}"; do
    for cond in $conds; do
      [ $cond = inject-repair ] || launch $1 $2 $pair $cond &
    done
    wait
    (( ${conds[(Ie)inject-repair]} )) && launch $1 $2 $pair inject-repair
  done
}
clis=" ${CLIS:-codex claude grok} "
[[ $clis == *" codex "* ]] && run_cli codex pro/gpt-6.2-sol "$@" &
[[ $clis == *" claude "* ]] && run_cli claude claude-opus-5-5 "$@" &
[[ $clis == *" grok "* ]] && run_cli grok grok-4.7 "$@" &
[[ $clis == *" meta "* ]] && run_cli meta muse-ember-1.1 "$@" &  # Amendment 9; only when named in CLIS
wait
echo "scored runs finished: $bench $*"
