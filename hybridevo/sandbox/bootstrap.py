"""Trusted namespace setup; never imports or evaluates candidate code."""
import ctypes
import os
import resource
import sys

libc = ctypes.CDLL(None, use_errno=True)
libc.mount.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_ulong, ctypes.c_char_p]

def mount(src, dst, flags):
    if libc.mount(src.encode() if src else None, dst.encode(), None, flags, None) != 0:
        raise OSError(ctypes.get_errno(), 'mount failed: ' + dst)

def main():
    root, candidate, cpu, memory, mode = sys.argv[1:]
    mount(None, '/', (1 << 18) | 16384)  # MS_PRIVATE | MS_REC
    mount(root, root, 4096)
    mount(candidate, root + '/candidate', 4096)
    mount(None, root + '/candidate', 4096 | 32 | 1 | 2 | 4)  # readonly, nosuid, nodev
    mount(None, root, 4096 | 32 | 1 | 2 | 4)
    os.chdir(root)
    os.chroot(root)
    os.chdir('/candidate')
    resource.setrlimit(resource.RLIMIT_AS, (int(memory), int(memory)))
    resource.setrlimit(resource.RLIMIT_CPU, (int(cpu), int(cpu)))
    resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    # Remove bounding capabilities before exec; namespace uid 0 must not regain them.
    for cap in range(41):
        if libc.prctl(24, cap, 0, 0, 0) != 0:  # PR_CAPBSET_DROP
            raise OSError(ctypes.get_errno(), 'capability bounding drop')
    class Header(ctypes.Structure):
        _fields_ = [('version', ctypes.c_uint32), ('pid', ctypes.c_int)]
    class Data(ctypes.Structure):
        _fields_ = [('effective', ctypes.c_uint32), ('permitted', ctypes.c_uint32), ('inheritable', ctypes.c_uint32)]
    header = Header(0x20080522, 0)
    data = (Data * 2)()
    if libc.capset(ctypes.byref(header), data) != 0:
        raise OSError(ctypes.get_errno(), 'capset')
    if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
        raise OSError(ctypes.get_errno(), 'no_new_privs')
    os.execve('/usr/bin/python3', ['/usr/bin/python3', '-I', '-S', '-B', '/runtime/worker.py', mode],
              {'PATH': '/usr/bin', 'LANG': 'C.UTF-8', 'PYTHONDONTWRITEBYTECODE': '1'})

if __name__ == '__main__':
    main()
