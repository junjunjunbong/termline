#!/bin/zsh
# Scored runs registered in eval/PROTOCOL.md Amendment 6: every condition of every CLI on the given pair folders.
# Usage: eval/external/run_scored.sh wmt25_track1 en-ru en-de en-es
#        eval/external/run_scored.sh wmt21_enko en-ko
#        IDS=pilot BATCH=1 eval/external/run_scored.sh wmt25_track2 en-zh_2015 ...   (Track 2 pilot, then IDS=rest)
#        CLIS=claude ... runs only the named CLIs (for a rerun after a stopped attempt).
# Each CLI runs its four conditions in parallel and the pairs in order. Outputs go under
# data/raw/external/runs/<benchmark>/<pair>/<stage>/<cli>-medium/<condition>/ (never committed), where the stage is
# `scored` for all rows or the name of the ids file (IDS=pilot reads <pair>/pilot.json).
set -u
cd "$(dirname "$0")/../.."
bench=$1; shift
ids=${IDS:-all}; batch=${BATCH:-20}; stage=$( [ $ids = all ] && echo scored || echo $ids )
run_cli() {  # cli model
  for pair in "${@[3,-1]}"; do
    for cond in none glossary oracle termline; do
      out=data/raw/external/runs/$bench/$pair/$stage/$1-medium/$cond
      [ -f $out/translations.jsonl ] && continue   # finished earlier; never overwrite a scored run
      # A stopped attempt is kept beside the rerun and reported with it (Amendment 6, Runs).
      ts=$(date +%Y%m%d%H%M%S)
      [ -d $out ] && mv $out $out.stopped-$ts && { mv $out.log $out.stopped-$ts.log 2>/dev/null || true; }
      mkdir -p $out
      uv run --frozen python eval/external/cli_translate.py --cli $1 --model $2 --effort medium --condition $cond \
        --pair data/raw/external/$bench/$pair --ids $( [ $ids = all ] && echo all || echo data/raw/external/$bench/$pair/$ids.json ) --batch $batch --out $out > $out.log 2>&1 &
    done
    wait
  done
}
clis=" ${CLIS:-codex claude grok} "
[[ $clis == *" codex "* ]] && run_cli codex pro/gpt-6.2-sol "$@" &
[[ $clis == *" claude "* ]] && run_cli claude claude-opus-5-5 "$@" &
[[ $clis == *" grok "* ]] && run_cli grok grok-4.7 "$@" &
wait
echo "scored runs finished: $bench $*"
