import os
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "roomsync.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
    if sys.argv[1:2] == ["seed_demo_catalog"] and os.getenv("HOMIE_NEON_TARGET") and "dpg-" in os.getenv("DATABASE_URL", ""):
        import subprocess
        subprocess.run([sys.executable, "transfer_homie.py"], check=True)
