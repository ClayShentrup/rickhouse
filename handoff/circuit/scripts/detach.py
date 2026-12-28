"""detach.py LOG CMD...  start a job in its own session (it outlives the terminal and the builder's session), output to LOG, pid printed"""
import subprocess, sys, os
f = open(sys.argv[1], "ab"); p = subprocess.Popen(sys.argv[2:], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
print(p.pid)
