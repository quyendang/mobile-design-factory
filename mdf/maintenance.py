"""Transient file leases. Kernel releases the lock even if a build is killed."""
from contextlib import contextmanager
import fcntl
import os
import shutil
import stat
import re
import time
from . import workflow
from .storage import folder, current, save, transaction


@contextmanager
def lease(home, project):
    if not re.fullmatch("[0-9a-f]{32}",project):
        raise ValueError("invalid project id")
    path=folder(home,"locks")/(project+".lock")
    fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("unsafe lease")
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("project already rendering") from None
        yield
    finally:
        os.close(fd)


def render_unlocked(a,db,home,root):
    from . import discovery,native,android
    pid,state=current(db,root)
    with lease(home,pid):
        with transaction(db):
            _,state=current(db,root)
            if state["phase"]!="render" or state["status"]!="pending":
                raise ValueError("need pending render phase")
            if discovery.scan(root,db,pid)[3]!=state["fingerprint"]:
                raise ValueError("inputs changed, resume to analyze again")
            from .intent import check_theme
            check_theme(state,getattr(a,"theme","light"))
            expected=(state["runId"],state["revision"])
            if getattr(a,"expected",expected)!=expected:
                raise ValueError("stale render request")
        adapter=android if state["framework"]=="Jetpack Compose" else native
        workflow.check(state)
        start=time.monotonic()
        # Keep the build receipt for diagnostics, but never checkpoint half a journey.
        original=state["artifacts"].copy()
        adapter.render(home,state,a)
        from .explore import after_render
        if state.get("calibrating") and state["status"]!="failed":
            state.pop("calibrating")
            state.update(phase="prototype",status="pending",freshTokens=True)
        else:
            after_render(state,home)
        if state["status"]=="failed":
            log=f'v{state.get("version",0)}-build.log'
            if log in state["artifacts"]:
                original[log]=state["artifacts"][log]
            state["artifacts"]=original
        workflow.elapsed(state,start)
        with transaction(db):
            _,latest=current(db,root)
            if (latest["runId"],latest["revision"])!=expected or discovery.scan(root,db,pid)[3]!=state["fingerprint"]:
                raise ValueError("project changed during render, discarded stale result")
            save(db,state,"render")
    return state


def usage(db,home,root,purge):
    pid,_=current(db,root)
    def count():
        return db.execute("SELECT count(*) FROM scan WHERE project=?",(pid,)).fetchone()[0]
    before=count()
    if purge:
        db.execute("DELETE FROM scan WHERE project=?",(pid,))
    disk=shutil.disk_usage(home)
    sizes={}
    for name in ("artifacts","workspaces","backups","exports"):
        base=home/name
        if base.is_symlink():
            raise ValueError("unsafe storage path")
        sizes[name]=sum(p.lstat().st_size for p in base.rglob("*") if not p.is_symlink() and p.is_file())
    return dict(projectId=pid,cacheEntries=count(),purged=before-count(),homeBytes=sizes,
                freeBytes=disk.free,lowSpace=disk.free<3*1024**3)
