#!/bin/sh
echo "== /"; du -xh --max-depth=1 / 2>/dev/null | sort -rh | head -12
echo "== home"; du -xh --max-depth=1 /home/videl 2>/dev/null | sort -rh | head -20
echo "== home/.cache"; du -xh --max-depth=1 /home/videl/.cache 2>/dev/null | sort -rh | head -10
echo "== spykorbe-s3"; du -xh --max-depth=2 /home/videl/spykorbe-s3 2>/dev/null | sort -rh | head -15
echo "== var"; du -xh --max-depth=2 /var 2>/dev/null | sort -rh | head -8
echo "== root"; sudo -n du -xsh /root 2>&1 | head -2
echo "== tmp"; du -xsh /tmp 2>/dev/null
echo "== docker"; command -v docker; ls /var/lib/docker 2>&1 | head -2
