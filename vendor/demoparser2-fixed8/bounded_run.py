"""Run a Windows process tree inside enforced resource limits, before it starts."""
import ctypes as c
from ctypes import wintypes as w
import json
import os
from pathlib import Path
import subprocess
import sys
import time

k = c.WinDLL('kernel32', use_last_error=True)
SIZE_T = c.c_size_t
ULONG_PTR = c.c_size_t

class IO(c.Structure):
    _fields_ = [(n, c.c_ulonglong) for n in ('ReadOperationCount','WriteOperationCount','OtherOperationCount','ReadTransferCount','WriteTransferCount','OtherTransferCount')]

class BASIC(c.Structure):
    _fields_ = [('PerProcessUserTimeLimit',c.c_longlong),('PerJobUserTimeLimit',c.c_longlong),('LimitFlags',w.DWORD),('MinimumWorkingSetSize',SIZE_T),('MaximumWorkingSetSize',SIZE_T),('ActiveProcessLimit',w.DWORD),('Affinity',ULONG_PTR),('PriorityClass',w.DWORD),('SchedulingClass',w.DWORD)]

class EXTENDED(c.Structure):
    _fields_ = [('BasicLimitInformation',BASIC),('IoInfo',IO),('ProcessMemoryLimit',SIZE_T),('JobMemoryLimit',SIZE_T),('PeakProcessMemoryUsed',SIZE_T),('PeakJobMemoryUsed',SIZE_T)]

class CPU(c.Structure):
    _fields_ = [('ControlFlags',w.DWORD),('CpuRate',w.DWORD)]

class STARTUP(c.Structure):
    _fields_ = [('cb',w.DWORD),('lpReserved',w.LPWSTR),('lpDesktop',w.LPWSTR),('lpTitle',w.LPWSTR),('dwX',w.DWORD),('dwY',w.DWORD),('dwXSize',w.DWORD),('dwYSize',w.DWORD),('dwXCountChars',w.DWORD),('dwYCountChars',w.DWORD),('dwFillAttribute',w.DWORD),('dwFlags',w.DWORD),('wShowWindow',w.WORD),('cbReserved2',w.WORD),('lpReserved2',c.POINTER(c.c_byte)),('hStdInput',w.HANDLE),('hStdOutput',w.HANDLE),('hStdError',w.HANDLE)]

class PROCESS(c.Structure):
    _fields_ = [('hProcess',w.HANDLE),('hThread',w.HANDLE),('dwProcessId',w.DWORD),('dwThreadId',w.DWORD)]

class MEMORY(c.Structure):
    _fields_ = [('dwLength',w.DWORD),('dwMemoryLoad',w.DWORD)] + [(n,c.c_ulonglong) for n in ('ullTotalPhys','ullAvailPhys','ullTotalPageFile','ullAvailPageFile','ullTotalVirtual','ullAvailVirtual','ullAvailExtendedVirtual')]

k.CreateJobObjectW.argtypes = [c.c_void_p,w.LPCWSTR]; k.CreateJobObjectW.restype = w.HANDLE
k.SetInformationJobObject.argtypes = [w.HANDLE,c.c_int,c.c_void_p,w.DWORD]
k.QueryInformationJobObject.argtypes = [w.HANDLE,c.c_int,c.c_void_p,w.DWORD,c.c_void_p]
k.AssignProcessToJobObject.argtypes = [w.HANDLE,w.HANDLE]
k.TerminateJobObject.argtypes = [w.HANDLE,w.UINT]
k.TerminateProcess.argtypes = [w.HANDLE,w.UINT]
k.CreateProcessW.argtypes = [w.LPCWSTR,w.LPWSTR,c.c_void_p,c.c_void_p,w.BOOL,w.DWORD,c.c_void_p,w.LPCWSTR,c.POINTER(STARTUP),c.POINTER(PROCESS)]
k.ResumeThread.argtypes = [w.HANDLE]; k.ResumeThread.restype = w.DWORD
k.WaitForSingleObject.argtypes = [w.HANDLE,w.DWORD]
k.GetExitCodeProcess.argtypes = [w.HANDLE,c.POINTER(w.DWORD)]
k.CloseHandle.argtypes = [w.HANDLE]

def checked(ok):
    if not ok:
        raise c.WinError(c.get_last_error())

def available():
    m=MEMORY(); m.dwLength=c.sizeof(m); checked(k.GlobalMemoryStatusEx(c.byref(m))); return m.ullAvailPhys

def run(config):
    for name,value in config.get('env',{}).items():
        os.environ[name]=value
    job=k.CreateJobObjectW(None,None); checked(job)
    proc=PROCESS(); assigned=False
    try:
        limits=EXTENDED()
        # Aggregate committed memory, all descendants; kill the tree if this supervisor exits.
        limits.BasicLimitInformation.LimitFlags=0x2000|0x200|0x20
        limits.BasicLimitInformation.PriorityClass=0x4000  # BELOW_NORMAL
        limits.JobMemoryLimit=int(config.get('memory_mb',3072))*1024**2
        checked(k.SetInformationJobObject(job,9,c.byref(limits),c.sizeof(limits)))
        cpu=CPU(1|4,int(config.get('cpu_percent',20))*100)
        checked(k.SetInformationJobObject(job,15,c.byref(cpu),c.sizeof(cpu)))
        reserve=int(config.get('reserve_mb',6144))*1024**2
        if available()<reserve: raise RuntimeError('Not enough free memory to start safely.')
        startup=STARTUP(); startup.cb=c.sizeof(startup)
        command=c.create_unicode_buffer(subprocess.list2cmdline(config['command']))
        # Suspended launch prevents the child running outside the job even briefly.
        checked(k.CreateProcessW(None,command,None,None,False,0x4|0x08000000,None,config['cwd'],c.byref(startup),c.byref(proc)))
        checked(k.AssignProcessToJobObject(job,proc.hProcess)); assigned=True
        if k.ResumeThread(proc.hThread)==0xFFFFFFFF: raise c.WinError(c.get_last_error())
        print(f"Started PID {proc.dwProcessId}: memory cap {config.get('memory_mb',3072)} MB, CPU cap {config.get('cpu_percent',20)}%",flush=True)
        start=time.monotonic()
        while k.WaitForSingleObject(proc.hProcess,1000)==258:
            if available()<reserve or time.monotonic()-start>config.get('timeout_seconds',1200):
                checked(k.TerminateJobObject(job,124))
                raise RuntimeError('Stopped process tree: free-memory reserve or time limit reached.')
        code=w.DWORD(); checked(k.GetExitCodeProcess(proc.hProcess,c.byref(code)))
        checked(k.QueryInformationJobObject(job,9,c.byref(limits),c.sizeof(limits),None))
        print(f"Exit {code.value}; peak tree memory {limits.PeakJobMemoryUsed/1024**2:.1f} MB",flush=True)
        return code.value
    finally:
        if proc.hProcess and not assigned: k.TerminateProcess(proc.hProcess,125)
        k.CloseHandle(job)
        if proc.hThread: k.CloseHandle(proc.hThread)
        if proc.hProcess: k.CloseHandle(proc.hProcess)

if __name__=='__main__':
    sys.exit(run(json.loads(Path(sys.argv[1]).read_text())))
