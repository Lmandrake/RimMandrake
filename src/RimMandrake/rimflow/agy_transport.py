"""Pure agy argv/environment/discovery/reply transport, shared by independent readers and judges."""
import json
import os
import shlex
import shutil

def local_agy():
    return shutil.which("agy") or next((p for p in [os.path.expanduser("~/.local/bin/agy")] if os.path.exists(p)), None)


# danger=Linux refuses one argv string of 131072 bytes or more (MAX_ARG_STRLEN) and agy reads no prompt from stdin;
# evidence=FlowWorks's 166,836-byte fix brief ended every start `[Errno 7] Argument list too long` (2026-12-14), the
# third caller of this class after detached_helper.ARG_BRIEF_MAX and role_launch. It ends no work: a longer prompt goes
# to a file and the argument names the file.
ARG_PROMPT_MAX = 100_000
PROMPT_FILE = "agy_prompt_whole.md"


def prompt_fits(prompt):
    return len(prompt.encode("utf-8")) < ARG_PROMPT_MAX


# danger=a prompt written as one long line would ride whole in the argument again and break the kernel's bound above;
# evidence=selftest_agy_prompt_fits_argv's 185 KB brief is one line. It ends no work: a longer first line is left out.
TITLE_MAX = 200


def prompt_file_instruction(path, prompt=""):
    """The short argument that names the brief's file. The first line of `prompt` leads it (its title, job_title.titled):
    Gemini's list shows a conversation by its first line."""
    title = prompt.partition("\n")[0].strip()
    lead = title + "\n" if title and len(title) <= TITLE_MAX else ""
    return lead + ("Your whole brief is in one file, because it is too long for this line: %s\n"
            "Read that file completely before any other act, in parts if your reader cuts a long file, to its last "
            "line. Then do what the file says. The file is your brief; this line only points at it." % path)


def prompt_argument(prompt, folder, name=PROMPT_FILE):
    """Pass a short prompt inline or write the complete oversized prompt to a file in folder."""
    if prompt_fits(prompt):
        return prompt
    if folder is None:
        raise ValueError("an oversized agy prompt requires a spill folder")
    path = os.path.join(os.path.abspath(folder), name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(prompt)
    return prompt_file_instruction(path, prompt)


# agy starts each command of a run as `<shell> -c <command>` with a terminal as input, whatever input agy itself has
# (measured, agy 1.6.4, 2026-12-25: bash on Archmagi and Guardian, zsh on the Work Desktop). A command that reads its input then
# waits for good. These two variables make that shell replace a terminal with an empty input. Every door that starts
# agy takes its environment from command_env (selftest_agy_command_input.py).
NO_INPUT_DIR = "no_command_input"
_HERE = os.path.dirname(os.path.abspath(__file__))


def _no_input(folder):
    """-> the variables for the start files in `folder` (the no_command_input folder of a checkout)."""
    return {"BASH_ENV": os.path.join(folder, "bashenv.sh"), "ZDOTDIR": folder}


def command_env(env=None):
    """-> a copy of `env` (default: this process's environment) for an agy process."""
    env = dict(os.environ if env is None else env)
    before = env.get("ZDOTDIR")
    if before and os.path.basename(before) != NO_INPUT_DIR:
        env["RM_ZDOTDIR_BEFORE"] = before        # no_command_input/.zshenv gives it back to the command
    env.update(_no_input(os.path.join(_HERE, NO_INPUT_DIR)))
    return env


def remote_command_env(clone):
    """-> the same variables as shell assignments, for the script that starts agy on the agy host; `clone` is the
    checkout on that host."""
    folder = "%s/src/RimMandrake/rimflow/%s" % (clone, NO_INPUT_DIR)
    return " ".join("%s=%s" % (k, shlex.quote(v)) for k, v in _no_input(folder).items())


def agy_args(prompt, model, resume=None, folder=None):
    prompt = prompt_argument(prompt, folder)
    args = ["--print=" + prompt, "--model", model, "--output-format", "json", "--dangerously-skip-permissions"]
    return args + (["--conversation", resume] if resume else [])


def parse_reply(result, who="Gemini reader (agy)", *, error_cls=RuntimeError):
    """-> (conversation id, response text) of one `agy --print --output-format json` call, or CouldNotLook with its cause."""
    out, err = (result.stdout or "").strip(), (result.stderr or "").strip()
    reply = None
    for line in reversed(out.splitlines()):
        try:
            reply = json.loads(line)
            break
        except ValueError:
            continue
    refused = reply.get("response") if isinstance(reply, dict) and reply.get("status") != "SUCCESS" else None
    if refused is not None and not isinstance(refused, str):
        refused = json.dumps(refused)           # an error object, whatever its shape
    said = "; ".join(x for x in (err, refused) if x)
    if result.returncode or not isinstance(reply, dict):
        raise error_cls("%s exited %s: %s" % (who, result.returncode, said or out[-300:] or "no output"))  # cut-ok: error tail
    if reply.get("status") != "SUCCESS" or not reply.get("conversation_id") or not isinstance(reply.get("response"), str):
        raise error_cls("%s returned no result (status %s): %s" % (who, reply.get("status"), said or out[-300:]))  # cut-ok: error tail
    return reply["conversation_id"], reply["response"]

