# Kings Tower

Kings Tower is a command center in its own window. A black glass **HQ** tower stands in the middle of a dark grid and watches every bot. **The Call** is the first live bot: the NQ overnight high / overnight low first-touch plan. Other pads are empty until another strategy is added.

The window is a desktop program (GTK). It is not a browser tab. King's Call still does the strategy. This app only reads that notebook, a sample record, and read-only prices. It never places a trade.

## One-time packages

```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-webkit2-4.1
```

## Install

```bash
cd ~/kings-tower
chmod +x install.sh uninstall.sh scripts/launch.sh
./install.sh
```

Open **Kings Tower** from the Mint menu, or:

```bash
cd ~/kings-tower
.venv/bin/python -m kings_tower
```

Sample record, no password and no internet. The sample is a made-up example. Your real journal stays in the King's Call database on this computer:

```bash
.venv/bin/python -m kings_tower --demo
```

## Replace the older castle build

If Kings Tower is already in your home folder:

```bash
cd ~
rm -rf kings-tower
unzip -o kings-tower.zip
cd kings-tower
./install.sh
```

Build that zip from a checkout with `python -m kings_tower.pack kings-tower.zip`. It has one top folder, `kings-tower/`. A flat archive spills into the home directory and `cd kings-tower` fails.

That refreshes the program and the menu entry. Your King's Call folder and its `.env` stay at `~/kings-call-python`. The installer writes `~/.config/kings-tower/config.json` only when that file is missing.

## Background clock

The plan, the 10:00 update, and the 4:30 grade run even when the window is closed. `install.sh` enables a systemd user service, `kings-tower-scheduler`, that starts at login. It calls King's Call's own plan, update, and grade jobs at 9:20 AM, 10:00 AM, and 4:30 PM Eastern, on trading days, using the folder in `~/.config/kings-tower/config.json`. Set `"contract": "NQZ6"` in that file to pin a month. `auto` stays on the expiring quarter until its expiry. Desktop alerts (a popup and a chime) are the next hook and are not wired yet.

The window does not run those jobs. A lock file, `~/.config/kings-tower/scheduler.lock`, keeps a second Kings Tower clock from starting. If `kc.py serve --auto` is already running, this clock stays off and says so, so the day is not written twice. When a job finishes, King's Call posts a desktop notification, and the open window toasts it and pulses HQ.

Logs: `~/.config/kings-tower/scheduler.log`

## Phone on the same Wi-Fi

Settings has a switch, **Share a view-only page on this network**. It is off until you turn it on. The first time, a PIN is saved in `~/.config/kings-tower/config.json`, and that file is kept private. Settings then shows the address and a QR code. The background clock serves the page, so it stays up after the window is closed.

The phone gets the same screen. It cannot place a trade, and the trading keys stay on this computer. Hold the phone upright and the whole city is on screen: tap a tower for the gold beam and its note, tap again or tap Enter to open it. The room art sits on top and the screens are large cards underneath, with a note to rotate for the full room. Sideways, the room is the plate with the panels on the monitors. Under about 1100px wide, the right-hand panel is a Details sheet you swipe up.

`lan.bind` and `lan.port` in the config choose the listen address and port. The default is every interface on this machine, port 8765. A tunnel can point at those later. This build does not open a tunnel, and it does not send alerts to the phone.

HQ and Settings show whether the clock is running or stopped, and the next job time. `./uninstall.sh` disables and removes the service.

If you still start the old dashboard by hand, stop it first:

```bash
# only if you previously left this running
# press Ctrl+C in that terminal
systemctl --user start kings-tower-scheduler.service
```

## What you do in the window

| Action | What happens |
|---|---|
| Drag left | Orbit the floor |
| Drag right | Pan |
| Scroll | Zoom |
| Hover a tower | Highlight and a tooltip |
| Click HQ | Overview: every bot, today's signals, combined sim P&L |
| Click The Call | Fly in. Plan, chart, Signal Scanner, grade |
| Esc | Fly back out to HQ |
| Reset | Home camera |
| Replay the day | 9:15 plan, 9:30 open, 9:41 update, 4:30 grade, with the beam and a toast |
| Sidebar | Dashboard, Towers, Performance, Journal, Settings |

The bottom strip is 09:15 Plan, 09:41 Update, and 16:30 Grade. Performance is the sim P&L heatmap and the bot leaderboard. Settings holds the King's Call folder and the sample-record switch.

Prices try tastytrade when that `.env` is present, then Yahoo through King's Call's own data code. If both are down, the price slots say offline and the plan still opens.

## Add a bot later

A bot is a class with `snapshot(book)` in `kings_tower/bots.py`, registered in `BOTS`. The tower, the HQ list, and the leaderboard pick it up from there. Empty slots are `ComingSoon` pads.

## Uninstall

```bash
cd ~/kings-tower
./uninstall.sh
```

The menu entry and the virtual environment go away. King's Call and its `.env` stay.
