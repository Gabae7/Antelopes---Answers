# Antelopes & Answers

A live, Kahoot-style quiz game. One person hosts a quiz on their computer;
players join from their own phone/laptop browser using a 5-digit room code,
pick a pixel-art avatar, and compete for points in real time.

Built with Flask + Flask-SocketIO (WebSockets) and SQLite for saved quizzes.

Released under the MIT License (see [LICENSE](LICENSE)).

## Download and play (no Python needed)

The game comes as a ready-to-run app for **Windows** and **Mac**. Open the
repo's **Releases** page (right side of the GitHub page) and download the
zip for your computer under **Assets**:

| Computer | Download |
|---|---|
| Windows 10 / 11 | `AntelopesAndAnswers-windows.zip` |
| Mac with Apple Silicon (M1, M2, M3, M4…) | `AntelopesAndAnswers-mac-apple-silicon.zip` |
| Mac with an Intel chip (older Macs) | `AntelopesAndAnswers-mac-intel.zip` |

Not sure which Mac? Apple menu > **About This Mac**: "Chip: Apple M…" is
Apple Silicon, "Processor: Intel" is Intel.

**Windows** ([1-minute video](docs/how_to_download_and_play.mp4)):

1. Right-click the zip > **Extract All** > **Extract**.
2. Open the folder and double-click **AntelopesAndAnswers.exe**.
   - "Windows protected your PC"? Click **More info > Run anyway**.
   - Windows Firewall asks? Click **Allow access**.
3. The host screen opens in your browser at **http://localhost:5000**.
   Close the small black window to stop the game.

**Mac:**

1. Double-click the zip to unzip it, then drag **AntelopesAndAnswers**
   into **Applications** (optional).
2. Double-click the app. The first time, the Mac says it can't check it
   (it isn't signed by Apple): click **Done**, open **System Settings >
   Privacy & Security**, scroll down and click **Open Anyway**, then
   **Open Anyway** again. (Older macOS: right-click the app > **Open**.)
3. If it asks to use your Documents folder, click **Allow**.
4. A small window opens and the host screen opens in your browser at
   **http://localhost:5050**. Close the window or click **Stop game** to
   stop the game.

Players then scan the QR code on the host screen with their phones. More
detail: "Windows app" and "Mac app" below (both say "run without PyCharm").

| | Windows | Mac |
|---|---|---|
| Host screen | http://localhost:5000 | http://localhost:5050 |
| Saved quizzes | `data` folder next to the .exe | Documents > Antelopes & Answers |
| Stop the game | Close the black window | Close the small window / **Stop game** / Cmd+Q |
| Public link (optional) | `cloudflared.exe` in the `tools` folder | `brew install cloudflared`, or `cloudflared` in Documents > Antelopes & Answers > tools |

## Getting the code (GitHub)

The project is kept in a private GitHub repository. To work on it, the
owner has to add you first (**Settings > Collaborators** on GitHub).

- **In PyCharm:** **File > New > Project from Version Control**, paste the
  repository's URL, and press **Clone**. Then continue with step 3 below.
- **From a terminal:** `git clone <repository URL>`

What is *not* in the repository (see `.gitignore`), because it belongs to
each computer:

- `data/`: your saved quizzes (`quizzes.db`) and question pictures. A fresh
  copy starts with no quizzes; export a quiz to CSV to share it.
- `.venv/` and `.idea/`: your Python environment and PyCharm settings.
- `build/`, `dist/` and `tools/cloudflared*`: the built Windows and Mac
  apps and the public-link program.

Share the built apps as a GitHub Release, not by committing them.

### Making a Release (the downloadable Windows and Mac apps)

GitHub builds the apps for you, so nobody needs to build them by hand:

1. Push your latest changes.
2. On GitHub, open **Actions > Build Windows app > Run workflow**, type a
   version such as `v0.2.3`, and press **Run workflow**.
3. Then open **Actions > Build Mac app > Run workflow**, type the **same**
   version, and press **Run workflow**.
4. After about 5-10 minutes the **Releases** page has three zips:
   `AntelopesAndAnswers-windows.zip` (the file the how-to video tells
   players to download), `AntelopesAndAnswers-mac-apple-silicon.zip` and
   `AntelopesAndAnswers-mac-intel.zip`. Running a build again with the same
   version replaces its zip; a new version makes a new Release. (Pushing a
   tag such as `v0.2.4` runs both builds at once.)

The steps are in `.github/workflows/build-windows.yml` and
`.github/workflows/build-mac.yml`. Each installs `requirements-build.txt`,
runs `build_exe.py` on a GitHub computer of that kind, checks that the app
starts, and uploads the zip. The Release's download instructions come from
`docs/release_notes.md`.

## Opening in PyCharm

1. Unzip the project, or clone it from GitHub (see above).
2. In PyCharm: **File > Open...** and select the `antelopes_and_answers` folder.
3. Set up a Python interpreter for the project if PyCharm doesn't do it
   automatically: **File > Settings** (Mac: **PyCharm > Settings**) >
   **Project: antelopes_and_answers > Python Interpreter > Add Interpreter >
   Add Local Interpreter > Virtualenv Environment > New environment**.
4. Open the Terminal tab in PyCharm and install dependencies:

   ```
   pip install -r requirements.txt
   ```

   If `pip` gives a "running scripts is disabled" error (Windows), use
   `.venv\Scripts\python -m pip install -r requirements.txt` instead.
   On a Mac, if `pip` isn't found, use `python3 -m pip install -r requirements.txt`.
5. Right-click `run.py` and choose **Run 'run'** (or run `python run.py` in
   the terminal).
   - **"No module named 'flask'"?** The Run button is using a different
     Python. Go to **Run > Edit Configurations**, select `run`, and pick
     the interpreter whose path ends in *this* project's
     `.venv\Scripts\python.exe` (Mac: `.venv/bin/python`).
   - **Updating from an older version?** Run
     `pip install -r requirements.txt` again: v0.2.0 added
     `better-profanity` (the name filter). Without it the game still runs,
     but only your own lists in `name_filter/` are used.
   - Each newly unzipped copy needs this setup once. To avoid redoing it,
     copy a new version's files over your existing folder instead, keeping
     its `.venv` and `data` folders.
6. You should see the server start on `http://0.0.0.0:5000` (on a Mac:
   port `5050`, because AirPlay already uses 5000).
7. **For campus Wi-Fi**, install cloudflared once so players can join from
   any network. See "Public link" under Playing below.

## Windows app (run without PyCharm)

You can turn the game into a normal Windows program that anyone can run by
double-clicking, with no Python or PyCharm needed.

**Build it** (once per new version) from the PyCharm terminal in this folder:

```
pip install -r requirements-build.txt
python build_exe.py
```

After a minute or two you get:

- `dist/AntelopesAndAnswers/`: the app folder. Double-click
  `AntelopesAndAnswers.exe` inside it to play.
- `dist/AntelopesAndAnswers-windows.zip`: the same folder zipped, ready to
  share or upload to GitHub Releases.

**What happens when someone runs it:** a small window opens showing the host
link and "close this window to stop the game", and the host screen opens in
their browser. If the game is already running, it just opens the browser.
The first time, Windows Firewall may ask about network access: choose
**Allow**, or players' phones can't connect.

**Their files live next to the .exe:**

- `data/`: saved quizzes and question pictures (back this up).
- `name_filter/`: the blocked / allowed word lists (copied there on first run,
  edit them in Notepad).
- `tools/`: optional; put `cloudflared.exe` here for the public link.

To update, unzip the new version and copy your `data` and `name_filter`
folders into it.

Notes:

- Build on Windows to get a Windows app (PyInstaller makes an app for the
  system it runs on). Running `build_exe.py` on a Mac makes the Mac app
  (see "Mac app (run without PyCharm)"); on Linux it makes a Linux app.
- `build/` and `dist/` are left out of Git (see `.gitignore`); share the zip
  through GitHub Releases rather than committing it.
- Some antivirus programs are suspicious of new, unsigned apps made with
  PyInstaller. If Windows SmartScreen shows "Windows protected your PC",
  click **More info > Run anyway**.
- Running from PyCharm works exactly as before; nothing changes there.

## Mac app (run without PyCharm)

The Mac version is a normal Mac app, `AntelopesAndAnswers.app`, with a
small window instead of the Windows black window. GitHub builds it (see
"Making a Release"); a Mac app can only be built on a Mac. To build one on
your own Mac: `pip install -r requirements-build.txt` then
`python build_exe.py` (use a Python from python.org or Homebrew that
includes Tk). It makes `dist/AntelopesAndAnswers.app` and
`dist/AntelopesAndAnswers-mac-apple-silicon.zip` (or `-mac-intel.zip`).

There are two zips because Macs have two kinds of chips: **Apple Silicon**
(M1, M2, M3, M4…) and **Intel** (older Macs). Apple menu > **About This Mac**
shows which one a Mac has.

**What happens when someone runs it:** the download and first-run steps are
under "Download and play" at the top. A small window opens ("The game is
running", with **Open host screen**, **Open quizzes folder** and **Stop
game**) and the host screen opens in the browser at
**http://localhost:5050**. If the game is already running, it just opens
the browser. Closing the window, **Stop game** or Cmd+Q ask first, then
stop the game.

**Port 5050 on Macs:** macOS's AirPlay Receiver already uses port 5000, so
on a Mac the game uses **5050** (also when run from PyCharm on a Mac). Set
`AAA_PORT` to use another port.

**Their files live in Documents > Antelopes & Answers** (a Mac app can't
keep files inside itself): `data/` (quizzes and pictures; back this up),
`name_filter/` and `tools/`. If the Mac says no to Documents, the folder is
made in `~/Library/Application Support/Antelopes & Answers` instead. To
update, replace the app; the quizzes stay where they are.

**Public link on a Mac:** install cloudflared with Homebrew
(`brew install cloudflared`) or put the `cloudflared` file in
Documents > Antelopes & Answers > tools. The app finds either.

## Avatars — do you need to do anything?

**No extra setup needed.** The 30 pixel-art antelope avatars are already
included in the project, inside `app/static/avatars/`. As long as you
unzip/import the *whole* project folder (not just individual code files),
the avatar images come with it and Flask serves them automatically.

If you ever want to double-check they're there, or add your own:

1. In PyCharm's file tree on the left, expand `app` > `static` > `avatars`.
2. You should see 30 files named `avatar_01_classic_tan.png` through
   `avatar_30_ghost.png`.
3. To add another avatar, drop a new 256x256 `.png` into that same folder,
   named like `avatar_31_my_name.png`. The game picks up every
   `avatar_*.png` file automatically (in file-name order); there is no list
   to edit.
4. Restart the server (`run.py`) after adding files.

## Theme: Desert Southwest

> **Phones:** swiping no longer makes the scene jump or flash. The scene is
> sized for the full screen (address bar hidden) and pinned to the bottom, so
> the address bar sliding in and out doesn't redraw it, and pull-to-refresh /
> the rubber-band bounce is turned off on every page (`overscroll-behavior` in
> `style.css`). Players can still refresh from the browser menu if needed.

Every page has an animated pixel-art desert behind it: a striped retro sun
(a moon with twinkling stars and shooting stars in dark mode), mesas,
saguaros, a rolling tumbleweed, and a pronghorn that sprints across now and
then. An antelope mascot stands on the ground and reacts to the game:

- **Title and menus:** idle, bobbing and blinking.
- **Player lobby:** "Waiting for the host..." speech bubble.
- **After each question (player):** cheers with the points earned, or looks
  sad on a wrong answer or when time runs out.
- **Host screen:** lobby player count, who's in the lead, and the winner.
- It hides during questions so it never covers the answers.

Notes:

- Everything is drawn in code (`app/static/js/theme.js`), so there are no
  extra image files and it runs fine on a Raspberry Pi.
- Headings use the **Press Start 2P** pixel font, bundled in
  `app/static/fonts/` (free under the SIL Open Font License, included as
  `PressStart2P-OFL.txt`). No internet is needed.
- If a device has "reduce motion" turned on (an accessibility setting on
  phones and computers), the scene and mascot stay still.
- Pages can control the mascot from JavaScript with
  `AAA.mascot('idle' | 'cheer' | 'sad' | 'hidden', 'bubble text')`, or set
  its starting state with `{% block mascot %}` / `{% block bubble %}` in a
  template.

## Music and sound effects

All music is original soft chiptune **made in code** (`app/static/js/chiptune.js`)
and played by the browser, so there are no audio files, no licensing, and it
works offline. Sound plays **only on the host's computer**; players' phones
stay silent.

| Screen | Song |
|---|---|
| Title, menus, quiz editor, How to Play, Settings, host lobby | Mesa Morning |
| Every question (including the answer race) | Heat Shimmer |
| Mesa Climb standings | Ledge Lullaby |
| Wanted Posters final results | Tumbleweed Trot |

Sound effects: player joins, button clicks, game start, question appears,
time's up, race hoofbeats, correct-answer flag, poster drops, drumroll, and
the winner fanfare.

- Music fades smoothly between screens, and the menu song picks up where it
  left off as you move between menu pages.
- The **speaker button** in the top-right corner mutes/unmutes everything.
  **Settings** has the same on/off switch plus music and effects volume
  sliders. All are remembered in that browser.
- Browsers only allow sound after a click on the page, so if music doesn't
  start right away, it begins with the host's first click.
- **Changing songs:** the screen-to-song list is at the top of
  `app/static/js/sound.js` (`AAA_SONGS`). There are 13 songs to choose from in
  `chiptune.js` (e.g. `porch_swing`, `desert_starlight`, `canyon_echo`,
  `cactus_bloom`, `summit_view`, `golden_hour`, `sheriffs_toast`,
  `oasis_night`). The unused effects (`answers`, `tick`, `allin`, `hop`,
  `rankup`) are still in `chiptune.js` if you want to add them later.

## Players who leave (and come back)

If a player's game page is off screen for more than **5 seconds** (they
switch apps, lock their phone, or close the tab), or their connection drops,
they're taken out of the game:

- They don't count toward "x/y answered" and can't answer, so the question
  ends as soon as everyone still playing has answered instead of waiting for
  the timer.
- They keep their points and still show in the standings, final results and
  results download.
- In the lobby, their tile disappears until they come back.

Shorter breaks (a notification, a quick glance at another app) don't count.

**Coming back:** opening the game again on the **same phone and browser**
puts them back in as the same player with their score: switching back to the
tab, reloading, or scanning the QR code again all work (the name they type is
ignored mid-game). If a question is already under way they see
"You're back! You'll join in on the next question." and play from the next
one. In the lobby, going back to the join page lets a player change their name
or avatar without leaving a duplicate tile.

How it works: each phone saves a random ID in the browser (localStorage) for
that room code, so the server recognizes it. A different phone, a private
window or cleared browser data counts as a new player, who can only join
before the game starts.

To change the 5 seconds, edit `AWAY_GRACE_SECONDS` in `app/game.py`. Dropped
connections are noticed within about 15 seconds (`ping_interval` and
`ping_timeout` in `app/__init__.py`).

## Blocked names (name filter)

Players can't join with an inappropriate name. If they try, the join page
says "That name isn't allowed. Please choose a different name." and they can
type a new one. The server checks again when they join, so going around the
join page doesn't work either. Blocked names never show up on the big screen.

**Where the word list comes from:** the
[better-profanity](https://github.com/snguyenthanh/better_profanity) Python
package (MIT license, installed by `requirements.txt`). It includes a list of
about 900 English swear words and slurs and catches common disguises like
`sh1t`, `p0rn` and `b*tch`. On top of that, the game:

- splits names that are written together: `BigJerk`, `big_jerk` and
  `big.jerk` are checked as "big jerk";
- sees through spaced-out letters, including extra spaces, tabs and
  invisible characters: `f u c k`, `F   U  C K`, `sh it`, `b i t c h`,
  `f.u.c.k` and `Big a s s` are all blocked. Pieces of 1–2 letters are glued
  back together, so normal names like "Ana L" or "Al Ex" still work;
- removes accents and look-alike letters (`fúck`, `Ｆｕｃｋ`);
- catches the worst words even when they're hidden inside a longer name
  (`xXfuckXx`, `FUUUCK`, `sh1tlord`).

### Changing the lists

Edit the three text files in the **`name_filter`** folder (next to `run.py`).
One word per line; lines starting with `#` are notes. Capital letters don't
matter. **Changes work right away, with no restart**, and they're kept when you
copy a new version over your folder (just keep your edited files).

| File | What it's for | Example |
|---|---|---|
| `blocked_words.txt` | Extra words to block, as whole words. Leetspeak is caught too. | Add `butt` to block "Big Butt", "BigButt" and "8utt", while "Butterfield" is still fine. |
| `blocked_anywhere.txt` | Words blocked even *inside* other words. Only use words that never appear in real names. | `fuck` blocks "xxFUCKxx". Don't add `ass` here, or "Cassidy" gets blocked. |
| `allowed_words.txt` | Exceptions: names that get blocked by mistake. | `wang` (a common surname) is already here. Add `dick` or `scunthorpe` if you need them. |

Real names that the downloaded list blocks: Dick, Weiner, and names that
contain a word from `blocked_anywhere.txt` (Scunthorpe, Shitake). Add them to
`allowed_words.txt` if a student needs one.

**Testing a name** without starting a game: open
`http://localhost:5000/play/check-name?name=Some%20Name` in a browser
(port 5050 on a Mac).
`"ok": true` means it's allowed.

The code is in `app/name_filter.py`. No filter is perfect: someone can still
get creative, so the lobby's kick button (✕) is still there for anything it
misses.

## Question type announcement

Before each question's text appears, the antelope mascot pops up on the big
screen and on every phone to announce what kind of question it is:
**Multiple Choice** ("Pick one answer"), **True or False**, or **Select All**
("Select all that apply"), with a small badge of the answer tiles.

- It takes the first 2 seconds of the normal 5-second reading time, so games
  don't get any longer. Players then have about 3 seconds to read the question
  before the answers appear.
- A small label (for example **SELECT ALL**) stays next to the timer for the
  whole question.
- To change the timing, edit `ANNOUNCE_SECONDS` in `app/game.py` (keep it
  smaller than `BUFFER_SECONDS`). The wording is in `static/js/shapes.js`.

## Player reactions

Between questions and on the final results, players can send a reaction from
their phone that floats up on the big screen for about 2 seconds:
**Love, Cool, So Sad, Champion, Sleepy and Hmm...** (8-bit antelopes based
on the mascot).

- Players can react on the answer result screen ("Correct!" / "Not quite!")
  and on the final results screen, **once per screen**. After they pick one,
  the other buttons gray out until the next question's results.
- Reactions show over whatever the host is showing (the Antelope Race, the
  standings, or the Wanted Posters). They have no names or avatars and make
  no sound.
- **Turning them off:** in the lobby, click **Player reactions: On** to
  switch it to Off before pressing Start. The setting is locked once the game
  starts.
- The server enforces the rules too (one per player per screen, only on
  those screens, only the 6 allowed reactions), so nobody can spam the screen.
- At most 40 reactions are on screen at once; extras are skipped.
- To change the art, edit `static/js/reactions.js`. The allowed names are also
  listed in `REACTION_IDS` in `app/game.py`; keep the two in sync.

## Host tools: answer details and results download

- **Projector-friendly questions:** while a question is up, the host screen
  switches to a full-screen layout that fits any screen size (1024x768 up to
  1920x1080 and beyond) without scrolling. Question text and answers scale
  with the screen. Picture questions show the picture smaller, above the
  answers in one row (2, 3 or 4 answers) or 3x2 (6 answers); questions
  without a picture use a big 2-column grid (3 answers: one row of 3). A small **End game** button in the
  top-left corner (with a confirmation) replaces Cancel during the game.
- **Lobby:** on a laptop or projector the lobby fills the screen, with the
  QR code, link and room code on the left and the players on the right. Each
  player gets a tile with their avatar and name, newest first, under a
  "12 players joined" heading. Tiles get smaller as the class fills up, so
  30 players fit at 1024x768 and up without scrolling. On narrow windows the
  lobby stacks top to bottom.
- **Kicking players (lobby only):** each player tile in the host lobby has an
  **X** button in its corner. Click it once and it turns into **Kick?**; click again
  within 3 seconds to remove that player (otherwise it cancels). The
  player's phone shows "The host removed you from this game." with a Back to
  Home button. Kicked players can join again (handy if someone needs to fix
  their name or avatar). Kicking isn't available once the game starts.
- **Answer totals ("Antelope Race"):** when a question ends, the host screen
  first shows the question in big text and one wide lane per answer (in its
  color, with its shape and text). A pixel antelope runs out along each lane,
  farther the more players picked that answer, and the count ticks up. Then
  the correct lane(s) get a ✓ and the others fade. Press **Show Scores** to move on to the
  scoreboard. This is host-screen only; phones don't show it. Drawn by
  `app/static/js/race.js`.
- **Standings ("Mesa Climb"):** pressing **Show Scores** shows the top 5
  players standing on the ledges of a pixel mesa, with the leader on the
  summit beside a flag. Each round the antelopes hop to their new ledges,
  scores count up, and a green ▲ or red ▼ badge shows how many spots each
  player moved since the last question. Only the top 5 are shown (the
  subtitle says e.g. "top 5 of 12"). Drawn by `app/static/js/mesa.js`. The
  final Results screen is unchanged.
- **Final results ("Wanted Posters"):** at the end of the game the top 3
  get Old-West wanted posters on a wooden wall: 3rd and 2nd drop in, then
  after a drumroll from the mascot the champion's larger poster with a gold
  sheriff star. The "bounty" is their final score. Everyone else is listed
  underneath in one column that scrolls if it's long, and the **Download
  Results (CSV)** button is right below. Drawn by `app/static/js/posters.js`.
  (Players' phones still show their own final placement as before.)
- **Answer details:** after each question, the host's scoreboard has a
  **Show answer details** button. It opens a list of every player with a
  check (correct), X (wrong), ~ (partly right on multi-select), or dash (no
  answer), plus the answer(s) they picked in that answer's shape and color.
  It starts closed every question, so it stays off the projector unless the
  host opens it. Only the host's screen receives this data; players' phones
  never do.
- **Download results:** once the quiz is over, the final Results screen has
  a **Download Results (CSV)** button. Each row is a player with their rank,
  score, totals (correct / partial / wrong / no answer), and their answer and
  result for every question. Players who left mid-game are kept and marked
  "(left)". The download isn't available while the quiz is still running.
- **Host lock:** only the browser that pressed Host can run that game. If
  anyone else opens the host link, they're sent to the Join page instead, so
  a player can't take over the game or see the answer details.
  (Because of this, run the whole game from the same browser you started it
  in.)

## Finding quizzes

The **Edit Quiz** and **Host** lists have a search box and a sort menu.

- Search looks through quiz names, questions, and answer options as you type.
  It ignores capital letters and accents ("cafe" finds "Café"), and if you
  type several words, it shows quizzes containing all of them. When a word
  matches inside a question or answer, that question is shown under the quiz
  with the match highlighted. Press Esc to clear.
- Sort by newest, oldest, name A-Z, or most/fewest questions. The choice is
  remembered in that browser.
- Each quiz shows its number of questions and the date it was created.
- The code is in `app/templates/_quiz_list.html` and `app/static/js/quiz_list.js`.

## Pictures in questions

Any question can have one picture (optional), e.g. "What plant is this?".

- In the quiz editor, use **+ Add a picture** under the question text: click
  to pick a file, or drag one onto it. JPG, PNG, GIF, and WebP are supported.
  Use **Change picture** / **Remove picture** to swap or drop it, then Save.
- Big photos are shrunk automatically (to 1600 pixels on the longest side)
  before uploading, so they load quickly, even on a Raspberry Pi.
- During a game, the picture shows on the **host's big screen** under the
  question when the answer choices appear (not during the few seconds
  players spend reading the question). Phones show just the answer tiles.
- Pictures are stored in `data/images/` (next to `data/quizzes.db`). Back up
  both together if you move the game to another computer. Pictures that no
  quiz uses anymore are deleted automatically.
- Duplicated quizzes keep their pictures. **CSV import/export is text only**,
  so pictures aren't included in exported files.

## Duplicating a quiz

Open a quiz in **Create > Edit Quiz** and press **Duplicate Quiz**. This makes
a full copy named "Copy of <quiz name>" (or "Copy of <quiz name> (2)" if that
name is already used) and opens the copy, so you can rename and change it
without touching the original. The copy is made from the last *saved*
version; you'll get a warning if you have unsaved changes.

## Importing and exporting quizzes (CSV)

You can build quizzes in Excel or Google Sheets and import them, or export a
quiz to edit, back up, or share.

- **Import:** Create > **Import Quiz (CSV / Kahoot)**, choose a `.csv` file, and
  optionally change the quiz name (it defaults to the file name). If a quiz
  with that name exists, the new one is saved as "Name (2)"; nothing is ever
  overwritten. If any row has a problem, nothing is imported and the screen
  lists each problem by row number.
- **Export:** open a quiz in Create > Edit Quiz and press **Export CSV**. It
  downloads the last *saved* version (you'll get a warning if you have
  unsaved changes).

One quiz per file, one row per question, in this column order (the header
row is optional):

```
Question,Type,Answer 1,Answer 2,Answer 3,Answer 4,Answer 5,Answer 6,Correct
Fastest land mammal in North America?,MC,Bison,Pronghorn,Coyote,Elk,,,2
Saguaros grow naturally in Arizona.,TF,,,,,,,True
Found in the Sonoran Desert?,MS,Saguaro,Polar bear,Gila monster,Penguin,Javelina,,"1, 3, 5"
```

- **Type:** `MC` multiple choice (2-4 answers), `TF` true/false
  (answer columns can be blank), `MS` multi-select (3-6 answers).
- **Correct:** the answer number (`2`). Multi-select lists 2-4 numbers
  (`1, 3, 5`). True/False also accepts `True` or `False`.
- In Excel use **File > Save As > CSV UTF-8**; in Google Sheets use
  **File > Download > Comma-separated values**.
- The code lives in `app/csv_io.py`.

## Importing from Kahoot (PDF)

A kahoot can be brought in from a PDF of its Kahoot details page, including
the correct answers and each question's picture.

1. On **create.kahoot.it**, open the kahoot so its details page lists every
   question with its answers (the list view, one answer per row).
2. Print the page (**Ctrl+P**) and choose **Save as PDF** or **Microsoft
   Print to PDF**.
3. Create > **Import Quiz (CSV / Kahoot)**, choose the PDF, and press
   **Import**. Leave the name blank to use the kahoot's title.

What comes in:

- **Quiz** questions become multiple choice (2-4 answers). A Quiz question
  with more than one correct answer becomes **Select All That Apply**.
- **True or false** questions become True/False.
- Other Kahoot types (Puzzle, Poll, Type answer, Slider, Open-ended, ...)
  can't be played here. The import lists them (and anything else it can't
  bring in) and asks **Continue import** or **Cancel**; continuing imports
  everything else.
- Pictures are cut out of the PDF at high resolution and saved like
  uploaded pictures.

How it reads the PDF (`app/kahoot_pdf.py`): pages are drawn with
**pypdfium2**. If the PDF has real text (Chrome/Edge "Save as PDF"), that
text is used as-is. Some printers ("Microsoft Print to PDF" often does
this) save each page as a picture only; then the words are read with
**RapidOCR**, a free offline text reader (no internet needed). That takes
a few seconds per page, and a word can occasionally be misread, so look
over the quiz in the editor afterward. An answer's color square tells it
apart from the question, and the green check / red X at the end of its row
tells whether it's correct. PDFs that show the questions as cards side by
side aren't supported; switch the details page to the list view first.

Both packages are in `requirements.txt` (`pip install -r requirements.txt`)
and are bundled into the Windows and Mac apps by `build_exe.py`.

## Playing

New players can tap **How to Play** on the title screen (or the "New here?
How to play" link on the Join page) for an illustrated, phone-friendly
guide: joining, picking an avatar, the question types, and how scoring
works. Its timings and point values are read from `app/game.py`, so the
guide stays correct if you change them.

- On the host's computer, open **http://localhost:5000** (on a Mac:
  **http://localhost:5050**). The Windows and Mac apps open it for you.
- Go to **Create** to build a quiz:
  - Give it a name, click **Add Question**.
  - Type the question text, then pick a **Type** from the dropdown:
    - **Multiple Choice** — 4 fixed answer options, pick the correct one.
    - **True / False** — options are locked to True/False, pick the
      correct one.
    - **Multi-Select (2-4 correct)** — 3 to 6 answer options (use **Add
      Option** / the ✕ button to adjust), check 2 to 4 of them as correct.
  - Click **Save**.
- Go to **Play > Host**, choose your quiz, and you'll land on a screen with
  a room code and a link.
- On each player's device (phone, laptop, etc., connected to the same
  network as the host computer), **scan the QR code** on the host screen.
  It opens the Join page with the room code already filled in, so players
  just type a name and tap one of the 30 avatars.
  - No camera? Open the link shown under the QR code and type the room
    code instead.
  - The QR code and link automatically use the server's network address
    (e.g. `http://192.168.1.42:5000`) even if the host opened the game as
    `localhost`, since "localhost" on a phone points at the phone itself.

### Public link: players join from any Wi-Fi or phone data

Campus Wi-Fi often blocks devices from reaching each other, so phones can't
open the game on your computer directly. To fix that, the game can create a
free **Cloudflare Quick Tunnel**: a temporary public link like
`https://some-random-words.trycloudflare.com`. Players scan the QR code and
join from **whatever Wi-Fi or phone data they're already on**. No Cloudflare
account is needed.

How it works once set up:

- When you start the game (`run.py` or the Windows/Mac app), it starts the
  link by itself. After 5-15 seconds the console says
  `[public link] ready: https://...` (the Mac app has no console; just
  check the host lobby).
- The host lobby shows a green **"Players can join from any Wi-Fi or phone
  data"** note, and the QR code points at the public link. If you open the
  lobby before the link is ready, it switches over automatically.
- The link **changes every time** you start the game, and stops working when
  you stop it.
- If it can't connect (e.g. a network blocks Cloudflare), the game still
  works on the local network, and the lobby and console say why.
- Cloudflare describes Quick Tunnels as being for testing, with no uptime
  guarantee and a limit of 200 requests at once, which is plenty for a
  class. For a permanent link, see Cloudflare's "named tunnels" (needs an
  account and a domain).

**Safety:** anyone with the link can open the game, so **making, editing,
importing, deleting, and hosting quizzes only work on the computer running
the game**. Players arriving through the link (or the same Wi-Fi) can only
join and play; the Create and Host buttons are hidden for them. To manage
quizzes from another device on your network (e.g. a laptop managing the
Pi), add its address to the `HOST_IPS` setting, e.g. `HOST_IPS=192.168.1.20`.
Developer mode is also kept off while the link is on (see Settings below).

#### Setting it up on Windows (your laptop)

1. **Install cloudflared** (one time). Pick one:
   - In PyCharm's **Terminal** (or Command Prompt), run
     `winget install --id Cloudflare.cloudflared`, **or**
   - download `cloudflared-windows-amd64.msi` from
     https://github.com/cloudflare/cloudflared/releases/latest and run it, **or**
   - (no installer / no admin rights) download
     `cloudflared-windows-amd64.exe` from the same page, rename it to
     `cloudflared.exe`, and put it in a folder named `tools` inside the
     project (next to `run.py`).
2. **Restart PyCharm** so it sees the newly installed program.
3. **Run `run.py`** as usual. Within about 15 seconds the Run window should
   show `[public link] ready: https://....trycloudflare.com`.
4. Open http://localhost:5000, host a quiz, and check the lobby for the
   green note. Test it by scanning the QR code with a phone **on cellular
   data** (Wi-Fi off). If that works, it'll work on any Wi-Fi.

If the console says **"cloudflared not found"**, it wasn't installed or
PyCharm wasn't restarted; you can also point to it directly with the
`CLOUDFLARED_PATH` setting (the full path to `cloudflared.exe`). If it says
**"This network seems to block Cloudflare"**, that network blocks the
tunnel; try another network or a phone hotspot for the laptop. Only the
host computer needs that connection, and players can still use any Wi-Fi.

#### Setting it up on a Mac

1. **Install cloudflared** (one time). Pick one:
   - with [Homebrew](https://brew.sh): open **Terminal** and run
     `brew install cloudflared`, **or**
   - download `cloudflared-darwin-arm64.tgz` (Apple Silicon) or
     `cloudflared-darwin-amd64.tgz` (Intel) from
     https://github.com/cloudflare/cloudflared/releases/latest, double-click
     it to unpack, and put the `cloudflared` file in
     **Documents > Antelopes & Answers > tools** (Mac app) or in a `tools`
     folder next to `run.py` (PyCharm).
2. **Restart the game.** Open http://localhost:5050, host a quiz, and check
   the lobby for the green note. Test with a phone on cellular data.

If the downloaded file won't run, the Mac may be blocking it the same way
as the app: in Terminal, run `xattr -d com.apple.quarantine` followed by a
space and drag the `cloudflared` file into the window, then press Return.

#### Settings

Set these in PyCharm under **Run > Edit Configurations > Environment
variables** (or in your shell):

| Setting | What it does |
|---|---|
| `TUNNEL=off` | Don't create the public link (local network only). |
| `CLOUDFLARED_PATH=...` | Full path to cloudflared if it isn't found automatically. |
| `HOST_IPS=...` | Extra device addresses allowed to manage/host quizzes (comma-separated). |
| `PUBLIC_URL=...` | Force the address used in the QR code (overrides everything). |
| `AAA_PORT=5001` | Use another port (default 5000; 5050 on a Mac). |
| `AAA_DEBUG=1` | Developer mode: auto-reload on code changes plus Flask's error debugger. This **turns the public link off**, because that debugger must never be reachable from the internet. |

### Joining from other devices: troubleshooting

- **Use the public link** (above) on campus or any network you don't
  control. Without it, everyone must be on the same network as the server,
  and many school networks block that.
- **Windows firewall:** without the public link, Windows may ask whether to
  allow Python on the network the first time. Allow it for **Private**
  networks, or phones on the same Wi-Fi won't be able to connect.
- **Mac firewall:** if the Mac's firewall is on, it may ask whether to
  allow AntelopesAndAnswers (or Python) to accept incoming connections.
  Click **Allow**, or phones on the same Wi-Fi won't be able to connect.
- **Wrong address in the QR code?** Set `PUBLIC_URL` (see Settings), e.g.
  `PUBLIC_URL=http://raspberrypi.local:5000`.

### Running on a Raspberry Pi

The same code runs on a Pi 4. These steps set it up with the public link and
make the game start by itself whenever the Pi turns on.

1. **Copy the project** to the Pi (e.g. `/home/<you>/antelopes_and_answers`,
   where `<you>` is your Pi username). Bring the `data` folder too if you want
   your quizzes and pictures.
2. **Install the game's libraries** in a virtual environment. In a terminal
   on the Pi:

   ```
   cd ~/antelopes_and_answers
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```

3. **Install cloudflared.** Run `uname -m`. If it says `aarch64` (64-bit
   Raspberry Pi OS):

   ```
   curl -L -o cloudflared.deb https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64.deb
   sudo dpkg -i cloudflared.deb
   ```

   If it says `armv7l` (32-bit), use `cloudflared-linux-armhf.deb` instead.
4. **Try it:** `.venv/bin/python -u run.py`. Wait for
   `[public link] ready: https://...`, then press Ctrl+C to stop.
5. **Start automatically on boot.** Create a service file:

   ```
   sudo nano /etc/systemd/system/antelopes.service
   ```

   Paste this, replacing `<you>` with your username (3 places), then save
   (Ctrl+O, Enter, Ctrl+X):

   ```
   [Unit]
   Description=Antelopes & Answers quiz game
   After=network-online.target
   Wants=network-online.target

   [Service]
   User=<you>
   WorkingDirectory=/home/<you>/antelopes_and_answers
   ExecStart=/home/<you>/antelopes_and_answers/.venv/bin/python -u run.py
   Restart=on-failure
   RestartSec=5

   [Install]
   WantedBy=multi-user.target
   ```

   Then turn it on:

   ```
   sudo systemctl daemon-reload
   sudo systemctl enable --now antelopes
   ```

   To see the current public link or any problems:
   `journalctl -u antelopes -n 30` (or `-f` to keep watching). To restart
   it: `sudo systemctl restart antelopes`.
6. **Host from the Pi's own screen:** open the Pi's web browser to
   http://localhost:5000. (To manage quizzes from your laptop instead, add
   the laptop's address to `HOST_IPS`: add a line
   `Environment=HOST_IPS=192.168.1.20` under `[Service]`, then
   `sudo systemctl daemon-reload` and `sudo systemctl restart antelopes`.)

The Pi needs an internet connection for the public link. Without one, the
game still works for phones on the same network, and nothing else in the
game needs internet (the Socket.IO script and the pixel font are bundled).
- Once everyone has joined (you'll see their name and avatar appear on the
  host screen), click **Start**.
- Each question first shows just the question text for 5 seconds (time to
  read it), then the answer options appear and the timer starts:
  - **Multiple Choice / True-False**: tap an answer to submit instantly.
  - **Multi-Select**: tap every answer you think is correct (they
    highlight), then tap **Submit**.
  - Every answer tile has a pixel shape (triangle, diamond, circle,
    square, star, heart; True/False use a checkmark and an X). The same
    answer has the same shape on the host screen and on phones, so the host
    can say "it's the triangle!". Shapes are drawn by `app/static/js/shapes.js`.
  - Each answer also has its own color (same in light and dark mode):
    1 `#1d6d94` blue, 2 `#9e3f2b` red, 3 `#416841` green, 4 `#d1c63b`
    mustard, 5 `#74c8d2` light blue, 6 `#839a51` olive. True/False use
    colors 1 and 2. Text and shapes are white.
    The colors live in `app/static/css/style.css` (`.answer.c1` to `.c6`).
  - On multi-select, chosen answers get a thicker border and a checkmark
    badge in the corner.
- After everyone has answered (or time runs out), a scoreboard is shown.
  Scoring rewards both correctness and speed; multi-select questions use
  **partial credit** — you get credit proportional to how many correct
  options you picked, minus a penalty for any wrong ones you picked.
- After the last question, everyone sees the final **Results** screen with
  placements, avatars, and scores.

## Project layout

```
antelopes_and_answers/
  run.py                  Entry point - run this file
  LICENSE                 MIT License
  .gitignore              Files Git leaves out (data, .venv, builds...)
  .gitattributes          Line-ending rules for Git
  .github/workflows/build-windows.yml   Builds the Windows zip and publishes a Release
  .github/workflows/build-mac.yml       Builds the two Mac zips and adds them to the Release
  docs/release_notes.md   Download steps shown on each Release
  docs/how_to_download_and_play.mp4   1-minute video: download and play on Windows (Mac steps are in "Download and play")
  requirements.txt
  build_exe.py            Builds the Windows app (see "Windows app") or, on a Mac, the Mac app
  requirements-build.txt  Extra package needed only for building the app (PyInstaller)
  assets/icon.ico         The app's icon (Windows)
  assets/icon.icns        The app's icon (Mac)
  app/
    __init__.py            Flask app factory
    db.py                  SQLite storage for saved quizzes (mc/tf/ms)
    game.py                In-memory live game/room state + scoring logic
    routes.py               Page routes (title, play, create, host, join...)
    sockets.py              Socket.IO real-time events (join, start, answer...)
    network.py              Finds the join address; decides what counts as the host computer
    tunnel.py               Starts the Cloudflare public link (Quick Tunnel)
    csv_io.py               CSV import/export for quizzes
    kahoot_pdf.py           Import a quiz from a Kahoot details page saved as PDF
    name_filter.py          Blocks inappropriate player names (uses name_filter/*.txt)
    paths.py                Where data, word lists and tools live (project folder, next to the .exe, or Documents on a Mac)
    mac_window.py           The Mac app's small "game is running" window
    images.py               Question pictures: upload checks, storage, cleanup
    templates/              HTML pages (one per wireframe screen)
    static/
      css/style.css         Shared styling (GCU purple theme)
      js/socket.io.min.js   Socket.IO client (bundled so no internet is needed)
      js/theme.js           Animated desert scene + antelope mascot
      js/shapes.js          Pixel shapes shown on the answer tiles
      js/race.js            "Antelope Race" (Dust Trail) answer totals on the host screen
      js/mesa.js            "Mesa Climb" top-5 standings on the host screen
      js/posters.js         "Wanted Posters" final results on the host screen
      js/reactions.js       Player reaction art + the floating reactions on the host screen
      js/chiptune.js        Music + sound effects engine (all songs and effects)
      js/sound.js           Which song plays on which screen; volume, mute
      js/quiz_list.js       Search + sort for the quiz lists
      fonts/                Press Start 2P pixel font + its license
      avatars/               The 30 pixel-art antelope avatar PNGs
  name_filter/              Your editable blocked/allowed word lists (see "Blocked names")
  data/
    quizzes.db              Created automatically on first run (not in Git)
    images/                 Question pictures (created when you add one; not in Git)
```

## Notes / things you may want to extend

- Three question types are supported end-to-end: multiple choice
  (2, 3 or 4 answers: use Add Option / ✕ in the editor), true/false, and
  multi-select (2-4 correct answers, partial credit scoring). All three can
  be mixed within the same quiz.
- Live games are stored in memory only - if you restart the server mid-game,
  active rooms are lost. Saved quizzes in `data/quizzes.db` are unaffected.
- There's no login. Anyone with the room code can join a game, but
  creating, editing, deleting, and hosting quizzes only work on the
  computer running the game (see "Public link" above).
- Settings screen is currently a visual placeholder (matches the wireframe)
  and isn't wired up to anything yet.
- Avatars are chosen by the player at join time and are not currently
  editable mid-game.

## License

Antelopes & Answers is released under the MIT License. See [LICENSE](LICENSE).

Parts made by others keep their own licenses:

- **Press Start 2P** font: SIL Open Font License (`app/static/fonts/PressStart2P-OFL.txt`).
- **Socket.IO** client (`app/static/js/socket.io.min.js`): MIT License.
- Python packages from `requirements.txt` (Flask, Flask-SocketIO,
  better-profanity, segno, pypdfium2, RapidOCR, ...) are installed with pip
  and are covered by their own licenses.
