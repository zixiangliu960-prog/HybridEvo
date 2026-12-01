"""Trusted setup only: namespace root, RO history, bounded private writable tmpfs."""
import ctypes,os,resource,sys
libc=ctypes.CDLL(None,use_errno=True)
libc.mount.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_char_p,ctypes.c_ulong,ctypes.c_char_p]
def mount(src,dst,flags,fstype=None,data=None):
    args=[x.encode() if x is not None else None for x in (src,dst,fstype)]
    if libc.mount(*args,flags,data.encode() if data else None)!=0:raise OSError(ctypes.get_errno(),'mount failed '+dst)
def main():
    root,history,cpu,memory=sys.argv[1:]
    mount(None,'/',(1<<18)|16384)
    mount(root,root,4096)
    mount(history,root+'/history',4096)
    mount(None,root+'/history',4096|32|1|2|4)
    mount('tmpfs',root+'/workspace',2|4|8,'tmpfs','size=32m,nr_inodes=1024,mode=0700')
    mount(None,root,4096|32|1|2|4)
    os.chdir(root);os.chroot(root);os.chdir('/workspace');os.umask(0o077)
    for key,value in [(resource.RLIMIT_AS,int(memory)),(resource.RLIMIT_CPU,int(cpu)),(resource.RLIMIT_NPROC,0),
                      (resource.RLIMIT_NOFILE,32),(resource.RLIMIT_FSIZE,2*1024**2),(resource.RLIMIT_CORE,0)]:resource.setrlimit(key,(value,value))
    for cap in range(41):
        if libc.prctl(24,cap,0,0,0)!=0:raise OSError(ctypes.get_errno(),'cap bounding drop')
    class Header(ctypes.Structure):_fields_=[('version',ctypes.c_uint32),('pid',ctypes.c_int)]
    class Data(ctypes.Structure):_fields_=[('effective',ctypes.c_uint32),('permitted',ctypes.c_uint32),('inheritable',ctypes.c_uint32)]
    if libc.capset(ctypes.byref(Header(0x20080522,0)),(Data*2)())!=0:raise OSError(ctypes.get_errno(),'capset')
    if libc.prctl(38,1,0,0,0)!=0:raise OSError(ctypes.get_errno(),'no_new_privs')
    os.execve('/usr/bin/python3',['/usr/bin/python3','-I','-S','-B','/runtime/tool_worker.py'],
              {'PATH':'/usr/bin','LANG':'C.UTF-8','PYTHONDONTWRITEBYTECODE':'1'})
if __name__=='__main__':main()
