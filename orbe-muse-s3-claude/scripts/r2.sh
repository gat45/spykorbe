S=/mnt/e/temp/claude/s/601345956270/scratchpad
cd $S/repo/r/lab/fr-175c; export OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0
for m in rule snn tanh; do for i in 1 2 3; do python3 $S/wsl/ram.py $m 2>&1 | grep -o "^[a-z]* \|VmRSS': [0-9]*\|Error.*" | tr '\n' ' '; echo; done; done
python3 $S/wsl/evaluate.py > /tmp/ev.log; diff -q /tmp/ev.log <(tr -d '\r' < $S/arch/evaluate.log) && echo evalWSL IDENT
