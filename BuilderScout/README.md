# BuilderScout

Pick an army for the base in front of you. Mark the defenses, set your camps and compare the three highest-ranked combinations. The highlighted corner shows where to start.

**Prototype for stage one.** It covers Baby Dragon, Power P.E.K.K.A, Cannon Cart and Bomber. It skips heroes, abilities, reinforcements and stage two. It needs human review of the map and attack results.

## Run on a Mac

Use Python 3.11 or 3.12. From Terminal, with Git installed, run

```sh
git clone --depth 1 https://github.com/Babiwenak/Babiwenak.git
cd Babiwenak/BuilderScout
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

The page opens at [127.0.0.1:8741](http://127.0.0.1:8741). Switch between **Air defenses** and **Ground defenses**. With six camps and no history, the first suggests three Power P.E.K.K.A camps, two Cannon Carts and a Bomber. The second suggests six Baby Dragons.

The planner alone runs with `python3 app.py` and the standard library. Install OpenCV for previews, template matching and capture analysis. The app processes one frame at a time and limits OpenCV to one thread. It keeps up to six preview sheets in memory. The 785 bytes in [hud.json](hud.json) are classifier weights only. The browser, Python, OpenCV and emulator have separate memory costs. Performance on an 8 GB M1 remains unmeasured.

## Learn from a replay

1. In **Replay desk**, pick a timestamp or press **Scan video**. The first seven videos have 43 reviewed battle timestamps. Some show a battle already in progress. Use **Watch on YouTube** to find the start, then enter the time in seconds. For better resolution, open a local clip and pause before deployment.
2. Mark each defense by what it targets. Use **Both** for dual targets and one **Wall** marker per blocked approach. Click a marker to remove it. Use the same zoom where possible.
3. Choose **Teach markers** to save small grayscale samples. On another frame, **Find similar** replaces the map with suggested matches. Check the marks. Zoom changes and creator overlays can confuse it. **Undo mark** restores the previous map.
4. Set the number of camps. Under **Record an observed attack**, enter the actual camp counts, first entry side and final stage-one destruction percentage. Skip footage with missing results or unsupported troops. **Undo save** removes the latest entry in this session.

The planner scores candidate armies against four approaches using defense counts, positions and walls. It blends these rules with up to 32 similar records using distance-weighted regression. An exact match gets more weight than an attack from another corner. Scores compare plans and have no calibrated win probability. The initial attack history is empty.

### Find more videos automatically

In a second terminal in this directory, run

```sh
source .venv/bin/activate
python discover.py --daily --chapters 3 --scan 2
```

This searches immediately and every 24 hours while running. It merges duplicate IDs, checks up to three descriptions for chapter times and scans up to two unscanned videos per run. Reload the app to pick up changes. Omit `--daily` for one run. Set `--query "strategi serangan builder base BH10"` to change the search.

The search reads public YouTube pages and samples storyboard previews. It keeps links and timestamps in a queue of up to 500 videos. Preview availability and page formats vary. If a page requires login or lacks timed previews, use a local recording. Use material you have permission to process and follow the platform's terms. No account credentials or full video downloads are needed.

### What the model learned

[Training labels](labels.json) cover 43 battle and 24 other frames from seven videos. A logistic classifier uses 72 color features around the screen edges. Each evaluation round held out a whole video. Of the 67 hand-selected candidates it recognized 42 battles, missed one and flagged six other screens as battles. Six errors came from one video. This small sample measures screen recognition only. The classifier cannot infer final damage or the winning army.

Run `python train.py` to fetch the labeled timestamps again, print the evaluation and replace the weights. Restart the app afterward. Run `python -m unittest -v` for offline checks.

## BlueStacks Air

For a screenshot, run `python air.py --capture base.png` and select the game area with the macOS crosshair. Open the image in BuilderScout. After teaching markers you can also run `python air.py --analyze base.png --camps 6` for a suggested plan. Check the detected points before relying on it.

If your emulator exposes a local ADB port, install Android platform tools, connect with `adb connect 127.0.0.1:PORT` and check `adb devices`. Substitute the actual port number for PORT. Use `python air.py --port PORT --capture scout.png` to capture directly. Air compatibility depends on your build and remains unverified.

**Account risk.** [Supercell prohibits gameplay automation](https://supercell.com/en/safe-and-fair-play/) and can permanently ban accounts. Keep live play manual. The optional ADB input routine is for permitted test environments. It has no feedback loop or screen recognition to recover from mistaps.

<details>
<summary>Preview a test sequence</summary>

Export a plan from the app. The following one-camp example uses fictional pixel coordinates. For a test screen, measure from the upper left, provide one slot and drop point per camp, and include each required troop and entry side. Save as `calibration.json`.

```json
{
  "size": [1280,720],
  "slots": [{"switch":[180,578],"select":[180,653]}],
  "picker": {"Baby Dragon":[350,415]},
  "drops": {"NW":[240,190]}
}
```

Run `python air.py --plan plan.json --calibration calibration.json` to print the taps. It assumes each camp has a switch button and that selecting a replacement closes the picker. It orders tanks before wall breakers, ranged support and air troops. Only an explicit `--execute --port PORT` plus typed confirmation sends the sequence once. Screen dimensions must match. There is no matchmaking or continuous play.

</details>

The queue, result history and up to 80 template patches stay in `~/.builderscout/`. Back up that directory to keep your records. The Git repository contains public links, timestamps and numerical weights. Uploaded screenshots stay local.

This material is unofficial and is not endorsed by Supercell. See [Supercell’s Fan Content Policy](https://supercell.com/en/fan-content-policy/).
