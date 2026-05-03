import os, sys
print("CWD:", os.getcwd())
print("main.py exists:", os.path.exists("main.py"))
with open("main.py") as f:
    lines = f.readlines()
    # Find get_sheep function
    for i, l in enumerate(lines):
        if "sprite_idx" in l and "UPDATE" in l:
            print(f"Line {i+1}: {l.rstrip()}")
