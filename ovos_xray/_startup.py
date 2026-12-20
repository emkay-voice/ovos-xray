"""Run at Python's start-up by ovos_xray.pth, in every process of this
environment: in ovos-core's own process it waits for ovos-core's intent
service to be imported, and switches the x-ray on there (install()). It must
never break a start-up, so anything that goes wrong is left alone.

OVOS_XRAY=1 forces it on in any process, OVOS_XRAY=0 off."""
import importlib.abc
import importlib.util
import os
import sys

#: the module whose import means ovos-core is starting
SERVICE = "ovos_core.intent_services.service"


def _program() -> str:
    """This process' program: "ovos-core", or ovos_core for python -m ovos_core."""
    args = []
    try:
        with open("/proc/self/cmdline", "rb") as f:
            args = [a.decode(errors="replace") for a in f.read().split(b"\0") if a]
    except OSError:
        args = list(sys.argv or [])
    for i, a in enumerate(args):
        if a == "-m" and i + 1 < len(args):
            return args[i + 1]
    names = [os.path.basename(a) for a in args[:2]]
    return next((n for n in names if n.startswith(("ovos-core", "ovos_core"))), names[0] if names else "")


def wanted() -> bool:
    """Is this ovos-core (or forced on/off)?"""
    forced = os.environ.get("OVOS_XRAY")
    if forced in ("0", "1"):
        return forced == "1"
    return _program().split(".")[0] in ("ovos-core", "ovos_core")


class _Then(importlib.abc.MetaPathFinder):
    """Calls install() right after SERVICE has been imported."""

    def find_spec(self, name, path, target=None):
        if name != SERVICE:
            return None
        sys.meta_path.remove(self)   # find it the ordinary way, once
        spec = importlib.util.find_spec(name)
        if spec is None or spec.loader is None:
            return spec
        plain = spec.loader.exec_module

        def exec_module(module):
            plain(module)
            try:
                from ovos_xray import install
                install()
            except Exception:   # pragma: no cover - never break ovos-core's start
                pass
        spec.loader.exec_module = exec_module
        return spec


def start():
    if not wanted():
        return
    if SERVICE in sys.modules:   # already imported (OVOS_XRAY=1 in a running process)
        from ovos_xray import install
        install()
    else:
        sys.meta_path.insert(0, _Then())


try:
    start()
except Exception:   # pragma: no cover
    pass
