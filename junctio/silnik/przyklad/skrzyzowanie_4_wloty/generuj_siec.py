#netconvert --node-files skrzyzowanie_4_wloty.nod.xml --edge-files skrzyzowanie_4_wloty.edg.xml -o skrzyzowanie_4_wloty.net.xml --offset.disable-normalization true --no-turnarounds true

import subprocess
from pathlib import Path

DIR = Path(__file__).parent
NAZWA = "skrzyzowanie_4_wloty"

subprocess.run([
    "netconvert",
    "--node-files", str(DIR/f"{NAZWA}.nod.xml"),
    "--edge-files", str(DIR/f"{NAZWA}.edg.xml"),
    "-o", str(DIR/f"{NAZWA}.net.xml"),
    "--offset.disable-normalization", "true",
    "--no-turnarounds", "true",
], check=True)
print("Wygenerowano", f"{NAZWA}.net.xml")
