D=/home/videl/spykorbe-s3/idf/components/bt/host/bluedroid
F=$(grep -rl "bta_ag_esco_params" $D | head -3); echo "$F" | sed "s#$D/##"
for f in $F; do grep -n -A22 "bta_ag_esco_params\[" $f | head -70; done
