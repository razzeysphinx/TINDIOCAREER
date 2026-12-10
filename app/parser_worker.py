"""Bounded subprocess entry point; not a full OS sandbox."""
import sys

def main():
    try:
        if sys.platform.startswith("linux"):
            import resource
            resource.setrlimit(resource.RLIMIT_CPU,(5,5))
            resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
            resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        from .core import MAX_BYTES, extract_text
        data=sys.stdin.buffer.read(MAX_BYTES+1)
        if len(sys.argv)!=2: return 1
        text=extract_text("resume"+sys.argv[1],data)
        sys.stdout.buffer.write(text.encode("utf-8"))
        return 0
    except Exception:
        return 1

if __name__=="__main__":
    raise SystemExit(main())
