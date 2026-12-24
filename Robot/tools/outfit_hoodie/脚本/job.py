# 在 Marvelous Designer 的 Python 编辑器里点一次「运行」：每 0.5 秒看一下 go.txt，内容变了就执行 step.py，结果写进 log.txt。
# 停止：在同一个文件夹里放一个 stop.txt
import os,sys,io,traceback,contextlib,time,ctypes
from ctypes import wintypes
W=os.environ.get('YUKI_WORK') or r'把这里改成本文件夹的完整路径'
u=ctypes.WinDLL('user32'); u.SetTimer.argtypes=[wintypes.HWND,ctypes.c_size_t,wintypes.UINT,ctypes.c_void_p]; u.SetTimer.restype=ctypes.c_size_t
u.KillTimer.argtypes=[wintypes.HWND,ctypes.c_size_t]
S=sys.modules.setdefault('_yuki_runner',type(sys)('_yuki_runner'))
if getattr(S,'tid',0): u.KillTimer(None,S.tid)
S.busy=False
def read(n):
    try: return open(os.path.join(W,n),encoding='utf8').read().strip()
    except OSError: return ''
S.last=read('go.txt')
def run(tag):
    b=io.StringIO(); t=time.time(); ok='OK'
    with contextlib.redirect_stdout(b):
        try: exec(compile(open(os.path.join(W,'step.py'),encoding='utf8').read(),'step.py','exec'),{'W':W,'__name__':'__main__'})
        except BaseException: ok='FAIL'; traceback.print_exc(file=b)
    open(os.path.join(W,'log.txt'),'w',encoding='utf8').write(b.getvalue()+f'\n[{ok}] {time.time()-t:.1f}s\n')
    open(os.path.join(W,'done.txt'),'w',encoding='utf8').write(tag)
def tick(h,m,i,t):
    if S.busy: return
    if os.path.exists(os.path.join(W,'stop.txt')): u.KillTimer(None,S.tid); S.tid=0; return
    g=read('go.txt')
    if g and g!=S.last:
        S.last=g; S.busy=True
        try: run(g)
        finally: S.busy=False
S.cb=ctypes.WINFUNCTYPE(None,wintypes.HWND,wintypes.UINT,ctypes.c_size_t,wintypes.DWORD)(tick)
S.tid=u.SetTimer(None,0,500,ctypes.cast(S.cb,ctypes.c_void_p))
print('runner',S.tid)
