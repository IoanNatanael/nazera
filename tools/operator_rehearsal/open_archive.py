"""Private detached archive entry. No ambient-path command or live launch."""

def run_session(owner,permit,commands):
    """Trusted provisioner only; explicit finite operation enum, no path input."""
    if type(commands) is not tuple or not 1<=len(commands)<=16:
        return None
    if any(type(c) is not tuple or len(c)!=2 or type(c[0]) is not str for c in commands):
        return None
    from project_archive_shelf import ArchiveShelf
    shelf=ArchiveShelf(owner,permit)
    results=[]
    for op,name in commands:
        results.append(shelf.command(op,name))
    # Positive explicit CLOSE is required by the trusted harness; a sequence
    # cannot give back a reusable shelf or owner capability.
    if commands[-1]!=('CLOSE',None):
        shelf.command('CLOSE');return None
    return tuple(results)


def main():
    # No CLI path/digest supplied by an untrusted caller mints a permit.
    print('HOLD_ARCHIVE: independently approved private fixture required')
    return 3

if __name__=='__main__':raise SystemExit(main())
