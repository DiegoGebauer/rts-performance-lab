"""Límites del árbol de procesos mediante la API de Windows."""
import ctypes
import time
from ctypes import wintypes

SIZE_T = ctypes.c_size_t
ULONG_PTR = ctypes.c_size_t
HANDLE = wintypes.HANDLE
DWORD = wintypes.DWORD
BOOL = wintypes.BOOL
LARGE_INTEGER = ctypes.c_int64

LIMIT_PROCESS_MEMORY = 0x100
LIMIT_JOB_MEMORY = 0x200
LIMIT_KILL_ON_CLOSE = 0x2000
MESSAGE_PROCESS_MEMORY_LIMIT = 9
MESSAGE_JOB_MEMORY_LIMIT = 10
JOB_ASSOCIATE_COMPLETION_PORT = 7
JOB_BASIC_ACCOUNTING = 1
JOB_EXTENDED_LIMIT = 9
PROCESS_SET_QUOTA = 0x100
PROCESS_TERMINATE = 0x1


class BasicLimits(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", LARGE_INTEGER), ("PerJobUserTimeLimit", LARGE_INTEGER),
        ("LimitFlags", DWORD), ("MinimumWorkingSetSize", SIZE_T), ("MaximumWorkingSetSize", SIZE_T),
        ("ActiveProcessLimit", DWORD), ("Affinity", ULONG_PTR), ("PriorityClass", DWORD),
        ("SchedulingClass", DWORD),
    ]


class IoCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint64) for name in (
        "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
        "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
    )]


class ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", BasicLimits), ("IoInfo", IoCounters),
        ("ProcessMemoryLimit", SIZE_T), ("JobMemoryLimit", SIZE_T),
        ("PeakProcessMemoryUsed", SIZE_T), ("PeakJobMemoryUsed", SIZE_T),
    ]


class CompletionPort(ctypes.Structure):
    _fields_ = [("CompletionKey", ctypes.c_void_p), ("CompletionPort", HANDLE)]


class BasicAccounting(ctypes.Structure):
    _fields_ = [
        ("TotalUserTime", LARGE_INTEGER), ("TotalKernelTime", LARGE_INTEGER),
        ("ThisPeriodTotalUserTime", LARGE_INTEGER), ("ThisPeriodTotalKernelTime", LARGE_INTEGER),
        ("TotalPageFaultCount", DWORD), ("TotalProcesses", DWORD), ("ActiveProcesses", DWORD),
        ("TotalTerminatedProcesses", DWORD),
    ]


def kernel32():
    dll = ctypes.WinDLL("kernel32", use_last_error=True)
    signatures = {
        "CreateJobObjectW": (HANDLE, [ctypes.c_void_p, wintypes.LPCWSTR]),
        "CreateIoCompletionPort": (HANDLE, [HANDLE, HANDLE, ULONG_PTR, DWORD]),
        "SetInformationJobObject": (BOOL, [HANDLE, ctypes.c_int, ctypes.c_void_p, DWORD]),
        "QueryInformationJobObject": (
            BOOL, [HANDLE, ctypes.c_int, ctypes.c_void_p, DWORD, ctypes.POINTER(DWORD)]),
        "TerminateJobObject": (BOOL, [HANDLE, wintypes.UINT]),
        "OpenProcess": (HANDLE, [DWORD, BOOL, DWORD]),
        "AssignProcessToJobObject": (BOOL, [HANDLE, HANDLE]),
        "GetQueuedCompletionStatus": (
            BOOL, [HANDLE, ctypes.POINTER(DWORD), ctypes.POINTER(ULONG_PTR),
                   ctypes.POINTER(ctypes.c_void_p), DWORD]),
        "CloseHandle": (BOOL, [HANDLE]),
    }
    for name, (result, arguments) in signatures.items():
        function = getattr(dll, name)
        function.restype = result
        function.argtypes = arguments
    return dll


def checked(result):
    if not result:
        raise ctypes.WinError(ctypes.get_last_error())
    return result


class WindowsJob:
    def __init__(self, memory: int):
        self.kernel = kernel32()
        self.job = checked(self.kernel.CreateJobObjectW(None, None))
        self.port = None
        try:
            self.port = checked(self.kernel.CreateIoCompletionPort(HANDLE(-1), None, 0, 1))
            association = CompletionPort(1, self.port)
            checked(self.kernel.SetInformationJobObject(self.job, JOB_ASSOCIATE_COMPLETION_PORT,
                                                        ctypes.byref(association), ctypes.sizeof(association)))
            limits = ExtendedLimits()
            limits.BasicLimitInformation.LimitFlags = LIMIT_PROCESS_MEMORY | LIMIT_JOB_MEMORY | LIMIT_KILL_ON_CLOSE
            limits.ProcessMemoryLimit = limits.JobMemoryLimit = memory
            checked(self.kernel.SetInformationJobObject(self.job, JOB_EXTENDED_LIMIT,
                                                        ctypes.byref(limits), ctypes.sizeof(limits)))
        except BaseException:
            self.close()
            raise

    def assign(self, pid: int):
        process = checked(self.kernel.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, False, pid))
        try:
            checked(self.kernel.AssignProcessToJobObject(self.job, process))
        finally:
            self.kernel.CloseHandle(process)

    def memory_exceeded(self) -> bool:
        message, key, process = DWORD(), ULONG_PTR(), ctypes.c_void_p()
        while self.kernel.GetQueuedCompletionStatus(self.port, ctypes.byref(message), ctypes.byref(key),
                                                    ctypes.byref(process), 0):
            if message.value in (MESSAGE_PROCESS_MEMORY_LIMIT, MESSAGE_JOB_MEMORY_LIMIT):
                return True
        return False

    def terminate(self) -> bool:
        return bool(self.kernel.TerminateJobObject(self.job, 1))

    def wait_until_empty(self):
        accounting = BasicAccounting()
        deadline = time.monotonic() + 5
        while self.kernel.QueryInformationJobObject(self.job, JOB_BASIC_ACCOUNTING,
                                                    ctypes.byref(accounting), ctypes.sizeof(accounting), None):
            if accounting.ActiveProcesses == 0:
                return
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            time.sleep(min(0.025, remaining))

    def close(self):
        if self.job:
            self.kernel.CloseHandle(self.job)
            self.job = None
        if self.port:
            self.kernel.CloseHandle(self.port)
            self.port = None
