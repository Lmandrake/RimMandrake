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

## The cheaper model for the request: gpt-6.2-sol against gpt-6.3-astra (2026-12-25, night)

The question: does `gpt-6.2-sol`, as the model that writes the image request, give pictures as good as `gpt-6.3-astra`, and what does
each take of the Codex week?

How it was read: 20 finished jobs of the last day (creatures, plants, ground, buildings, items, 5 turned views; no person or race),
drawn once with each model by the art daemon's own code over a trial queue outside the live one, four to a request, on Guardian, the
model given as a parameter of the run. The live queue was empty before and after each set. The same Gemini judge
(`picture_judge.py`, `gemini-4-neon-high`) compared each pair twice without the model's name, the two pictures in swapped places the
second time. The judge is not calibrated for this question.

Which pictures the model can change at all: for 11 of the 20 the job's prompt goes to the image tool word for word, so the model
writes nothing that the picture is made from. For 9 (turned views and pictures that follow a canon reference) the model writes the
image prompt.

| reading (first pass / second pass) | gpt-6.3-astra | gpt-6.2-sol | equal |
|---|---|---|---|
| all 20 pairs, wins | 10 / 10 | 10 / 10 | 0 / 0 |
| 11 word-for-word pairs, wins (chance only) | 5 / 4 | 6 / 7 | 0 / 0 |
| 9 pairs where the model writes the prompt, wins | 5 / 6 | 4 / 3 | 0 / 0 |
| 11 word-for-word pictures, accepted | 10 / 10 | 10 / 10 | |
| 9 pictures with the model's prompt, accepted | 9 / 9 | 5 / 6 | |

| reading | gpt-6.3-astra | gpt-6.2-sol |
|---|---|---|
| pictures delivered | 20 of 20 | 20 of 20 |
| refused by the image service | 0 | 0 |
| renders refused by the finishing program | 1 (grey fog, on a word-for-word prompt; drawn again) | 0 |
| seconds for a picture, median; mean | 49; 53 | 50; 50 |
| input tokens for a picture (of which cached) | 13,900 (9,900) | 17,300 (10,900) |
| output tokens for a picture | 212 | 231 |
| Codex credits for the text of a picture | 1.12 | 0.40 |
| the week meter across the set of 20 | 67% to 68% used | 68% to 68% used |

Credit rates for a million tokens (input, cached input, output; OpenAI's Codex pricing page, read 2026-12-25): astra 200, 10, 1000;
sol 50, 2.5, 250.

The price. The meter moves in whole percents and 20 pictures move it by less than 2 points, so the tokens of the Codex session files
were counted instead. Points are COMPUTED, not read: the two readings of the art service above (2.2 points for 100 pictures at 3.85
text credits a picture, 1.2 at 1.02, from the session files of both machines) give about 0.84 point for 100 pictures that does not
depend on the text, and 0.0035 point for a text credit.

| computed | gpt-6.3-astra | gpt-6.2-sol |
|---|---|---|
| points of the Codex week for 20 pictures | about 0.25 | about 0.20 |
| points for 100 pictures | about 1.2 | about 1.0 |

The saving is about 0.2 point for 100 pictures (from 0.1 to 0.4, since each of the two meter readings behind it is good to about
one point). It is small because most of the price of a picture does not go to the model that writes the request.

What differed in the pictures that the judge did not accept from sol (both passes: the Vekka shoulder blades, the giant mangrove,
the north view of the fang leaf; one pass: the north view of the fermenting vessel, a view on which either picture can be argued
for). The prompt that sol wrote for the mangrove asked the image tool to keep the reference's proportions and count of
limbs, and the picture copies the reference tree; astra's asked for many trunks grown together, as the order did. Sol's prompt for
the shoulder blades gave a height in pixels and the humps came out low.

Recommendation: keep `gpt-6.3-astra`. Sol saves about a sixth of the price and loses on the pictures where the model's own words
make the picture. If that sixth is wanted: sol for requests of word-for-word prompts only, astra for requests where the model writes
(15% to 19% of the last day's jobs). No picture can change for a word-for-word prompt. This needs a second model role in code; no
setting and no code was changed by this test. The sample is 9 such pictures, drawn once.
