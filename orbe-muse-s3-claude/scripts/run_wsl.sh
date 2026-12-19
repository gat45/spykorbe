S=/mnt/e/temp/claude/s/601345956270/scratchpad
mkdir -p $S/shim; ln -sf "$(which python3)" $S/shim/python
export PATH=$S/shim:/usr/bin:/bin OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0
cd $S/repo/r/lab/fr-175c
python train.py > /tmp/frtrain.log 2>&1
diff -q <(tr -d '\r' </tmp/frtrain.log) <(tr -d '\r' < train.log) && echo frtrain IDENT || echo frtrain DIFF
ls weights
cd $S/wsl
bash verify.sh $S/repo/r/lab/fr-175c 2>$S/verify.err; echo rc $?
for s in evaluate french followup guard why corrected loop; do
 if diff -q <(tr -d '\r' < $s.log) <(tr -d '\r' < ../arch/$s.log) >/dev/null; then echo "$s IDENT"; else echo "$s DIFF $(diff <(tr -d '\r' < $s.log) <(tr -d '\r' < ../arch/$s.log)|grep -c '^<')"; fi
done
grep -o "VmRSS': [0-9]*" ram.log | sort | uniq -c
