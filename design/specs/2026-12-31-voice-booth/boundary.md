# BOUNDARY: the voice booth, Design Version 0.1.0

Code: `src/RimMandrake/Utils/sound/booth.py` (build, server, picks), `src/RimMandrake/Utils/sound/booth_page.html` (the
page), `src/RimMandrake/Utils/sound/booth_dsp.py` (from a voice to a beast), `src/RimMandrake/Utils/sound/booth_animals.py`
with `booth_animals.txt` (which animals, in what order, with which hints). Tests:
`src/RimMandrake/Utils/sound/selftest_voice_booth.py`. Unit: `src/RimMandrake/Utils/systemd/rm-voice-booth.service`.

The user records animal sounds with his own voice. The page shows one animal, its size beside a person and one hint for
each call. After a take the user hears it raw and then changed in three or four ways, and keeps what is good.

## ACCEPTS (the only inputs the booth is built for)

- **one-user-one-window.** One person, in Chrome on the machine that serves the folder.
- **a-take.** WAV, 48000 Hz, one channel, 16 or 24 bit, at most two minutes. The page makes it.
- **our-animals.** The races of `src/**/Defs` that the game would let sound like nothing, like an animal of the base
  game, or like a stand-in of the sound roster. `booth_animals.txt` names the kind of each one.

## PROMISES

- **changes-are-clean.** No change adds hiss, noise or bit steps, and none cuts the top of the wave off: for a voice with
  nothing over 3 kHz, all that a change puts over 14 kHz lies more than 55 dB under the whole.
- **room-is-taken-out.** The noise of a room under a take is gone from the pauses of the changed sound.
- **even-loudness.** The loudest 0.4 seconds of a changed sound is at most -17 LUFS, its peak at most -1 dBFS, and it ends
  after 9 seconds.
- **bigger-animal-deeper-voice.** A bigger body gives a deeper voice; the buttons Smaller and Bigger move it for one animal.
- **poor-take-is-no-fault.** A silent, empty, very short or constant take breaks no change.
- **faults-of-a-take-are-named.** Loud room, cut-off top, no sound, very quiet, too short: each in plain words.
- **three-or-four-changes.** Each kind of animal has three or four different changes, each with a title and one line.
- **every-animal-is-there.** Each animal that needs a voice is on the page, shares the voice of a named one, or is named as
  mute. A new animal with no kind makes `build` exit 1 and name it.
- **order.** The animals whose sounds the user refused on 2026-12-31 come first, then the most heard.
- **take-is-on-the-disk-at-once.** The server writes a take as it was sent, with its animal and call, before it answers.
  It is still there after the server is killed. A take with a lost record is found again.
- **take-is-never-overwritten.** Another sound under the same name is refused. Hiding a take keeps the file.
- **keep-and-let-go.** Keep copies the changed sound into `kept/`; the same button lets it go.
- **only-this-machine.** The server listens on 127.0.0.1, answers no other host name, and takes nothing from the page of
  another site. The browser refuses to send anything from this page to another address.
- **bad-calls-in-words.** A wrong name, path or file is refused with a reason; a disk that refuses a take is said.
- **alive-only-when-it-answers.** `alive.json` is written only after the page and the list came through the port.
- **picks-to-the-roster.** `picks --add` gives each kept sound to `./sound` as a candidate. It locks nothing.
- **one-key.** Space starts and ends a take. The take starts 0.2 seconds before the key. He then hears it raw and in each
  change. The key ends any sound that plays.
- **go-on-later.** The page opens again at the call where he was, with all takes.
- **take-survives-a-dead-server.** When the server is down the take waits in the browser, also when the page is closed,
  and is saved when the server is back.
- **warns-of-room-and-microphone.** Before a take the page says that the room is loud, or that the microphone gives nothing.
- **true-microphone.** The page asks for the sound with no echo, noise or level treatment, and does not choose an input that
  records the loudspeakers.

## DOES NOT SURVIVE (not promised)

- **a-change-that-is-ugly.** A program hears hiss and cut tops. Only the user hears that a beast sounds like a slowed man.
- **two-windows-at-once.** Both save their takes; neither shows the takes of the other before it is loaded again.
- **the-loss-of-the-disk.** The takes stand on one disk until `picks --add` and a commit bring the kept ones into the store.
- **a-phone-or-another-computer.** The page needs the microphone of the machine that serves it.
- **the-game.** No race def names these sounds yet. That is a job of the sound roster and the mods.

## How the changes were chosen

Four ways to a bigger or smaller throat were compared on five free recordings, blind, with Gemini as listener. The tape
(another speed: throat, pitch and time together) won on all five; WORLD, Rubber Band and PSOLA sounded phasey, metallic or
hissing. All changes therefore stand on the tape. Changes that Gemini heard as dirty in three later rounds were taken out:
near copies on top of each other, a rattle, a rebuilt mouth, a slide.
