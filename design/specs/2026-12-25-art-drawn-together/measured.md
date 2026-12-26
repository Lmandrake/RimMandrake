# Measured: art pictures drawn several to a request (2026-12-25, Codex 0.167.0, gpt-6.3-astra)

"Present way": one Codex request for each picture; the agent reads the image skill, draws, copies, resizes and looks.

| reading | jobs | present way | program finishes, 1 to a request | program finishes, several to a request |
|---|---|---|---|---|
| seconds of a drawing slot per picture | 1571 / 22 / 28 | 64 | 51 | 41 |
| pictures that came back | | 1450 of 1459 | 22 of 22 | 28 of 32; 4 of 4 after a change of the request's words |

Blind pairs (`picture_judge.py`: the same order, two pictures, the judge does not know which is which):

| trial | jobs | present way better | new way better | equal | usable: present / new |
|---|---|---|---|---|---|
| program finishes, 1 to a request, prompts word for word | 22 | 9 | 10 | 3 | 21 / 20 |
| 4 to a request, prompts word for word, no turned views | 25 | 7 | 9 | 9 | not split out |
| 4 to a request, turned views of a master, prompts word for word | 7 | 6 | 1 | 0 | not split out |
| 2 to a request, turned views of a master, the agent writes the prompt | 16 | 8 | 6 | 2 | 14 / 16 |
| 2 to a request, canon reference attached, the agent writes the prompt | 8 | 3 | 5 | 0 | 8 / 7 |

What follows from it:

- A program finishes as well as the agent. The prompt of a job is as good as the one that an agent makes of it, except for turned views.
- Codex runs the image calls of one request in turn, also when the script asks for all at once. Several to a request save the turns
  around the drawing. Pictures side by side need several requests.

## In the art service itself (2026-12-25, evening, jobs of the real queue)

| reading | present way, 9:32 to 10:02 PM PST | both steps on, 10:06 to 10:23 PM PST |
|---|---|---|
| drawing slots (Archmagi 8, Guardian 12) | 20 | 20 |
| pictures done | 370 | 313 of 316 |
| pictures an hour with a full queue | 740 | 1640 (10:10 to 10:15) |
| seconds of a slot per picture | 95 | 42 |
| input tokens per picture | 102,000 | 15,600 |
| output tokens per picture | 725 | 136 |
| points of the Codex week per 100 pictures | 2.2 (46 pictures to a point) | 1.2 (86 pictures to a point) |
| processor time of Archmagi | 193 min for 1030 pictures | 9 min for 316 pictures |

The three that failed: two refused by the safety system of the image service, one stopped by the size check of a job that asked for
"shrunken a little". No picture came back under another job's name (every picture of the first 210 was looked at beside its id).

Five of 198 pictures with a clear ground had a grey fog round the subject, out to the edge of the canvas. Since then `art_finish.py`
refuses such a render and the picture is drawn again.

## How many requests at once

| requests at once | jobs | refusals for asking too often | seconds from one picture to the next in a request | first picture of a request |
|---|---|---|---|---|
| 20 | 313 | 0 | 37 | 50 |
| 40 (Archmagi 12, Guardian 28) | 80 | 0 | 32 | 75 |

The image service is no slower at 40. The first picture of a request waits longer when all requests start in the same second. Set: 40
(Archmagi 8, Guardian 32), about 3,000 pictures an hour while the queue is full (computed: 40 slots, 48 s a picture at four to a
request). More was not tried: at that speed one hour uses about 35 points of the Codex week, so the week is the limit now, not the
count.
