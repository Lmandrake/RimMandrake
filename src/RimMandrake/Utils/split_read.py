"""split_read.py - a range scene's read in steps, so one read error loses only the bars of its own step.

Page: design/specs/2026-12-15-scene-telemetry/boundary.md §Range (rule 4: a scene keeps testing after its first fault
when later claims do not depend on it). Tests: src/RimMandrake/Utils/selftest_split_read.py.

Before: a scene module's read() was one step; any raise in it left every bar of the scene unread (24 of 35 range scenes
had 2+ bars; first_fault_census.py). A module that reads in Split steps declares SPLIT_READ = "<why its steps share no
state>" for the census, and its selftest plants a raise in one step.

    split = Split()
    a = split.run("runA", read_a)                   # -> read_a() or None when it raised
    b = split.run("runB", read_b, fresh=True)       # fresh: the step starts from state no earlier step can have left
    readings = {...}                                # bars of a step that raised: split.unread(bar, "runA")
    split.mark(readings, {bar: step})               # each reading of a step after an error names that error

What still stops the whole scene: a BaseException that is not an Exception (a cancel), and a fault that poisons the
range (scene_range.Poisoned, or any error whose text starts 'SITE:'): after those nothing on the range can be read.
Split(keep_on_site=True) ends the scene at a 'SITE:' error without raising it: no later step runs, the error is the
scene's read error, and the steps that finished before it keep their readings (boundary rule
a-site-stop-keeps-the-finished-steps).
"""
import traceback


def stops(exc):
    """True when the error ends the whole scene (module doc)."""
    return (not isinstance(exc, Exception) or type(exc).__name__ == "Poisoned"
            or str(exc).lstrip().startswith("SITE:"))


class Split(object):
    def __init__(self, keep_on_site=False):
        self.keep_on_site = keep_on_site
        self.site_stop = None   # the 'SITE:' error that ended the scene under keep_on_site; later steps do not run
        self._skipped = set()
        self.errors = []        # [{"step", "why", "failure_text"}] in the order they happened
        self._after = {}        # step -> [earlier error steps whose leavings it may have started on]

    def run(self, step, fn, *args, fresh=False, **kwargs):
        """fn(*args, **kwargs), or None when it raised an Exception that does not stop the scene."""
        if self.site_stop is not None:
            self._skipped.add(step)
            return None
        if not fresh and self.errors:
            self._after[step] = [e["step"] for e in self.errors]
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            site = self.keep_on_site and type(exc).__name__ != "Poisoned" and str(exc).lstrip().startswith("SITE:")
            if stops(exc) and not site:
                raise
            if site:
                self.site_stop = exc
            self.errors.append(dict(step=step, why="%s: %s" % (type(exc).__name__, exc), text=str(exc),
                                    failure_text="".join(traceback.format_exception(type(exc), exc, exc.__traceback__,
                                                                                    limit=-3))))
            return None

    def error(self, step):
        return next((e for e in self.errors if e["step"] == step), None)

    def after(self, step):
        """-> the steps that raised before `step` began (empty for a fresh step or before any error)."""
        return list(self._after.get(step, ()))

    def unread(self, bar, step=None):
        """The UNMEASURED reading of a bar whose step raised (step None: a bar no step can be named for, after any
        error of the scene). The error is its evidence: a read error is never a FAIL."""
        if step is not None and step in self._skipped:
            stop = self.errors[-1]  # No step runs after the SITE error.
            why = "unread: read step %s skipped after %s raised %s" % (step, stop["step"], stop["why"])
            return dict(value="UNMEASURED", evidence=dict(why=why, bar=bar, read_error=stop))
        e = (self.error(step) if step else (self.errors[0] if self.errors else None)) or dict(
            step=step, why="the step returned no reading")
        steps = [step] if step else [x["step"] for x in self.errors]
        return dict(value="UNMEASURED", evidence=dict(why="unread: read step %s raised %s" % (", ".join(map(str, steps)),
                                                                                        e["why"]),
                                                       bar=bar, read_error=e))

    def mark(self, readings, steps_of=None):
        """Name the scene's read errors on each reading that does not carry one itself. steps_of {bar: step or [steps]}:
        a reading names under `read_after_error` the errors its steps began after (none for a step before the first
        error). Without steps_of the module cannot place a bar, so every reading names them under `scene_read_errors`."""
        if not self.errors:
            return readings
        for bar, reading in readings.items():
            if not isinstance(reading, dict) or not isinstance(reading.get("evidence"), dict) \
                    or reading["evidence"].get("read_error"):
                continue
            if steps_of is None:
                reading["evidence"]["scene_read_errors"] = [e["step"] for e in self.errors]
                continue
            steps = steps_of.get(bar) or ()
            after = sorted({a for st in ([steps] if isinstance(steps, str) else steps) for a in self.after(st)})
            if after:
                reading["evidence"]["read_after_error"] = after
        return readings


def read_errors(readings):
    """-> the distinct read errors named in a scene's readings (scene_range records each as a fault)."""
    out, seen = [], set()
    for reading in (readings or {}).values():
        e = reading.get("evidence", {}).get("read_error") if isinstance(reading, dict) and isinstance(
            reading.get("evidence"), dict) else None
        if isinstance(e, dict) and e.get("step") not in seen:
            seen.add(e.get("step"))
            out.append(e)
    return out
