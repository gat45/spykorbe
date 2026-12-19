for r in /home/videl/spykorbe-s3/muse /home/videl/spykorbe-s3/stick /home/videl/spykorbe-s3/muse21.Uw4jl6 /home/videl/spykorbe-s3/muse48.8GL5EE /home/videl/radio.r1xgPM; do
  [ -d "$r" ] || continue
  m=$(sha1sum "$r/protocols/mgcommands.h" 2>/dev/null | cut -c1-10); k=$(sha1sum "$r/esp32/components/muse_gadget_ble/Kconfig" 2>/dev/null | cut -c1-10)
  echo "$r mgcommands=$m kconfig=$k git=$(git -C $r log -1 --format=%h 2>/dev/null)"; done
