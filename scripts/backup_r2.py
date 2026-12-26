import sys
import os
import subprocess

if __name__ == "__main__":
    print("WARNING: scripts/backup_r2.py is deprecated. Redirecting to scripts/maintenance/r2_manager.py")
    sys.stdout.flush()
    current_dir = os.path.dirname(os.path.abspath(__file__))
    r2_manager_path = os.path.join(current_dir, "maintenance", "r2_manager.py")
    
    cmd = [sys.executable, r2_manager_path, *(sys.argv[1:] or ["backup"])]
    # noqa S603: sys.executable + caminho derivado de __file__, sem shell. Os
    # argumentos são os de quem chamou, e o destino recusa o que não conhece.
    sys.exit(subprocess.call(cmd))  # noqa: S603
