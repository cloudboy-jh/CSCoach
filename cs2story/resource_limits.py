"""Windows parser-worker limits. No machine-wide settings are changed."""
import os

_job = None


def limit_parser_worker(memory_mb=3072, cpu_percent=20):
    """Bound this worker and its descendants before loading the native parser."""
    global _job
    os.environ['RAYON_NUM_THREADS'] = '2'
    os.environ['POLARS_MAX_THREADS'] = '2'
    if os.name != 'nt' or _job is not None:
        return
    import ctypes as c
    from ctypes import wintypes as w

    class Basic(c.Structure):
        _fields_ = [('process_time',c.c_longlong),('job_time',c.c_longlong),
                    ('flags',w.DWORD),('min_ws',c.c_size_t),('max_ws',c.c_size_t),
                    ('active',w.DWORD),('affinity',c.c_size_t),
                    ('priority',w.DWORD),('scheduling',w.DWORD)]

    class Extended(c.Structure):
        _fields_ = [('basic',Basic),('io',c.c_ulonglong*6),
                    ('process_memory',c.c_size_t),('job_memory',c.c_size_t),
                    ('peak_process',c.c_size_t),('peak_job',c.c_size_t)]

    class Cpu(c.Structure):
        _fields_ = [('flags',w.DWORD),('rate',w.DWORD)]

    kernel = c.WinDLL('kernel32',use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [c.c_void_p,w.LPCWSTR]
    kernel.CreateJobObjectW.restype = w.HANDLE
    kernel.SetInformationJobObject.argtypes = [w.HANDLE,c.c_int,c.c_void_p,w.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [w.HANDLE,w.HANDLE]
    kernel.GetCurrentProcess.restype = w.HANDLE
    kernel.CloseHandle.argtypes = [w.HANDLE]

    def check(result):
        if not result:
            raise c.WinError(c.get_last_error())

    job = kernel.CreateJobObjectW(None,None)
    check(job)
    try:
        limits = Extended()
        limits.basic.flags = 0x200 | 0x20  # aggregate committed memory + priority
        limits.basic.priority = 0x4000  # BELOW_NORMAL_PRIORITY_CLASS
        limits.job_memory = memory_mb * 1024**2
        check(kernel.SetInformationJobObject(job,9,c.byref(limits),c.sizeof(limits)))
        cpu = Cpu(1 | 4,cpu_percent*100)  # ENABLE | HARD_CAP
        check(kernel.SetInformationJobObject(job,15,c.byref(cpu),c.sizeof(cpu)))
        check(kernel.AssignProcessToJobObject(job,kernel.GetCurrentProcess()))
    except BaseException:
        kernel.CloseHandle(job)
        raise
    _job = job  # Keep the limits alive for the entire worker lifetime.
