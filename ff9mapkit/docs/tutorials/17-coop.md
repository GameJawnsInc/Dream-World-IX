# 17 — Play FF9 together: co-op in the Workspace

```toml
[tutorial]
track = "D"
goal = "Set up two PCs so a friend can join your FF9 game: they follow your screens, conversations and battles, and command a party member you hand them."
requires = ["game", "gui", "engine-bundle"]
```

Co-op lets two people play the real FF9 story together. The **host** plays their own save as
normal. The **guest**'s game follows along. When the host changes screens the guest is pulled with
them, and conversations play on both screens. In battle the guest commands the party members the
host hands them, from FF9's own battle menu. The guest's own save is never touched.

Co-op is in **beta**. If something goes wrong, report it on
[GitHub](https://github.com/GameJawnsInc/Dream-World-IX/issues).

## 1. Set up both PCs (once)

Both players do this.

1. Own FINAL FANTASY IX on Steam or GOG, and install [Memoria](https://github.com/Albeoris/Memoria)
   the normal way. Memoria comes first, because the next step patches it.
2. Download `DreamWorldIX-Setup.exe` from the
   [latest release](https://github.com/GameJawnsInc/Dream-World-IX/releases/latest) and run it.
   Tick **Install the Memoria engine patches**. Co-op needs them even though the option only
   mentions forked fields. The original files are backed up first.
3. Open **Dream World IX (Workspace)** from the Start menu and go to **Play ▸ Co-op**.
4. Check the **This PC** card. `game` should show your FF9 folder and `engine` should start with
   "co-op engine installed". If either row is amber, click **Open Setup & health…** and fix it there.

Both PCs must run the **same** engine version, or the games refuse to pair. Both also need the same mods.

## 2. Host: start a session

![The Co-op tab set up to host — ① Host, ② Over the internet, ③ the party position your friend commands, ④ They appear as Auto, ⑤ Start hosting](../../../docsite/assets/shots/coop-host_mist.png)

1. Under **Who is playing on this PC?** choose **Host: I play my save** (①).
2. Under **How do you connect?** choose **Over the internet** (②).
3. Under **Your friend in your battles**, tick the party position your friend will command (③).
   Position 2 is a good start. Your friend never gets the character you walk as. If the story puts
   that character in their position, they get the next member instead.
4. Set **They appear as** to **Auto** (④), so your friend looks like that party member on both screens.
5. Click **Start hosting** (⑤). The first time takes about a minute. Your session code is copied to the
   clipboard. Send it to your friend. The code stays the same each time you host from this PC.
6. Keep the Workspace open while you play, because it carries the connection. Then launch FF9 and load
   your save.

You can change the battle settings during a session. Change them and click **Apply now**.

## 3. Guest: join

1. On the **Co-op** tab choose **Guest: I join a friend's game** and **Over the internet**.
2. Paste the host's code into **Host's session code** and click **Join game**.
3. Keep the Workspace open, then launch FF9 and load any save. Once the two games pair, yours jumps
   to the host's screen.

The rest of this section is what to expect as the guest.

### Screens, conversations and battles

- You're pulled along whenever the host changes screens.
- Conversations play in step. The host's presses turn the pages and pick the choices.
- In the host's battles you command the party members they handed you. If they handed you none, you
  watch.

### Walking around

- You can climb a room's ladders and take its jumps yourself, as long as they only move you.
- Doors, chests, people and anything else that moves the story stay the host's. Pressing them does
  nothing on your screen.
- A ladder that leads to a spot where something starts when you step on it doesn't work for you either.
- If you still set something off, or pick up an item hidden at the top of a ladder, it plays on your
  screen only. It changes nothing in the host's game or your own save. Your game catches up with the
  host's at the next screen.

### The world map

- On the early world maps of disc 1 you walk on foot beside the host, and each of you sees the other.
- Going into places, boarding vehicles and travelling from the full map stay the host's. If you try to
  enter a place, you hear a buzz and see "Your partner leads the way. You'll join them at their next
  stop."
- When the host walks into a place, you rejoin them there from wherever you are.
- While the host rides or is in a world-map scene, you wait where you are and rejoin them at their next
  stop. On the later world maps you always wait like this.
- To walk, both games need the same world map: the same mod folders and the same language. If they
  differ, you wait for the host's next stop instead, and a line on your screen names what differs.
- Keep `[Graphics] WorldTPS` in `Memoria.ini` the same on both PCs, or one of you walks faster.

### The main menu

You can open the main menu and look at the host's party, but not change anything. Both PCs need the
1.0.0b24 engine patches or newer. If either is older, the guest has no main menu.

- You can look through items, key items, abilities, equipment and status, and the Folklore or Journal
  page if it is there. You can also sort the item list for yourself until the menu closes.
- A choice that would change something plays the refusal sound. Order, Party, Card and Config are
  greyed. "View only: your partner's game makes the changes." shows at the top.
- It opens once you have followed the host into a location, and only on foot. When it can't open, a line
  on your screen says why.
- It closes by itself when the host leaves the screen, starts a battle or a scene, or goes to the title,
  and when the session ends. A line says why.

### Saving and leaving

There is no saving while you're paired. When the session ends, your game reloads your own autosave. It
made that autosave when your partner came online, so you go back to the screen you were on then, at its
entrance, with your progress up to then.

That autosave is skipped if you were in the middle of a scene, or if the `AutoSaveOnlyAtMoogle` or
`DisableAutoSave` option is on. Your game then reloads your last own autosave instead.

### If you get left behind

Press **F11**, or hold the left stick in (**L3**) for about a second.

- On the host's screen, it puts you where they are standing. On another screen, it takes you to theirs.
- On the world map, it takes you to the host's screen. If they aren't on one, you join them at their next
  stop.
- It works only while you can move. It does nothing in a menu, during a conversation, a cutscene or a
  screen change, or partway up a ladder or jump you started, which ends on its own.
- If you are ever stuck partway up one, press **~** to open the debug menu and click **Reload field** on
  its **Go** tab.
- L3 hasn't been tested on real controllers yet, and some PlayStation controllers report that button as
  Share. If it does nothing on yours, use F11.
- If F11 does nothing and you aren't in a menu, look in `Memoria.log` in your FF9 folder for a
  `teleport-to-host declined` line. It says why.

## 4. Stop

Click **Turn co-op off** on both PCs. The game goes back to solo play.

## Same home network instead of the internet

If both PCs are on the same network, the games can connect directly.

- **Host:** choose **On the same home network**, then **Start hosting**.
- **Guest:** choose **On the same home network**, type the host's LAN IP into **Host's LAN IP**,
  then **Join game**. The host can find their IP by running `ipconfig` and reading the IPv4 Address.

When Windows asks about FF9 and the network, allow it on **Private** networks only, on both PCs.

## If it doesn't work

- **The engine row is amber:** that PC has an older engine, or none. Click **Open Setup & health…** on it
  and install the engine patches from the same release as your friend.
- **The games never pair:** check that both PCs show the same code, and that neither side clicked
  **Turn co-op off**. The **Connection log** at the bottom of the tab shows what the link is doing.
- **Someone else got into your game, or the log says two hosts are on one code:** host with a fresh
  code.
  1. With the Workspace still open, run `ff9mapkit coop host --new-code --no-bridge` once in a terminal.
     `--no-bridge` stops it from starting a second connection beside the Workspace's.
  2. Click **Start hosting** again. It keeps the new code and copies it.
  3. Send your friend the new code.

The tab runs `ff9mapkit coop host` and `ff9mapkit coop join <code>`. `ff9mapkit coop -h` lists every
option.
