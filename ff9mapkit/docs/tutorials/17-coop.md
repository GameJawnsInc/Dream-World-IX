# 17 — Play FF9 together: co-op in the Workspace

```toml
[tutorial]
track = "D"
goal = "Set up two PCs so a friend can join your FF9 game: they follow your screens, conversations and battles, and command a party member you hand them."
requires = ["game", "gui", "engine-bundle"]
```

Co-op lets two people play the real FF9 story together. The **host** plays their own save as
normal. The **guest**'s game follows along: when the host changes screens the guest is pulled with
them, conversations play on both screens, and in battle the guest commands the party members the
host hands them, from FF9's own battle menu. The guest's own save is never touched.

Co-op is in **beta**. If something goes wrong, report it on
[GitHub](https://github.com/GameJawnsInc/Dream-World-IX/issues).

## 1. Set up both PCs (once)

Both players do this.

1. Own FINAL FANTASY IX on Steam or GOG, and install [Memoria](https://github.com/Albeoris/Memoria)
   the normal way. Memoria comes first: the next step patches it.
2. Download `DreamWorldIX-Setup.exe` from the
   [latest release](https://github.com/GameJawnsInc/Dream-World-IX/releases/latest) and run it.
   Tick **Install the Memoria engine patches**. Co-op needs them even though the option only
   mentions forked fields. The originals are backed up first.
3. Open **Dream World IX (Workspace)** from the Start menu and go to **Play ▸ Co-op**.
4. Check the **This PC** card: `game` shows your FF9 folder and `engine` says up to date. If either
   row is amber, click **Open Setup & health…** and fix it there.

Both PCs must run the **same** engine version. Mismatched engines refuse to pair.

## 2. Host: start a session

![The Co-op tab set up to host — ① Host, ② Over the internet, ③ the party position your friend commands, ④ They appear as Auto, ⑤ Start hosting](../../../docsite/assets/shots/coop-host_mist.png)

(The numbered markers are drawn on the picture on the docs site; each step also names its control.)

1. Under **Who is playing on this PC?** choose **Host: I play my save** (①).
2. Under **How do you connect?** choose **Over the internet** (②).
3. Under **Your friend in your battles**, tick the party position your friend will command (③).
   Position 2 is a good start. Your friend never gets the character you walk as: if the story seats
   that character in their position, they get the next member instead. Set **They appear as** to
   **Auto** (④) so your friend looks like that party member on both screens.
4. Click **Start hosting** (⑤). The first time takes about a minute. Your session code is copied
   to the clipboard: send it to your friend. The code is your PC's own and stays the same each time
   you host. A code you once used to join a friend is never reused when you host.
5. Keep the Workspace open while you play (it carries the connection), then launch FF9 and load
   your save.

You can change the battle settings mid-session: change them and click **Apply now**.

## 3. Guest: join

1. On the **Co-op** tab choose **Guest: I join a friend's game** and **Over the internet**.
2. Paste the host's code into **Host's session code** and click **Join game**.
3. Keep the Workspace open, then launch FF9 and load any save. Once the two games pair, yours jumps
   to the host's screen.

While you're paired:

- You're pulled along whenever the host changes screens, and conversations play in step: the host's
  presses turn the pages and pick the choices.
- In the host's battles you command the party members they handed you, or watch if they handed you
  none.
- On the early world maps of disc 1 you walk your own copy on foot beside the host, and each of you
  sees the other. Going into places, boarding vehicles and travelling from the full map stay the
  host's: if you press an entrance you hear a buzz and see "Your partner leads the way. You'll join
  them at their next stop." When the host walks into a place, you rejoin them there from wherever you
  are. While the host rides or is in a world-map scene, and on the later world maps, the host drives:
  you wait where you are and rejoin them at their next stop.
- To walk on the world map, both games need the same world map: the same mod folders and the same
  language. If they differ, you follow the host as before, and a line on your screen names what
  differs. Keep `[Graphics] WorldTPS` the same on both PCs too, or one of you walks faster.
- You can climb the room's own ladders and take its jumps yourself, the ones that only move you, so you
  aren't stuck at the bottom while the host climbs. Doors, chests, people and anything else that moves
  the story stay the host's: pressing them does nothing on your screen. Ladders that could take you
  onto a spot that starts something when you walk onto it are left off the list. If you still set
  something off, or pick up an item hidden at the top of a ladder, it plays on your screen only: it
  changes nothing in the host's game or your own save, and your game catches up with the host's at
  the next screen.
- When both builds have it (both PCs on the 1.0.0b24 engine bundle or newer, the
  `dwix-custom-memoria-*.zip` on the Releases page), the
  main menu opens on a copy of the host's party, view only. You can look through the items, key items,
  abilities, equipment, status and the Folklore (or Journal), and sort the item list for yourself
  until the menu closes, but nothing you pick changes anything: a choice that would plays the refusal
  sound, and Order, Party, Card and Config are greyed. "View only: your partner's game makes the
  changes." shows at the top while it is open. It opens once you have followed the host into a
  location, on foot; when it can't open, a line on your screen says why. It closes by itself when the
  host leaves the screen, starts a battle or a scene, or goes to the title, or when the session ends,
  and a line says why. With an older build on either side there is no main menu, as before.
- There is no saving. When the session ends, your game reloads your own autosave:
  the one it made of your own game the moment your partner came online, so you go back to that screen
  (from its entrance) with your progress up to then. If that autosave was skipped (the
  `AutoSaveOnlyAtMoogle` or `DisableAutoSave` option is on, or you were in the middle of a scene), it
  reloads your last own autosave instead.

**If you get left behind,** press **F11**, or hold the left stick in (**L3**) for about a second. On
the host's screen it puts you where they are standing; on another screen it takes you to theirs. On the
world map it takes you to the host's screen, or, if they aren't on one, you join them at their next
stop. It works only while you can move: not in a menu, during a conversation, a cutscene or a screen
change, or partway up a ladder or jump you started yourself, which ends on its own. If you are ever
stuck partway up one, press **~** to open the debug menu and click **Reload field** on its **Go** tab.
Holding L3 hasn't been tested on real controllers yet; if it does nothing on yours, use F11 (some
PlayStation controllers report that button as Share). When it refuses outside a menu, `Memoria.log` in
your FF9 folder has a `teleport-to-host declined` line that says why.

## 4. Stop

Click **Turn co-op off** on both PCs. The game goes back to solo play.

## Same home network instead of the internet

If both PCs are on the same network, you can skip the relay.

- **Host:** choose **On the same home network**, then **Start hosting**.
- **Guest:** choose **On the same home network**, type the host's LAN IP into **Host's LAN IP**,
  then **Join game**. The host can find their IP by running `ipconfig` and reading the IPv4 Address.

When Windows asks about FF9 and the network, allow it on **Private** networks only, on both PCs.

## If it doesn't work

- **The engine row is amber:** one PC has an older engine. Run **Open Setup & health…** on it and
  install the engine patches from the same release as your friend.
- **The games never pair:** check that both PCs show the same code, and that neither side clicked
  **Turn co-op off**. The **Connection log** at the bottom of the tab shows what the link is doing.
- **Someone else got into your game, or the log says two hosts are on one code:** host with a fresh
  code. With the Workspace still open, run `ff9mapkit coop host --new-code --no-bridge` once in a
  terminal (`--no-bridge` keeps the Workspace's connection; without it a second one starts beside
  it). Then click **Start hosting** again: it keeps the new code and copies it. Send your friend
  the new code.
- **Command-line instead:** the tab runs `ff9mapkit coop host` and `ff9mapkit coop join <code>`
  underneath; `ff9mapkit coop -h` lists every option.
