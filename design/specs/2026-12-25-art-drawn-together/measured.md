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
