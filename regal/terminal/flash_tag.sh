#!/bin/bash
# Spielt das Programm auf einen Kisten-Tag. Der Tag hängt an der Stiftleiste "TAG FLASHEN" des Terminal-Boards.
# WICHTIG: vorher die Batterie aus dem Tag nehmen, er wird über das Board mit 3,3 V versorgt.
# Aufruf:  sudo /opt/drk-regal/flash_tag.sh
set -uo pipefail
cd "$(dirname "$(readlink -f "$0")")"
HEX=${1:-kisten-tag.hex}
[ -f "$HEX" ] || HEX=../tag-firmware/kisten-tag.hex
[ -f "$HEX" ] || { echo "kisten-tag.hex nicht gefunden"; exit 1; }

# Alles in einer Sitzung: Neuere Chips sperren den Zugang nach jedem Neustart wieder.
OUT=$(openocd -f tag.cfg -c init -c nrf52_recover -c halt \
  -c "flash write_image $HEX" -c "verify_image $HEX" \
  -c 'set d [read_memory 0x10000060 32 2]' \
  -c 'echo [format "TAGNUMMER %08X" [expr {[lindex $d 0] ^ [lindex $d 1]}]]' \
  -c 'reset run' -c shutdown 2>&1)
if echo "$OUT" | grep -q "^verified" && NR=$(echo "$OUT" | grep -o "TAGNUMMER [0-9A-F]*"); then
  echo "Fertig. Die Nummer dieses Tags ist: ${NR#TAGNUMMER }"
  echo "Bitte auf das Gehäuse schreiben. Danach abstecken und die Batterie einlegen."
else
  echo "$OUT" | tail -n 15
  echo
  echo "Nicht geklappt. Sitzen 3V3, IO, CLK und GND richtig? Ist die Batterie draußen?"
  exit 1
fi
