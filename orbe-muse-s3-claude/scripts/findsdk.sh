find /home/videl -maxdepth 8 -type d -name muse_gadget_ble -not -path '*/build/*' 2>/dev/null | while read d; do
  root=${d%/esp32/components/muse_gadget_ble}; h=$(git -C "$root" rev-parse --short HEAD 2>/dev/null || echo nogit)
  echo "$root  $h  $(stat -c %y "$d" | cut -c1-16)  $(ls "$root/esp32/components" | wc -l)comp"; done
