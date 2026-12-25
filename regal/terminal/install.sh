#!/bin/bash
# Richtet das Regal-Terminal auf einem Raspberry Pi mit Raspberry Pi OS (64-bit, mit Desktop) ein.
# Aufruf im entpackten Ordner:  sudo bash install.sh
# Probebetrieb ohne App und ohne Internet-Datenbank:  sudo bash install.sh probe
# Kann beliebig oft wiederholt werden, zum Beispiel für ein Update.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

[ "$(id -u)" = 0 ] || { echo "Bitte mit sudo starten: sudo bash install.sh"; exit 1; }
NUTZER=${SUDO_USER:-}
[ -n "$NUTZER" ] && [ "$NUTZER" != root ] || { echo "Bitte als normaler Benutzer anmelden und mit sudo starten."; exit 1; }
HEIM=$(getent passwd "$NUTZER" | cut -d: -f6)

echo "1/5 Programme installieren"
apt-get update -q
apt-get install -y -q python3 python3-bleak python3-gpiozero python3-lgpio bluez openocd chromium curl

echo "2/5 I2C (NFC-Leser) einschalten, automatische Anmeldung am Desktop"
raspi-config nonint do_i2c 0
raspi-config nonint do_boot_behaviour B4
raspi-config nonint do_blanking 1 || true
timedatectl set-timezone Europe/Berlin
rfkill unblock bluetooth || true

echo "3/5 Zugangsdatei"
if [ "${1:-}" = probe ]; then
  [ -f /etc/drk-regal.json ] && ! grep -q '"probe"' /etc/drk-regal.json && mv /etc/drk-regal.json /etc/drk-regal.json.echt
  echo '{"probe": true}' > /etc/drk-regal.json
  echo "   Probebetrieb: Alles bleibt auf diesem Gerät."
elif grep -qs '"probe"' /etc/drk-regal.json; then
  rm -f /etc/drk-regal.json                    # Probebetrieb beenden
  [ -f /etc/drk-regal.json.echt ] && mv /etc/drk-regal.json.echt /etc/drk-regal.json
fi
if [ ! -f /etc/drk-regal.json ]; then
  for f in /boot/firmware/drk-regal.json "$HEIM/Downloads/drk-regal.json" "$HEIM/drk-regal.json" ./drk-regal.json; do
    [ -f "$f" ] && { cp "$f" /etc/drk-regal.json; rm -f "$f"; echo "   übernommen aus $f"; break; }
  done
fi
id drk-regal >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin drk-regal
if [ -f /etc/drk-regal.json ]; then
  python3 -c 'import json; d = json.load(open("/etc/drk-regal.json")); assert d.get("probe") or all(d.get(k) for k in ("url", "key", "token"))' \
    || { echo "   /etc/drk-regal.json ist beschädigt. Bitte in der App ein neues Terminal anlegen."; exit 1; }
  chown root:drk-regal /etc/drk-regal.json*; chmod 640 /etc/drk-regal.json*
else
  echo "   FEHLT: drk-regal.json in der App anlegen (Verpflegung, Lagerregal), in den Ordner Downloads legen und install.sh noch einmal starten."
fi

echo "4/5 Terminal-Programm"
mkdir -p /opt/drk-regal
rm -rf /opt/drk-regal/drk_regal /opt/drk-regal/www
cp -r drk_regal www tag.cfg flash_tag.sh /opt/drk-regal/
[ -f ../tag-firmware/kisten-tag.hex ] && cp ../tag-firmware/kisten-tag.hex /opt/drk-regal/
[ -f kisten-tag.hex ] && cp kisten-tag.hex /opt/drk-regal/
chmod 755 /opt/drk-regal/flash_tag.sh
cp drk-regal.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable drk-regal.service
systemctl restart drk-regal.service

echo "5/5 Vollbild-Anzeige beim Start"
cat > /opt/drk-regal/anzeige.sh <<'X'
#!/bin/bash
# Wartet auf das Terminal-Programm und zeigt es im Vollbild. Startet die Anzeige neu, falls sie abstürzt.
# Mit einer Tastatur beendet Alt+F4 die Anzeige, dann kommt der Desktop.
until curl -s -o /dev/null http://127.0.0.1:8080/; do sleep 1; done
while true; do
  chromium http://127.0.0.1:8080/ --kiosk --noerrdialogs --disable-infobars --no-first-run --password-store=basic --disable-pinch --lang=de --disable-features=Translate --overscroll-history-navigation=0 --user-data-dir="$HOME/.config/drk-regal-anzeige" && break
  sleep 3
done
X
chmod 755 /opt/drk-regal/anzeige.sh
AUTO="$HEIM/.config/labwc/autostart"
sudo -u "$NUTZER" mkdir -p "$HEIM/.config/labwc"
sudo -u "$NUTZER" touch "$AUTO"
grep -q anzeige.sh "$AUTO" || echo '/opt/drk-regal/anzeige.sh &' >> "$AUTO"

echo
echo "Fertig. Bitte neu starten: sudo reboot"
echo "Protokoll ansehen:         journalctl -u drk-regal -f"
