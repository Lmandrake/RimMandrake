"""Pure agy argv/discovery/reply transport, shared by independent readers and judges."""
import json
import os
import shutil

def local_agy():
    return shutil.which("agy") or next((p for p in [os.path.expanduser("~/.local/bin/agy")] if os.path.exists(p)), None)


def agy_args(prompt, model, resume=None):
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

